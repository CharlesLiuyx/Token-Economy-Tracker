#!/usr/bin/env python3
"""同步独立榜单分数（Artificial Analysis、Vals AI）到 data/models.json。

  python3 watch/scores.py            只比对，列出变化、榜上有而本表没填的、抓取失败的
  python3 watch/scores.py --apply    写进 models.json（之后按 MAINTAIN.md 第 3 节重建、自检）

口径（MAINTAIN.md 第 14 节）：独立列只收榜单方自己测的数，取该模型最高推理档。
AA 指数只收 data/watch.json 里 aa.index_version 这一版；没有这一版分数的模型显示「—」，旧版分写进悬停。
"""
import argparse, datetime, html, json, re, sys
from common import CONFIG, MODELS, fetch, fetch_all, load, save

AA_LIST = ['https://artificialanalysis.ai/leaderboards/models', 'https://artificialanalysis.ai/models']
AA_PAGE = 'https://artificialanalysis.ai/models/{}'
# bench key -> (AA 字段, 倍数, 小数位)
AA_COLS = {
    'aa': ('intelligenceIndex', 1, 0), 'tb41aa': ('terminalBench41', 100, 1),
    'tbsciaa': ('terminalBenchScience', 100, 1), 'fc2aa': ('frontiercode20', 100, 1),
    'autoaa': ('automationbenchPartialScore', 100, 1), 'gdppdf': ('gdpPdfAllPass', 100, 1),
    'aaomni': ('omniscience', 1, 1), 'mlcr': ('mlcrOverall', 100, 1), 'hled': ('hleDiamond', 100, 1),
    'hbpro': ('healthbenchProfessional', 100, 1), 'gdpval': ('gdpval', 1, 0), 'aabrief': ('briefcaseBreakdown', 1, 0),
    'vialsaa': ('vials', 100, 1), 'inbox': ('inboxbench', 100, 1), 'frphys': ('frontierphysics', 100, 1),
    'atlasf': ('atlasFinance', 100, 1), 'labaa': ('harveyLab', 100, 1), 'critpt': ('critptAgenticHard', 100, 1),
    'deeprsi': ('deeprsiElo', 1, 0), 'tinker': ('tinkerbench', 100, 1), 'calb': ('calendarbench', 100, 1),
}
VALS = {'vals': 'https://www.vals.ai/benchmarks/vals_index', 'tb4_vals': 'https://www.vals.ai/benchmarks/terminal-bench-4-1'}


