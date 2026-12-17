"""Check, preview or export only the source-bound static showcase. Python 3.10+."""
import argparse
import hashlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import time
from urllib.parse import urlsplit
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DOCS = ROOT / 'docs'
HTML = '4e78175ee048f7396d0956e07419a9fa244056688307fe154f7d07a8e41f3d40'
MOVIE = 'a5708969480b0c6fe2e73a475a68f958c20e692d924ba1d07ae714d8ac92965f'
TYPES = {'.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript',
         '.svg': 'image/svg+xml', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.mp4': 'video/mp4'}


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked():
    result = json.loads((HERE / 'edge.json').read_bytes())
    expected = result['files']
    files = {p.relative_to(DOCS).as_posix(): p for p in DOCS.rglob('*') if p.is_file()}
    require(set(files) == set(expected), 'unexpected or missing public files')
    contents = {}
    for key, p in files.items():
        require(p.resolve().is_relative_to(DOCS.resolve()), key)
        data = p.read_bytes()
        require(sha(data) == expected[key], key)
        contents[key] = data
    require(sha(contents['simulator/index.html']) == HTML == sha((ROOT / 'index.html').read_bytes()), 'RC1')
    require(sha(contents['media/relativity-720.mp4']) == MOVIE, 'trailer')
    require(result['status'] == 'PASS' and not result['outside'] and not result['errors'], 'browser gate')
    print('Verified', len(contents), 'files including the original RC1 and 720p trailer', flush=True)
    return contents


def export(data, dest):
    dest = dest.resolve()
    side = dest.with_suffix(dest.suffix + '.sha256')
    require(not dest.is_relative_to(DOCS.resolve()) and not side.exists(), 'use a fresh destination outside docs')
    with ZipFile(dest, 'x') as z:
        for name, body in sorted(data.items()):
            info = ZipInfo(name, (2026, 12, 17, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, body, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(dest) as z:
        require(z.testzip() is None and z.namelist() == sorted(data), 'archive contents')
        for name, body in data.items():
            require(z.read(name) == body, name)
    digest = sha(dest.read_bytes())
    with side.open('x', encoding='ascii', newline='\n') as f:
        f.write(f'{digest}  {dest.name}\n')
    print(digest, dest.name)


def preview(data, port):
    # Only serve the checked bytes. No filesystem access from the URL.
    paths = {'/relativity/' + k: v for k, v in data.items() if Path(k).suffix in TYPES}

    class Local(BaseHTTPRequestHandler):
        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            key = urlsplit(self.path).path
            if key in ('/', '/relativity', '/relativity/'):
                key = '/relativity/index.html'
            if key not in paths:
                self.send_error(404)
                return
            blob = paths[key]
            start, end = 0, len(blob) - 1
            # A byte range allows Safari to seek in the MP4.
            r = re.fullmatch(r'bytes=(\d{1,12})-(\d{0,12})', self.headers.get('Range', ''))
            if r:
                start = int(r[1])
                if r[2]:
                    end = min(end, int(r[2]))
                if start > end:
                    self.send_error(416)
                    return
            self.send_response(206 if r else 200)
            if r:
                self.send_header('Content-Range', f'bytes {start}-{end}/{len(blob)}')
            self.send_header('Content-Type', TYPES[Path(key).suffix])
            self.send_header('Content-Length', str(end + 1 - start))
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            if self.command == 'GET':
                try:
                    self.wfile.write(blob[start:end + 1])
                except ConnectionError:
                    pass

    with ThreadingHTTPServer(('127.0.0.1', port), Local) as server:
        print(f'http://127.0.0.1:{server.server_port}/relativity/', flush=True)
        server.timeout = 2
        end = time.monotonic() + 7200
        while time.monotonic() < end:
            server.handle_request()


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    action = cli.add_mutually_exclusive_group()
    action.add_argument('--preview', type=int, metavar='PORT', help='serve locally for up to two hours')
    action.add_argument('--zip', type=Path, metavar='NEW_FILE')
    args = cli.parse_args()
    files = checked()
    if args.zip:
        export(files, args.zip)
    if args.preview is not None:
        try:
            preview(files, args.preview)
        except KeyboardInterrupt:
            pass
