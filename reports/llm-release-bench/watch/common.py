"""watch/ 两个脚本共用：抓网页、读写数据。只用标准库 + curl。"""
import json, re, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / 'data' / 'models.json'
CONFIG = ROOT / 'data' / 'watch.json'
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130 Safari/537.36'


def load(p):
    return json.loads(Path(p).read_text(encoding='utf8'))


def save(p, o):
    old = Path(p).read_text(encoding='utf8') if Path(p).exists() else ''
    m = re.match(r'\{\n( +)', old)
    end = '\n' if not old or old.endswith('\n') else ''
    Path(p).write_text(json.dumps(o, ensure_ascii=False, indent=len(m.group(1)) if m else 2) + end, encoding='utf8')


def fetch(url, timeout=40):
    """返回 (正文, 错误)。非 200、空正文都算错误：抓不到不等于没有更新。"""
    try:
        r = subprocess.run(['curl', '-sSL', '--compressed', '--max-time', str(timeout), '-A', UA,
                            '-w', '\n%{http_code}', url], capture_output=True, timeout=timeout + 10)
    except subprocess.TimeoutExpired:
        return '', '超时'
    body, _, code = r.stdout.decode('utf8', 'replace').rpartition('\n')
    if r.returncode:
        return '', f'curl {r.returncode}'
    if code != '200':
        return '', f'HTTP {code}'
    return (body, None) if len(body) > 200 or body.strip().startswith(('[', '{')) else ('', '正文是空的')


def fetch_all(urls, workers=10):
    urls = list(dict.fromkeys(urls))
    with ThreadPoolExecutor(workers) as ex:
        return dict(zip(urls, ex.map(fetch, urls)))
