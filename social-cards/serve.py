#!/usr/bin/env python3
"""social-cards 本地服务：静态文件 + /__save 保存接口（POST JSON {path, content}）

用法：python3 serve.py [端口]        # 默认 41837
配合卡片编辑器的「保存修改」按钮，把浏览器里的修改直接写回文件夹里的 .html 文件。
安全限制：只允许写本目录（含子目录）下的 .html 文件。
"""
import json
import os
import sys
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

ROOT = os.path.dirname(os.path.abspath(__file__))


class CardHandler(SimpleHTTPRequestHandler):
    def do_POST(self):
        if not self.path.startswith('/__save'):
            self.send_error(404)
            return
        try:
            length = int(self.headers.get('Content-Length', 0))
            data = json.loads(self.rfile.read(length).decode('utf-8'))
            rel = data.get('path', '')
            base = os.path.realpath(ROOT)
            target = os.path.realpath(os.path.join(base, rel))
            if not target.startswith(base + os.sep) or not target.endswith('.html'):
                raise ValueError('只允许写本目录下的 .html 文件')
            with open(target, 'w', encoding='utf-8') as f:
                f.write(data.get('content', ''))
            self.__reply(200, {'ok': True, 'path': rel})
        except Exception as e:
            self.__reply(400, {'ok': False, 'error': str(e)})

    def __reply(self, code, obj):
        msg = json.dumps(obj).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(msg)))
        self.end_headers()
        self.wfile.write(msg)


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 41837
    os.chdir(ROOT)
    print(f'serving {ROOT} on http://127.0.0.1:{port}  (POST /__save 可写回 .html)')
    ThreadingHTTPServer(('127.0.0.1', port), CardHandler).serve_forever()
