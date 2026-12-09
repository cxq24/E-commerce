import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from core import Store

class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        server.STORE=Store(Path(cls.tmp.name)/'http.sqlite3')
        cls.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        cls.port=cls.http.server_address[1]
        cls.base=f'http://127.0.0.1:{cls.port}'
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown();cls.http.server_close();cls.tmp.cleanup()

    def request(self,path,data=None,**headers):
        req=urllib.request.Request(self.base+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json',**headers})
        return urllib.request.urlopen(req)

    def test_static_and_head(self):
        with self.request('/') as response:
            self.assertIn('选物',response.read().decode())
            self.assertEqual(response.headers['X-Content-Type-Options'],'nosniff')
        with urllib.request.urlopen(urllib.request.Request(self.base+'/',method='HEAD')) as response:
            self.assertEqual(response.status,200)
            self.assertEqual(response.read(),b'')

    def test_http_demo_confirm_and_exports(self):
        with self.request('/api/demo',{}) as response: task=json.load(response)
        best=next(c for c in task['candidates'] if c.get('rank')==1)
        with self.request(f"/api/tasks/{task['id']}/confirm",{'candidateId':best['id'],'decision':'wait'}) as response:
            plan=json.load(response)
        self.assertEqual(plan['platformCartStatus'],'not_connected')
        with self.request(f"/api/tasks/{task['id']}/export.csv") as response:
            self.assertTrue(response.read().startswith(b'\xef\xbb\xbf'))
        with self.request(f"/api/tasks/{task['id']}/export.json") as response:
            self.assertEqual(json.load(response)['plans'][0]['id'],plan['id'])

    def test_cross_origin_write_is_rejected(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.request('/api/demo',{},Origin='https://unrelated.invalid')
        self.assertEqual(ctx.exception.code,403)

    def test_cli_uses_running_api(self):
        cli=Path(__file__).resolve().parents[1]/'skills/procurement-selection/scripts/procurement.py'
        result=subprocess.run([sys.executable,str(cli),'--base',self.base,'demo'],capture_output=True,text=True,check=True)
        task=json.loads(result.stdout)
        self.assertEqual(task['mode'],'demo')
        self.assertNotIn('imageData',task)
        result=subprocess.run([sys.executable,str(cli),'--base',self.base,'task','--task',task['id']],capture_output=True,text=True,check=True)
        self.assertEqual(len(json.loads(result.stdout)['candidates']),8)

    def test_package_contains_skill_and_no_private_data(self):
        with self.request('/download/sourcing-studio.zip') as response:
            archive=zipfile.ZipFile(io.BytesIO(response.read()))
        names=archive.namelist()
        self.assertIn('sourcing-studio/skills/procurement-selection/SKILL.md',names)
        self.assertIn('sourcing-studio/avatars/expert.png',names)
        self.assertIn('sourcing-studio/server.py',names)
        self.assertFalse(any('/data/' in name or '.sqlite' in name or '__pycache__' in name for name in names))

    def test_csv_escapes_spreadsheet_formulas(self):
        with self.request('/api/demo',{}) as response:task=json.load(response)
        c=task['candidates'][0]
        with self.request(f"/api/tasks/{task['id']}/candidates/{c['id']}",{'shop':'=HYPERLINK("bad")'}) as response:response.read()
        with self.request(f"/api/tasks/{task['id']}/export.csv") as response:
            csv=response.read().decode('utf-8-sig')
        self.assertIn("'=HYPERLINK",csv)

if __name__=='__main__':unittest.main()
