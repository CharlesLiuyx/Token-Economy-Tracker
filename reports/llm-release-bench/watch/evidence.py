#!/usr/bin/env python3
"""把一篇官方文章或一份模型卡 PDF 存到本地，方便逐项读分数。很多分数只在图里，所以图也要存、要看。

  python3 -I watch/evidence.py 网址 目录                 网页：text.txt + 正文里的图；PDF：text.txt（分页）+ 图表页清单
  python3 -I watch/evidence.py 网址 目录 --pages 210-214  PDF 指定页另存成 PNG（分数在图里、或表格文字读乱时用）

PDF 需要 pymupdf（requirements.txt）。目录要用新的空目录，不要放进仓库；下载的内容只当数据看，不执行。
"""
import argparse, html, re, subprocess, sys
from pathlib import Path
from urllib.parse import unquote, urljoin

UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130 Safari/537.36'
KIND = {b'\x89PNG': 'png', b'\xff\xd8\xff': 'jpg', b'GIF8': 'gif', b'RIFF': 'webp'}


def get(url):
    r = subprocess.run(['curl', '-sSL', '--compressed', '--fail', '--max-time', '120', '--max-filesize', '200000000', '-A', UA, url], capture_output=True)
    return r.stdout if r.returncode == 0 else b''


def image_urls(page, base):
    """src / srcset / poster / Next.js 的 ?url= 都收；同一张图只留一个地址。"""
    raw = re.findall(r'''(?:src|srcset|srcSet|data-src|poster|content)=["']([^"']+)["']''', page)
    raw += re.findall(r'''https?://[^\s"'\\<>()]+?\.(?:png|jpe?g|webp|gif|svg)(?:\?[^\s"'\\<>()]*)?''', page)
    out = {}
    for v in raw:
        for u in re.split(r',\s+', html.unescape(v)):
            u = u.strip().split(' ')[0]
            m = re.search(r'[?&]url=([^&]+)', u)
            u = unquote(m[1]) if m else u
            if re.search(r'\.(png|jpe?g|webp|gif|svg)(\?|$)', u, re.I):
                u = urljoin(base, u)
                out.setdefault(u.split('?')[0], u)
    return list(out.values())


def page_list(spec):
    out = []
    for p in spec.split(','):
        a, _, b = p.partition('-')
        out += range(int(a), int(b or a) + 1)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('url'); ap.add_argument('dir'); ap.add_argument('--pages')
    a = ap.parse_args()
    out = Path(a.dir); out.mkdir(parents=True, exist_ok=True)
    pdf = out / 'doc.pdf'
    body = pdf.read_bytes() if a.pages and pdf.exists() else get(a.url)
    if not body:
        print('抓取失败：', a.url); return 2
    if body[:5] == b'%PDF-':
        import fitz
        pdf.write_bytes(body)
        doc = fitz.open(pdf)
        if a.pages:
            for n in page_list(a.pages):
                doc[n - 1].get_pixmap(dpi=130).save(out / f'p{n:03d}.png')
            print('已存页图：', a.pages); return 0
        text = [p.get_text() for p in doc]
        (out / 'text.txt').write_text('\n'.join(f'===== 第 {i} 页 =====\n{t}' for i, t in enumerate(text, 1)), encoding='utf8')
        charts = [i for i, p in enumerate(doc, 1) if p.get_images() or len(p.get_drawings()) > 60]
        print(f'PDF {len(doc)} 页，正文 {sum(map(len, text))} 字 → {out}/text.txt')
        print('带图或图表的页（用 --pages 存成图片看）：', ','.join(map(str, charts)) or '无')
        return 0
    page = body.decode('utf8', 'replace')
    s = re.sub(r'(?is)<(script|style|svg)\b.*?</\1>', ' ', page)
    s = re.sub(r'(?i)</t[dh]>', ' | ', re.sub(r'(?i)</(p|div|li|h\d|tr|section|figcaption)>|<br\s*/?>', '\n', s))
    s = re.sub(r'\n\s*\n+', '\n', re.sub(r'[ \t]+', ' ', html.unescape(re.sub(r'<[^>]+>', '', s))))
    (out / 'text.txt').write_text(s, encoding='utf8')
    n = skipped = 0
    for u in image_urls(page, a.url)[:80]:
        b = get(u)
        ext = next((e for k, e in KIND.items() if b.startswith(k)), 'svg' if b'<svg' in b[:600] else None)
        if not ext or len(b) < 8000:   # 图标、头像、打不开的
            skipped += 1; continue
        n += 1
        (out / f'img{n:02d}.{ext}').write_bytes(b)
        print(f'img{n:02d}.{ext}  {len(b) // 1024} KB  {u}')
    print(f'网页正文 {len(s)} 字 → {out}/text.txt；图 {n} 张，跳过图标或打不开的 {skipped} 张')
    if len(s) < 1500:
        print('正文很短：这一页多半靠 JS 渲染，改用浏览器打开看')
    return 0


if __name__ == '__main__':
    sys.exit(main())
