"""Small local workspace server; uses only Python's standard library."""
import argparse
import csv
import io
import json
import mimetypes
import os
import re
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from core import BASE, Store, Invalid, METRICS

MAX_BODY = 12 * 1024 * 1024
STORE = Store()

class Handler(BaseHTTPRequestHandler):
    def response(self, status, body, content_type='application/json; charset=utf-8', filename=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Cache-Control', 'no-store')
        if filename:
            self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path = urlparse(self.path).path
        try:
            if path == '/api/tasks':
                return self.response(200, STORE.list_tasks())
            match = re.fullmatch(r'/api/tasks/(task_[a-f0-9]{12})', path)
            if match:
                return self.response(200, STORE.get_task(match[1]))
            match = re.fullmatch(r'/api/tasks/(task_[a-f0-9]{12})/export\.(json|csv|md)', path)
            if match:
                task = STORE.get_task(match[1])
                if match[2] == 'json':
                    return self.response(200, task, filename=f'{match[1]}.json')
                if match[2] == 'md':
                    body = task['brief'] + '\n\n原始图片需在WorkBuddy中单独附上。\n'
                    return self.response(200, body, 'text/markdown; charset=utf-8', f'{match[1]}-brief.md')
                stream = io.StringIO()
                writer = csv.writer(stream)
                writer.writerow(['数据模式','商品','店铺','规格','数量','单价','运费','含运费总价','评价比例','评价样本量','预计发货天数','核验状态','待核实或排除原因','活动','商品链接','采集时间'])
                for c in task['candidates']:
                    values = [task['mode'], c['title'], c['shop'], c['spec'], task['quantity'], c['unitPrice'], c['shipping'], c['total'], c['reviewRate'], c['reviewCount'], c['dispatchDays'], c['state'], '；'.join(c['reasons']), c['activity']['benefit'], c['url'], c['capturedAt']]
                    # Prevent spreadsheet formula injection from imported merchant text.
                    writer.writerow([("'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v) for v in values])
                return self.response(200, '\ufeff'+stream.getvalue(), 'text/csv; charset=utf-8', f'{match[1]}-comparison.csv')
            if path == '/download/sourcing-studio.zip':
                memory = io.BytesIO()
                with zipfile.ZipFile(memory, 'w', zipfile.ZIP_DEFLATED) as archive:
                    for file in BASE.rglob('*'):
                        relative = file.relative_to(BASE)
                        if file.is_file() and not any(part in ('data','__pycache__','node_modules') for part in relative.parts) and file.suffix != '.zip':
                            archive.write(file, 'sourcing-studio/' + str(relative))
                return self.response(200, memory.getvalue(), 'application/zip', 'sourcing-studio.zip')
            if path == '/':
                path = '/index.html'
            if path.startswith('/web/'):
                path = path[4:]
            file = (BASE / 'web' / path.lstrip('/')).resolve()
            if not file.is_relative_to((BASE/'web').resolve()) or not file.is_file():
                return self.response(404, {'error':'页面不存在'})
            return self.response(200, file.read_bytes(), mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
        except Invalid as error:
            self.response(400, {'error':str(error)})

    def do_POST(self):
        # Same-origin browser mutations; no cross-origin credentials or permissive CORS.
        origin = self.headers.get('Origin')
        if origin and urlparse(origin).netloc != self.headers.get('Host'):
            return self.response(403, {'error':'拒绝跨站写入'})
        if self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
            return self.response(415, {'error':'请使用JSON请求'})
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= MAX_BODY:
                raise Invalid('请求体为空或超过12MB')
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise Invalid('请求数据必须是对象')
            path = urlparse(self.path).path
            if path == '/api/demo':
                return self.response(201, STORE.demo())
            if path == '/api/tasks':
                return self.response(201, STORE.create_task(data))
            match = re.fullmatch(r'/api/tasks/(task_[a-f0-9]{12})/(import|confirm|repurchase|preferences|workflow)', path)
            if match:
                task_id, action = match.groups()
                if action == 'import':
                    return self.response(200, STORE.import_candidates(task_id, data))
                if action == 'confirm':
                    return self.response(200, STORE.confirm(task_id, data.get('candidateId'), data.get('decision')))
                if action == 'preferences':
                    return self.response(200, STORE.preferences(task_id, data))
                if action == 'workflow':
                    return self.response(200, STORE.workflow(task_id, data))
                return self.response(201, STORE.repurchase(task_id))
            match = re.fullmatch(r'/api/tasks/(task_[a-f0-9]{12})/candidates/(item_[a-f0-9]{12})', path)
            if match:
                return self.response(200, STORE.update_candidate(match[1], match[2], data))
            return self.response(404, {'error':'接口不存在'})
        except (Invalid, ValueError, TypeError) as error:
            self.response(400, {'error':str(error)})

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=3000)
    parser.add_argument('--host', default='127.0.0.1')
    options = parser.parse_args()
    print(f'Sourcing Studio: http://{options.host}:{options.port}', flush=True)
    ThreadingHTTPServer((options.host, options.port), Handler).serve_forever()
