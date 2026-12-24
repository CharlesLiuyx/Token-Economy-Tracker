#!/usr/bin/env python3
"""检查 data/bench_info.json（表 1-1 表头卡片）：每列一条、字段齐、中英都有、长度不超、链接是 https。只用标准库，不联网。
用法：python3 qa/bench_info_check.py          退出码 0＝通过（make test 也跑它）
      python3 qa/bench_info_check.py --gaps   列出题数或例题还没公开 / 没查到的列，方便以后补
      python3 qa/bench_info_check.py --links  逐个打开链接，列出打不开的（联网；403 / 429 多半是网站挡脚本，用浏览器再看）"""
import json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CJK = re.compile(r'[⺀-鿿　-〿＀-￯]')
KINDS = ('paper', 'site', 'github', 'dataset', 'post', 'card')
MAX = {'n.d': 16, 'n.note': 60, 'tests': 70, 'high': 70, 'ex.title': 16, 'ex.in': 130, 'ex.out': 105, 'ex.note': 60}     # 中文字数上限：再长卡片就放不进一屏


def load():
    f = lambda n: json.load(open(os.path.join(ROOT, 'data', n), encoding='utf-8'))
    return f('models.json')['benches'], f('bench_info.json')['benches']


def problems(benches, info):
    out = []; keys = [b['key'] for b in benches]
    out += ['%s：没有卡片' % k for k in keys if k not in info] + ['%s：models.json 里没有这一列' % k for k in info if k not in keys]
    for k, v in info.items():
        x = v['ex']; none = x['kind'] == 'none'
        for name, val, opt in (('n.d', v['n']['d'], True), ('n.note', v['n'].get('note'), bool(v['n']['d'])), ('tests', v['tests'], False), ('high', v['high'], False),
                               ('ex.title', x.get('title'), none), ('ex.in', x.get('in'), none), ('ex.out', x.get('out'), none), ('ex.note', x.get('note'), not none)):
            if not val:
                if not opt: out.append('%s：%s 为空' % (k, name))
                continue
            if not val.get('zh') or not val.get('en'): out.append('%s：%s 中英缺一' % (k, name)); continue
            if len(val['zh']) > MAX[name]: out.append('%s：%s 太长（%d 字，上限 %d）' % (k, name, len(val['zh']), MAX[name]))
            if CJK.search(val['en']): out.append('%s：%s 英文里有汉字或全角标点' % (k, name))
        if x['kind'] not in ('real', 'typical', 'none'): out.append('%s：ex.kind＝%s' % (k, x['kind']))
        if not none and not str(x.get('src')).startswith('https://'): out.append('%s：例题没有出处' % k)
        if v['n']['cf'] not in ('高', '中', '低'): out.append('%s：n.cf' % k)
        if CJK.search(v['by']): out.append('%s：by 含汉字' % k)
        if not 1 <= len(v['links']) <= 3: out.append('%s：链接要 1–3 条' % k)
        for l in v['links']:
            if l['kind'] not in KINDS or not l['url'].startswith('https://') or CJK.search(l['label']): out.append('%s：链接不合格 %s' % (k, l))
    return out


def dead(info):
    import subprocess
    from concurrent.futures import ThreadPoolExecutor
    use = {}
    for k, v in info.items():
        for u in [l['url'] for l in v['links']] + [v['ex'].get('src')]:
            if u: use.setdefault(u.split('#')[0], []).append(k)
    UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130 Safari/537.36'
    def code(u):
        r = subprocess.run(['curl', '-sSL', '-o', os.devnull, '-w', '%{http_code}', '--max-time', '20', '-r', '0-2000', '-A', UA, u], capture_output=True, text=True)
        return u, r.stdout or '000'
    with ThreadPoolExecutor(8) as p: res = list(p.map(code, use))
    print('%d 个网址' % len(use))
    return [(c, u, use[u]) for u, c in res if c[0] != '2']


if __name__ == '__main__':
    B, I = load()
    if '--gaps' in sys.argv:
        for b in B:
            v = I.get(b['key'])
            if not v: continue
            g = (['题数没查到'] if not v['n']['d'] else []) + ({'typical': ['例题只有官方描述'], 'none': ['例题没公开']}.get(v['ex']['kind'], []))
            if g: print('%-12s %s｜%s' % (b['key'], '、'.join(g), v.get('caveats', '')))
        sys.exit(0)
    if '--links' in sys.argv:
        for c, u, ks in dead(I): print(c, u, ','.join(ks))
        sys.exit(0)
    P = problems(B, I)
    for x in P: print('错误：' + x)
    print('卡片 %d 条，%s' % (len(I), '通过' if not P else '%d 个错误' % len(P))); sys.exit(bool(P))
