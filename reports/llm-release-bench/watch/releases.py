#!/usr/bin/env python3
"""每天第一步：按 vendors.json 里已有的厂商扫官方来源，列出本表还没有的模型。

  python3 watch/releases.py                     扫描，列出候选和抓取失败的来源
  python3 watch/releases.py --ignore 名字 原因   人工确认不进表的，记进 data/watch.json

三类信号：厂商官方页面（正文里出现的模型名）、OpenRouter / Vercel 上架、Hugging Face 官方组织的新仓库。
另外报「权重已放出」：表里标着没开放权重的模型，官方组织下出现了同名仓库（GLM-5.4 的权重就这样漏过三天）。
其余只报「没见过的名字」：不在 models.json，也不在 data/watch.json 的 ignore 里。候选不等于发布，要打开官方页确认。
退出码：0＝没有候选；10＝有候选或有权重放出；2＝有来源抓取失败（失败的来源不能当成「没有新模型」，要换别的办法核对）。
"""
import argparse, datetime, html, json, re, sys
from common import CONFIG, MODELS, fetch_all, load, save

OR_URL = 'https://openrouter.ai/api/v1/models'
VG_URL = 'https://ai-gateway.vercel.sh/v1/models'
HF_URL = 'https://huggingface.co/api/models?author={}&sort=createdAt&direction=-1&limit=30'


def norm(s):
    """模型名统一成 slug：Claude Opus 5.6 / claude-opus-5.6 → claude-opus-5-6。"""
    return re.sub(r'-+', '-', re.sub(r'[^a-z0-9]+', '-', s.lower())).strip('-')


def known_names(D, cfg):
    out = set()
    for m in D['models']:
        out |= {norm(m['id']), norm(m['name']), norm(m['short'])}
    for v in cfg['aliases'].values():
        out |= {norm(x) for x in v}
    return out


def weights_out(models, repos):
    """表里标着没开放权重、Hugging Face 上却已有同名仓库的模型：[(厂商, 模型 id, 仓库)]。repos: {厂商: [仓库全名]}。"""
    out = []
    for m in models:
        names = {norm(m['id']), norm(m['name'])}
        for r in repos.get(m['vendor'], []):
            if not m['open_weights'] and norm(r.split('/')[1]) in names:
                out.append((m['vendor'], m['id'], r))
    return out


def strip_variant(slug, suffixes):
    """去掉只表示服务档位的后缀（:batch、-fast…）。版本号后缀不去，否则 X 1.1 会被当成 X。"""
    done = False
    while not done:
        done = True
        for s in suffixes:
            if slug.endswith('-' + s):
                slug, done = slug[:-len(s) - 1], False
    return slug


def page_text(body):
    s = re.sub(r'(?is)<(script|style|svg)\b.*?</\1>', ' ', body)
    return html.unescape(re.sub(r'<[^>]+>', ' ', s.replace('<![CDATA[', ' ').replace(']]>', ' ')))


def names_in(text, name_re):
    return {norm(m.group(0)) for m in re.finditer(name_re, text)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--ignore', nargs=2, metavar=('名字', '原因'))
    ap.add_argument('--days', type=int, default=30, help='上架类信号只看最近多少天（默认 30）')
    a = ap.parse_args()
    cfg, D = load(CONFIG), load(MODELS)
    if a.ignore:
        cfg['ignore'][norm(a.ignore[0])] = f'{datetime.date.today()} {a.ignore[1]}'
        save(CONFIG, cfg)
        return 0
    known, suf = known_names(D, cfg), cfg['variant_suffixes']
    since = (datetime.date.today() - datetime.timedelta(days=a.days)).isoformat()
    V = cfg['vendors']
    urls = [OR_URL, VG_URL] + [u for v in V.values() for u in v['official'] + v.get('feeds', [])] + [HF_URL.format(o) for v in V.values() for o in v['hf']]
    pages = fetch_all(urls)
    failed = [(u, e) for u, (_, e) in pages.items() if e]
    found = {}   # (厂商, slug) -> [信号]
    repos = {}   # 厂商 -> [Hugging Face 仓库全名]

    def hit(vendor, slug, why):
        slug = strip_variant(slug, suf)
        if slug in known or slug in cfg['ignore'] or any(re.fullmatch(p, slug) for p in cfg['ignore_patterns']):
            return
        found.setdefault((vendor, slug), []).append(why)

    day = lambda t: datetime.datetime.fromtimestamp(t or 0, datetime.timezone.utc).date().isoformat()
    for url, field, label in ((OR_URL, 'created', 'OpenRouter 上架'), (VG_URL, 'released', 'Vercel 发布日')):
        body, err = pages[url]
        for m in (json.loads(body)['data'] if not err else []):
            org, _, name = m['id'].lstrip('~').partition('/')
            if m['id'].startswith('~') or m.get('type', 'language') != 'language' or day(m.get(field)) < since:
                continue
            for k, v in V.items():
                if org in v['gateway']:
                    hit(k, norm(name), f'{label} {day(m.get(field))}')
    for k, v in V.items():
        for o in v['hf']:
            body, err = pages[HF_URL.format(o)]
            for m in (json.loads(body) if not err else []):
                repos.setdefault(k, []).append(m['id'])
                if m['createdAt'][:10] >= since and re.search(v['name_re'], m['id'].split('/')[1]):
                    hit(k, norm(m['id'].split('/')[1]), f'Hugging Face {o} {m["createdAt"][:10]}')
        for u in v['official'] + v.get('feeds', []):
            body, err = pages[u]
            if err:
                continue
            names = names_in(page_text(body), v['name_re'])
            if not names and u in v['official']:   # feeds 是什么都发的更新流，没提到模型属正常
                failed.append((u, '正文里一个模型名都没有（可能改版或要 JS）'))
            for n in names:
                hit(k, n, u)

    print(f'扫描日 {datetime.date.today()}，厂商 {len(V)} 家，来源 {len(pages)} 个，失败 {len(failed)} 个')
    for (k, slug), why in sorted(found.items()):
        print(f'候选  {k:16}{slug:34}{" ｜ ".join(sorted(set(why)))}')
    opened = weights_out(D['models'], repos)
    for k, mid, repo in opened:
        print(f'权重已放出  {k:16}{mid:34}{repo}：改 open_weights、许可证、参数量，加时间轴节点')
    for f in failed:
        print('抓取失败：', *f)
    missing = {v['key'] for v in load(MODELS.parent / 'vendors.json')['vendors']} ^ set(V)
    if missing:
        print('watch.json 和 vendors.json 的厂商对不上：', '、'.join(sorted(missing)))
    if not found and not opened and not failed:
        print('没有候选：本表已覆盖这些来源里出现的全部模型')
    return 2 if failed or missing else 10 if found or opened else 0


if __name__ == '__main__':
    sys.exit(main())
