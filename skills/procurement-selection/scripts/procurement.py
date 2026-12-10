#!/usr/bin/env python3
"""WorkBuddy's local bridge to Sourcing Studio. Python standard library only."""
import argparse
import base64
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description='1688选品本地工作台CLI，不操作电商账号或支付')
    parser.add_argument('--base', default='http://127.0.0.1:3000', help='本机采购工作台地址')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('list')
    commands.add_parser('demo')
    for command in ('task','inquiries','image','import','update','preferences','confirm','repurchase','export','workflow'):
        sub = commands.add_parser(command)
        sub.add_argument('--task', required=True, help='真实采购单ID')
        if command in ('import','update','preferences','workflow'):
            sub.add_argument('--file', required=True, help='UTF-8 JSON文件路径')
        if command in ('update','confirm'):
            sub.add_argument('--candidate', required=True)
        if command == 'confirm':
            sub.add_argument('--decision', choices=['buy_now','wait'], required=True)
        if command in ('image','export'):
            sub.add_argument('--output', required=True)
    create = commands.add_parser('create')
    create.add_argument('--file', required=True)
    options = parser.parse_args()
    parsed = urllib.parse.urlparse(options.base)
    if parsed.scheme != 'http' or parsed.hostname not in ('localhost','127.0.0.1','::1') or parsed.username or parsed.password:
        parser.error('CLI仅连接本机工作台；请在运行WorkBuddy的同一台电脑启动server.py')

    def request(path, body=None):
        data = None if body is None else json.dumps(body,ensure_ascii=False).encode()
        req = urllib.request.Request(options.base.rstrip('/')+path,data=data,headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(req, timeout=20) as response:
            return json.load(response)

    def file_data():
        return json.loads(Path(options.file).read_text(encoding='utf-8-sig'))

    command = options.command
    if command == 'list':
        result = request('/api/tasks')
    elif command == 'demo':
        result = request('/api/demo', {})
    elif command == 'create':
        result = request('/api/tasks',file_data())
    else:
        path='/api/tasks/'+urllib.parse.quote(options.task,safe='')
        if command == 'task':
            result = request(path)
        elif command == 'inquiries':
            result = request(path)['inquiries']
        elif command == 'image':
            image = request(path).get('imageData')
            if not image:
                raise ValueError('本采购单没有原图，请向用户获取；不要使用示例图片代替')
            Path(options.output).write_bytes(base64.b64decode(image.split(',',1)[1]))
            result={'saved':str(Path(options.output).resolve()),'note':'这是用户原图；上传1688搜图前确认用户意图'}
        elif command == 'export':
            Path(options.output).write_text(json.dumps(request(path),ensure_ascii=False,indent=2),encoding='utf-8')
            result={'saved':str(Path(options.output).resolve())}
        elif command == 'import':
            result = request(path+'/import',file_data())
        elif command == 'update':
            result = request(path+'/candidates/'+urllib.parse.quote(options.candidate,safe=''),file_data())
        elif command == 'preferences':
            result = request(path+'/preferences',file_data())
        elif command == 'workflow':
            result = request(path+'/workflow',file_data())
        elif command == 'confirm':
            result = request(path+'/confirm',{'candidateId':options.candidate,'decision':options.decision})
        elif command == 'repurchase':
            result = request(path+'/repurchase',{})
    if isinstance(result,dict) and 'imageData' in result:
        result['hasImage']=bool(result.pop('imageData'))
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':
    try:
        main()
    except urllib.error.HTTPError as error:
        try:
            print(json.loads(error.read()).get('error',str(error)),file=sys.stderr)
        except (ValueError,UnicodeError):
            print(str(error),file=sys.stderr)
        sys.exit(1)
    except (ValueError,OSError,urllib.error.URLError) as error:
        print(str(error),file=sys.stderr)
        sys.exit(1)
