"""Reassemble the exact Redline demo, verify it, and run offline regression checks."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / 'reference'
UI = REF / 'frontend'

def read(name):
    return (UI / name).read_bytes().decode('utf-8')

def render():
    order = json.loads(read('order.json'))
    js = ''.join(read(o['path']) for o in order)
    page = read('index.template.html')
    blocks = {
        'APP_JS': js,
        'LICENSES': read('THIRD-PARTY-NOTICES.txt'),
        'SCHEMA_JS': read('vendor/schema.js'),
        'QR_JS': read('vendor/qrcode.js'),
        **{p.name: p.read_bytes().decode() for p in (UI / 'css').glob('*.css')},
        **{p.name: base64.b64encode(p.read_bytes()).decode() for p in (UI / 'assets').iterdir() if p.suffix in ('.woff2', '.png')},
    }
    for k, v in blocks.items():
        key = '@@' + k + '@@'
        if page.count(key) != 1:
            raise RuntimeError(f'Missing or repeated marker {key}')
        page = page.replace(key, v)
    return page.encode('utf-8'), js

def test_js(bundle):
    node = shutil.which('node')
    if not node:
        raise SystemExit('Install Node.js 22+ for JS checks, or use --html-only to verify just the baseline.')
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        (tmp / 'app.js').write_bytes(bundle.encode('utf-8'))
        assets = {
            'check.cjs': 'checks/check.cjs',
            'tgtest.cjs': 'checks/tgtest.cjs',
            'zod.js': 'vendor/schema.js',
            'schema.js': 'js/07-archive-schema.js',
            'telegram.js': 'js/21-telegram-admin.js',
            'archive.js': 'js/22-telegram-backup.js',
            'chat.js': 'js/23-telegram-customer.js',
        }
        for file, path in assets.items():
            shutil.copyfile(UI / path, tmp / file)
        for args in (['--check', 'app.js'], ['check.cjs'], ['tgtest.cjs']):
            subprocess.run([node, *args], cwd=tmp, check=True)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--html-only',action='store_true',help='Skip JS tests')
    parser.add_argument('--emit', action='store_true',help='Write the reconstructed demo to build/redline-demo.html')
    args=parser.parse_args()
    page, bundle=render()
    if page != (REF / 'Phoenix-Verify-Redline.html').read_bytes():
        raise SystemExit('FAIL: reference inputs differ from the original Redline HTML. Check line endings.')
    print('PASS Redline HTML byte match, SHA-256', hashlib.sha256(page).hexdigest(),flush=True)
    if args.emit:
        target = ROOT / 'build' / 'redline-demo.html'
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(page)
    if not args.html_only:
        test_js(bundle)
if __name__ == '__main__':
    main()