def aa_rows(page):
    """AA 页面把整张表放在 Next.js 的 flight 数据里；取每个 slug 字段最全的一行。"""
    b = ''.join(json.loads('"' + x + '"') for x in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', page))
    dec, rows = json.JSONDecoder(), {}
    for m in re.finditer(r'"intelligenceIndex":', b):
        depth, i = 0, m.start()
        while i > 0:
            i -= 1
            if b[i] == '}':
                depth += 1
            elif b[i] == '{':
                if depth == 0:
                    break
                depth -= 1
        try:
            o, _ = dec.raw_decode(b[i:])
        except ValueError:
            continue
        if o.get('slug') and len(o) > len(rows.get(o['slug'], {})):
            rows[o['slug']] = o
    return rows


def aa_value(row, key):
    f, mul, nd = AA_COLS[key]
    x = row.get(f)
    if isinstance(x, dict):
        x = (x.get('overall') or {}).get('elo')
    if not isinstance(x, (int, float)):
        return None
    d = f'{x * mul:.{nd}f}'
    return '0.0' if d == '-0.0' else d


def vals_rows(page):
    """返回 (更新日 ISO, {模型名: (名次, 分数, 每题成本)}, 总行数)。"""
    s = re.sub(r'(?is)<(script|style|svg)\b.*?</\1>', '', page)
    s = re.sub(r'(?i)</t[dh]>', ' | ', re.sub(r'(?i)</(p|div|li|h\d|tr|section)>|<br\s*/?>', '\n', s))
    s = html.unescape(re.sub(r'<[^>]+>', '', s))
    d = re.search(r'Updated\s+(\d{1,2})/(\d{1,2})/(\d{4})', s)
    out = {}
    for m in re.finditer(r'(?m)^\s*(\d+)\s*\|\s*([^|\n]+?)\s*\|(?:\s*Mini-SWE-agent\s*\|)?\s*([\d.]+)%\s*\|\s*(\$[\d.]+|-)', s):
        out[m[2]] = (int(m[1]), m[3], m[4])
    return (f'{d[3]}-{int(d[1]):02d}-{int(d[2]):02d}' if d else None), out, len(out)


def tail(note, lang):
    """保留「每题成本 $X。」之后人工写的补充（旧版分数等），去掉可信度标记。"""
    pat = r'每题成本 \$[\d.]+。' if lang == 'zh' else r'Cost per task \$[\d.]+\.'
    p = re.split(pat, (note or {}).get(lang, ''), maxsplit=1)
    return re.sub(r'\s*(〔[高中低]〕|\[(high|medium|low)\])\s*$', '', p[1]).strip() if len(p) > 1 else ''


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    cfg, D = load(CONFIG), load(MODELS)
    slugs, names = cfg['aa']['slugs'], cfg['vals']['names']
    ver, today = cfg['aa']['index_version'], datetime.date.today().isoformat()
    failed, changes, gone = [], [], []

    pages = fetch_all(AA_LIST + list(VALS.values()))
    rows = {}
    for u in AA_LIST:
        body, err = pages[u]
        if err:
            failed.append((u, err))
        for k, r in aa_rows(body).items():
            if len(r) > len(rows.get(k, {})):
                rows[k] = r
    need = [s for s in slugs.values() if s and 'terminalBench41' not in rows.get(s, {})]
    unread = set()  # 模型页没抓到：列表页那行不全，缺的列不能当作「AA 撤下」
    for u, (body, err) in fetch_all([AA_PAGE.format(s) for s in need]).items():
        got = aa_rows(body)
        for k, r in got.items():
            if len(r) > len(rows.get(k, {})):
                rows[k] = r
        if err or not got:
            failed.append((u, err or '页面里没有数据行'))
            unread.add(next(s for s in need if AA_PAGE.format(s) == u))

    vals = {}
    for key, u in VALS.items():
        body, err = pages[u]
        upd, r, n = vals_rows(body)
        if err or not upd or n < 10:
            failed.append((u, err or f'只读到 {n} 行，更新日 {upd}'))
        else:
            vals[key] = (upd, r, n)

    benches = {b['key'] for b in D['benches']}
    for m in D['models']:
        sc, mid = m['scores'], m['id']
        row = rows.get(slugs.get(mid) or '')
        if row:
            eff = (row.get('effort') or {}).get('slug')
            zh_e, en_e = (f'，{eff} 档', f', {eff} setting') if eff else ('', '')
            cost = ((row.get('intelligenceIndexCostPerTask') or {}).get('cost') or {}).get('total')
            for key in AA_COLS:
                if key not in benches:
                    continue
                new, old = aa_value(row, key), sc.get(key)
                if new is None:
                    if slugs.get(mid) in unread:
                        continue  # 抓取失败不是撤下，旧值原样保留
                    # AA 现在没有这一版分数：旧版指数不留在列里，其他列已有的数也不留（口径变了或 AA 撤下）
                    if old:
                        gone.append((mid, key, old['d']))
                        if a.apply:
                            t = m.setdefault('blank', {})
                            od = re.sub('<[^>]+>', '', old['d'])
                            t[key] = {'d': {'zh': '—', 'en': '—'}, 'tip': {
                                'zh': (f'AA 没有给它 {ver} 的分数。旧版是 {od}，版本不同不能放进本列。〔高〕' if key == 'aa'
                                       else f'AA 模型页上没有这一项的现行版本分数。旧值 {od}，口径不同，不放进本列。〔中〕'),
                                'en': (f'AA has no {ver} score for it. The older version was {od}; different versions do not share this column. [high]' if key == 'aa'
                                       else f'The AA model page has no current-version score for this test. The earlier value, {od}, is on a different basis and is left out. [medium]')}}
                            del sc[key]
                    continue
                if old and re.sub('<[^>]+>', '', old['d']) == new and old['src'] == 'artificial_analysis' and 'AA 模型页' in old['note']['zh']:
                    continue
                changes.append((mid, key, old and old['d'], new))
                if a.apply:
                    zh = f'AA 模型页（{today} 读）{zh_e}。'
                    en = f'AA model page (read {today}){en_e}.'
                    if key == 'aa':
                        zh = f'AA 模型页，指数 {ver}（{today} 读）{zh_e}。' + (f'跑完整个指数平均每题 ${cost:.2f}。' if cost else '')
                        en = f'AA model page, Index {ver} (read {today}){en_e}.' + (f' ${cost:.2f} per task on average over the full index.' if cost else '')
                    sc[key] = {'d': new, 'v': float(new) if '.' in new else int(new),
                               'note': {'zh': zh + '〔高〕', 'en': en + ' [high]'}, 'src': 'artificial_analysis', 'cf': '高'}
                    m.get('blank', {}).pop(key, None)
        for key, (upd, r, n) in vals.items():
            hit = r.get(names.get(mid) or '')
            old = sc.get(key)
            if not hit:
                if old:
                    gone.append((mid, key, old['d']))
                continue
            rank, score, cost = hit
            if old and old['d'] == score and upd in old['note']['zh'] and f'{n} 行里排第 {rank}。' in old['note']['zh']:
                continue
            changes.append((mid, key, old and old['d'], f'{score} #{rank}/{n} {cost}'))
            if a.apply:
                h_zh = f'Vals Index v2.3（{upd} 更新），' if key == 'vals' else f'Vals 用 mini-SWE-agent 统一测 Terminal-Bench 4.1（{upd} 更新），'
                h_en = f'Vals Index v2.3 (updated {upd}), ' if key == 'vals' else f"Vals' uniform mini-SWE-agent run of Terminal-Bench 4.1 (updated {upd}), "
                tz, te = (tail(old['note'], 'zh'), tail(old['note'], 'en')) if old else ('', '')
                sc[key] = {'d': score, 'v': float(score), 'note': {
                    'zh': f'{h_zh}全榜 {n} 行里排第 {rank}。每题成本 {cost}。{tz}〔高〕',
                    'en': f'{h_en}#{rank} of {n} rows. Cost per task {cost}.{" " + te if te else ""} [high]'}, 'src': 'vals_ai', 'cf': '高'}
                m.get('blank', {}).pop(key, None)

    known_v, known_a = set(names.values()), set(slugs.values())
    print(f'变化 {len(changes)} 处')
    for c in changes:
        print('  ', *c)
    print(f'榜单上没有现行分数 {len(gone)} 处（旧值）')
    for g in gone:
        print('  ', *g)
    ign = set(cfg['vals'].get('ignore', []))
    extra = sorted({x for _, r, _ in vals.values() for x in r} - known_v - ign)
    print('Vals 榜上、本表没对应的模型：', '、'.join(extra) or '无')
    base = {s for s, r in rows.items() if r.get('releaseDate', '') >= cfg['since'] and (r.get('release') or {}).get('slug') == s}
    print('AA 上近期发布、本表没对应的模型：', '、'.join(sorted(base - known_a - set(cfg['aa'].get('ignore', [])))) or '无')
    for f in failed:
        print('抓取失败：', *f)
    if a.apply:
        save(MODELS, D)
        print('已写入 data/models.json')
    return 2 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
