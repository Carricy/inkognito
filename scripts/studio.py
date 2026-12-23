"""Local, single-user background editor. No uploaded files leave this process."""
import argparse
import base64
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import tempfile
import webbrowser

import pymupdf as fitz
from background import load_background, suggest
from render import render


def b64(blob):
    return base64.b64encode(blob).decode('ascii')


def analyze(path):
    with load_background(path) as doc:
        pages = []
        for p in doc:
            scale = min(2, 1500/max(p.rect.width,p.rect.height))
            preview = p.get_pixmap(matrix=fitz.Matrix(scale,scale))
            pages.append(dict(w=p.rect.width,h=p.rect.height,
                              png=b64(preview.tobytes('png')),regions=suggest(p)))
        return pages


def handle(payload):
    suffix = Path(payload['name']).suffix.lower()
    if suffix not in ('.pdf','.png','.jpg','.jpeg'):
        raise ValueError('请选择 PDF、PNG 或 JPEG')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/('paper'+suffix)
        path.write_bytes(base64.b64decode(payload['file'],validate=True))
        if 'regions' not in payload:
            return analyze(path)
        regions = [dict(page=z['page'], rect=z['rect'], key=f'zone{i}',
                        text=z['text']) for i,z in enumerate(payload['regions']) if z['text'].strip()]
        if not regions:
            raise ValueError('请在至少一个区域填写正文')
        src=path.with_name('job.json')
        src.write_text(json.dumps(dict(background=path.name,regions=regions,
                                       style=payload['style'])),encoding='utf8')
        out=path.with_name('result.pdf')
        render(src,out)
        return dict(pdf=b64(out.read_bytes()))


class Handler(BaseHTTPRequestHandler):
    def send(self, data, kind='application/json', status=200):
        self.send_response(status)
        self.send_header('Content-Type',kind+'; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path != '/':
            return self.send_error(404)
        self.send(Path(__file__).with_name('studio.html').read_bytes(),'text/html')

    def do_POST(self):
        address = '127.0.0.1:'+str(self.server.server_port)
        if (self.path != '/job' or self.headers.get('Host') != address or
            self.headers.get('Origin') != 'http://'+address or
            self.headers.get_content_type() != 'application/json'):
            return self.send_error(403)
        try:
            n=int(self.headers['Content-Length'])
            if not 0<n<=48*1024*1024:
                raise ValueError('请求过大，请压缩背景后再试')
            data = handle(json.loads(self.rfile.read(n)))
            self.send(json.dumps(data).encode())
        except Exception as exc:
            self.send(json.dumps(dict(error=str(exc))).encode(),status=400)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--no-browser',action='store_true')
    args=parser.parse_args()
    with HTTPServer(('127.0.0.1',args.port),Handler) as server:
        url=f'http://127.0.0.1:{server.server_port}/'
        print(url,flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        server.serve_forever()
