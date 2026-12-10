"""Procurement comparison engine. No platform credentials or payment operations."""
from __future__ import annotations
import copy
import base64
import datetime as dt
import json
import math
import os
import sqlite3
import uuid
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from urllib.parse import urlparse

BASE = Path(__file__).resolve().parent
METRICS = {'price': '价格', 'review': '评价表现', 'dispatch': '发货速度'}
STAGES = {'image_search', 'candidate_collection', 'detail_verification', 'supplier_inquiry', 'comparison'}
CHALLENGES = {'slider', 'image_captcha', 'login', 'sms', 'scan', 'risk_control'}

class Invalid(ValueError):
    pass

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def short_id(prefix):
    return prefix + uuid.uuid4().hex[:12]

def number(value, label, minimum=0, maximum=10000000, nullable=True, integer=False):
    if value is None or value == '':
        if nullable:
            return None
        raise Invalid(f'{label}不能为空')
    if isinstance(value, bool):
        raise Invalid(f'{label}必须是数字')
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise Invalid(f'{label}必须是数字')
    if not math.isfinite(n) or not minimum <= n <= maximum or (integer and n != int(n)):
        raise Invalid(f'{label}超出范围或格式不正确')
    return int(n) if integer else n

def clean_text(value, limit=2000):
    if not isinstance(value, str):
        raise Invalid('文本字段格式不正确')
    if len(value) > limit:
        raise Invalid(f'文本长度不能超过 {limit} 字符')
    return value.strip()

def validate_task(data):
    if not isinstance(data, dict):
        raise Invalid('采购需求必须是对象')
    title = clean_text(data.get('title', ''), 200)
    spec = clean_text(data.get('spec', ''), 3000)
    if not title or not spec:
        raise Invalid('请填写商品名称和要核对的关键规格')
    first, second = data.get('primary'), data.get('secondary')
    if first not in METRICS or second not in METRICS or first == second:
        raise Invalid('请点选两个不同的主次侧重点')
    method = data.get('method', 'image')
    if method not in ('image', 'repurchase'):
        raise Invalid('未知的采购方式')
    image = data.get('imageData', '')
    if image:
        if not isinstance(image, str) or len(image) > 7*1024*1024 or ',' not in image:
            raise Invalid('图片格式错误或超过5MB')
        header, encoded = image.split(',', 1)
        if header not in ('data:image/png;base64','data:image/jpeg;base64','data:image/webp;base64'):
            raise Invalid('仅接受PNG、JPG、WebP图片')
        try:
            raw = base64.b64decode(encoded, validate=True)
        except ValueError:
            raise Invalid('图片编码无效')
        matches = (header.startswith('data:image/png') and raw.startswith(b'\x89PNG\r\n\x1a\n')) or (header.startswith('data:image/jpeg') and raw.startswith(b'\xff\xd8\xff')) or (header.startswith('data:image/webp') and raw.startswith(b'RIFF') and raw[8:12] == b'WEBP')
        if not matches or len(raw) > 5*1024*1024:
            raise Invalid('图片内容与格式不匹配，或超过5MB')
    return {'title': title, 'spec': spec, 'quantity': number(data.get('quantity'), '采购数量', 1, 100000, False, True),
            'primary': first, 'secondary': second, 'method': method, 'imageData': image}

def validate_candidate(data, mode):
    if not isinstance(data, dict):
        raise Invalid('每个候选商品必须是对象')
    result = {}
    for key, limit in [('title', 300), ('shop', 200), ('spec', 2000), ('url', 2000), ('unit', 30), ('reply', 6000)]:
        result[key] = clean_text(data.get(key, ''), limit)
    if not result['title'] or not result['shop']:
        raise Invalid('商品标题和店铺不能为空')
    if result['url']:
        parsed = urlparse(result['url'])
        host = parsed.hostname or ''
        if parsed.scheme != 'https' or not (host == '1688.com' or host.endswith('.1688.com')) or parsed.username or parsed.password:
            raise Invalid('商品链接必须是 https 的 1688 官方域名链接')
    elif mode == 'live':
        raise Invalid('真实候选必须提供1688商品链接')
    status = data.get('specStatus', 'unknown')
    if status not in ('confirmed', 'unknown', 'mismatch'):
        raise Invalid('规格核实状态不正确')
    result['specStatus'] = status
    result['sourceMethod'] = data.get('sourceMethod', 'unknown')
    if result['sourceMethod'] not in ('image', 'keyword', 'history', 'unknown'):
        raise Invalid('候选发现方式不正确')
    result['sourceEvidence'] = clean_text(data.get('sourceEvidence', ''), 2000)
    result['available'] = data.get('available')
    if result['available'] is not None and not isinstance(result['available'], bool):
        raise Invalid('在售状态必须是布尔值或null')
    for key, label, maximum, integer in [
        ('unitPrice', '单价', 10000000, False), ('shipping', '本次数量的运费', 10000000, False),
        ('moq', '起订量', 1000000, True), ('reviewRate', '好评比例', 100, False),
        ('reviewCount', '评价样本量', 1000000000, True), ('sales', '销量', 1000000000, True),
        ('dispatchDays', '预计发货天数', 365, False)]:
        result[key] = number(data.get(key), label, 0 if key != 'moq' else 1, maximum, integer=integer)
    evidence = data.get('evidence', {})
    if not isinstance(evidence, dict):
        raise Invalid('信息来源必须是对象')
    result['evidence'] = {key: clean_text(evidence.get(key, ''), 2000) for key in ('spec', 'price', 'shipping', 'moq', 'review', 'sales', 'dispatch')}
    activity = data.get('activity', {})
    if not isinstance(activity, dict):
        raise Invalid('活动信息必须是对象')
    activity_status = activity.get('status', 'unknown')
    if activity_status not in ('unknown', 'none', 'announced', 'verified'):
        raise Invalid('活动核实状态不正确')
    result['activity'] = {'status': activity_status, **{key: clean_text(activity.get(key, ''), 2000)
                            for key in ('startsAt', 'benefit', 'conditions', 'evidence')}}
    if activity_status == 'verified' and not all(result['activity'][x] for x in ('startsAt', 'benefit', 'conditions', 'evidence')):
        raise Invalid('活动条件已核实，需要填写开始时间、优惠、适用条件和来源')
    if result['activity']['startsAt']:
        try:
            dt.date.fromisoformat(result['activity']['startsAt'])
        except ValueError:
            raise Invalid('活动开始时间必须为 YYYY-MM-DD')
    result['capturedAt'] = clean_text(data.get('capturedAt', now()), 80)
    try:
        dt.datetime.fromisoformat(result['capturedAt'].replace('Z', '+00:00'))
    except ValueError:
        raise Invalid('采集时间格式不正确')
    return result

def money(value):
    return float(Decimal(str(value)).quantize(Decimal('.01'), rounding=ROUND_HALF_UP))

def assess(task, candidate):
    c = copy.deepcopy(candidate)
    excluded, pending = [], []
    evidence = c['evidence']
    if task['mode'] == 'live' and task.get('imageData') and task['method'] == 'image':
        fallback = task.get('workflow', {}).get('allowKeywordFallback', False)
        if c.get('sourceMethod', 'unknown') == 'unknown' or not c.get('sourceEvidence'):
            pending.append('图搜来源待记录')
        elif c['sourceMethod'] != 'image' and not (c['sourceMethod'] == 'keyword' and fallback):
            pending.append('未获准使用非图搜候选')
    if c['available'] is False:
        excluded.append('商品不在售')
    elif c['available'] is None:
        pending.append('在售状态待核实')
    if c['specStatus'] == 'mismatch':
        excluded.append('关键规格不一致')
    elif c['specStatus'] != 'confirmed' or not evidence['spec']:
        pending.append('关键规格待核实')
    if c['moq'] is None or not evidence['moq']:
        pending.append('起订量待核实')
    elif c['moq'] > task['quantity']:
        excluded.append('起订量超过本次需求')
    for field, label in [('unitPrice', '单价'), ('shipping', '运费')]:
        ev = 'price' if field == 'unitPrice' else field
        if c[field] is None or not evidence[ev]:
            pending.append(label + '待核实')
    for metric in (task['primary'], task['secondary']):
        if metric == 'review' and (c['reviewRate'] is None or not c['reviewCount'] or not evidence['review']):
            pending.append('评价比例及样本量待核实')
        if metric == 'dispatch' and (c['dispatchDays'] is None or not evidence['dispatch']):
            pending.append('发货时间待核实')
    c['total'] = money(Decimal(str(c['unitPrice'])) * task['quantity'] + Decimal(str(c['shipping']))) if c['unitPrice'] is not None and c['shipping'] is not None else None
    c['state'] = 'excluded' if excluded else ('pending' if pending else 'eligible')
    c['reasons'] = excluded + list(dict.fromkeys(pending))
    return c

def rank(task, candidates):
    assessed = [assess(task, c) for c in candidates]
    def metric(c, name):
        return c['total'] if name == 'price' else (-c['reviewRate'] if name == 'review' else c['dispatchDays'])
    ready = sorted([c for c in assessed if c['state'] == 'eligible'], key=lambda c: (metric(c, task['primary']), metric(c, task['secondary']), c['id']))
    for position, c in enumerate(ready, 1):
        c['rank'] = position
    remainder = [c for c in assessed if c['state'] != 'eligible']
    return ready + remainder

def inquiries(task, candidates):
    groups = {}
    for c in candidates:
        assessment = assess(task, c)
        if assessment['state'] == 'excluded':
            continue
        group = groups.setdefault(c['shop'], {'shop': c['shop'], 'candidateIds': [], 'items': []})
        group['candidateIds'].append(c['id'])
        group['items'].append(f"商品：{c['title']}\n链接：{c['url'] or '演示商品，无真实链接'}\n请确认是否满足：{task['spec']}\n采购数量：{task['quantity']}{c['unit'] or '件'}")
    for group in groups.values():
        group['message'] = '您好，想采购以下商品，请协助确认：\n\n' + '\n\n'.join(group.pop('items')) + '\n\n1. 上述规格是否一致？如有差异请说明。\n2. 按以上数量，当前单价、运费、起订量分别是多少？\n3. 目前有现货吗，最晚什么时候能发货？\n4. 近期是否有活动？请说明开始日期、优惠内容、门槛和适用规格。谢谢。'
    return list(groups.values())

def procurement_brief(task):
    kind = '在本人1688历史订单中匹配原购商品及规格；不要自动替换，无法唯一匹配时让我选择。' if task['method'] == 'repurchase' else ('优先使用1688官方以图搜图：读取本任务原图、找到页面实际搜图入口、上传原图、确认已进入图片搜索结果；不得直接改为关键词搜索。图搜不可用时说明原因，只有用户同意后才记录关键词补搜授权。' if task.get('imageData') else '本任务尚未提供原图。可请用户补图后优先以图搜图；没有原图时使用已确认的商品名称与规格搜索，不能声称做过图片搜索。')
    return f'''请使用「1688 选品助手」技能执行采购任务 {task['id']}。
{kind}
商品：{task['title']}
必须满足的规格：{task['spec']}
采购数量：{task['quantity']}
最看重：{METRICS[task['primary']]}；其次看重：{METRICS[task['secondary']]}。

请先读取本地采购工作台 /api/tasks/{task['id']} 的需求。候选最多10个，不足不凑数。平台推荐只是候选来源，需逐个核对规格、起订量、按本次数量的单价和运费。记录每个候选的sourceMethod及sourceEvidence，图搜相似度不代表规格一致。
每完成一个页面保存checkpoint。遇到滑块、图片验证码、短信或扫码验证时，用workflow pause保存同一浏览器标签的引用、所在阶段和已完成商品链接，暂停受阻操作并提示我在原浏览器处理。不要反复刷新、自动猜解或尝试绕过。本人点「已处理，请复核」只是恢复请求；你必须在原标签读取验证消失且目标页面可用的证据，再用workflow verify恢复。明确风控拒绝时标记blocked并停止该平台。
通过已登录浏览器读取页面；不要读取、导出或要求粘贴Cookie。图片请使用随本任务提供的原图，未提供时先让我补充，不能用示例图片代替。
只有我确认发送后才向实际店铺发送合并询价消息；只询问候选商品的规格、报价、发货和活动。保留页面/客服来源和采集时间，未知字段填null，不得猜测好评比例或销量。
使用技能自带CLI将真实候选导入本任务。当前任务模式：{task['mode']}；演示任务不能导入真实候选，请先在工作台新建真实任务。
先生成比较和推荐，等我确认；本版不提交订单、不付款。工作台中的「待购清单」是本地记录，不代表1688购物车。'''

class Store:
    def __init__(self, path=None):
        self.path = Path(path or os.environ.get('SOURCING_DB', str(BASE / 'data' / 'sourcing.sqlite3')))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,payload TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS candidates(id TEXT PRIMARY KEY,task_id TEXT NOT NULL,payload TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS plans(id TEXT PRIMARY KEY,task_id TEXT NOT NULL,payload TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT,task_id TEXT,event TEXT,payload TEXT,created_at TEXT);''')

    def connection(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def event(self, db, task_id, event, payload):
        db.execute('INSERT INTO events(task_id,event,payload,created_at) VALUES(?,?,?,?)', (task_id, event, json.dumps(payload, ensure_ascii=False), now()))

    def create_task(self, data, mode='live'):
        task = {'id': short_id('task_'), **validate_task(data), 'mode': mode, 'createdAt': now(), 'status': 'sourcing'}
        with self.connection() as db:
            db.execute('INSERT INTO tasks VALUES(?,?)', (task['id'], json.dumps(task, ensure_ascii=False)))
            self.event(db, task['id'], 'task_created', {'mode': mode})
        return self.get_task(task['id'])

    def list_tasks(self):
        with self.connection() as db:
            tasks = [json.loads(row['payload']) for row in db.execute('SELECT payload FROM tasks ORDER BY rowid DESC LIMIT 100')]
            return [{k:v for k,v in t.items() if k != 'imageData'} for t in tasks]

    def preferences(self, task_id, data):
        task = self.get_task(task_id)
        preferences = validate_task({**task, **{k: data[k] for k in ('primary','secondary') if k in data}})
        with self.connection() as db:
            if db.execute('SELECT 1 FROM plans WHERE task_id=?', (task_id,)).fetchone():
                raise Invalid('方案已确认，请复用方案建立新采购单后调整偏好')
            raw = {k:v for k,v in task.items() if k not in ('candidates','plans','inquiries','brief')}
            raw.update(preferences)
            db.execute('UPDATE tasks SET payload=? WHERE id=?', (json.dumps(raw, ensure_ascii=False), task_id))
            self.event(db, task_id, 'preferences_updated', {'primary': raw['primary'], 'secondary': raw['secondary']})
        return self.get_task(task_id)

    def workflow(self, task_id, data):
        """Persist browser-reported progress. Never solves or independently verifies CAPTCHA."""
        action = data.get('action')
        with self.connection() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT payload FROM tasks WHERE id=?', (task_id,)).fetchone()
            if not row:
                raise Invalid('采购单不存在')
            task = json.loads(row['payload'])
            if task['status'] == 'confirmed':
                raise Invalid('方案已确认，请在新的采购单执行采集')
            flow = task.setdefault('workflow', {'state':'ready', 'stage':'image_search', 'allowKeywordFallback':False, 'completedUrls':[]})
            if flow['state'] == 'blocked':
                raise Invalid('平台已明确拒绝访问，本采购任务停止；请通过平台正常渠道处理')
            if action == 'allow_keyword_fallback':
                if data.get('approved') is not True or not clean_text(data.get('reason',''), 1000):
                    raise Invalid('关键词补搜需要用户明确同意，并记录图搜不可用的原因')
                flow['allowKeywordFallback'] = True
                flow['fallbackReason'] = clean_text(data['reason'],1000)
            elif action == 'request_resume':
                if flow['state'] != 'waiting_user':
                    raise Invalid('当前不在等待人工验证状态')
                flow['state'] = 'recheck_required'
                flow['resumeRequestedAt'] = now()
            elif action == 'verify':
                challenge = flow.get('challenge',{})
                if flow['state'] != 'recheck_required' or data.get('verificationId') != challenge.get('id'):
                    raise Invalid('需先由用户请求复核，且必须使用当前验证记录ID')
                if data.get('tabRef') != flow.get('tabRef'):
                    raise Invalid('必须在原浏览器标签中复核，不能换会话冒充恢复')
                evidence = clean_text(data.get('evidence',''),2000)
                if data.get('pageUsable') is not True or data.get('verificationPresent') is not False or not evidence:
                    raise Invalid('需记录验证已消失且目标页面可用的实际观察依据')
                flow.update({'state':'running','lastVerification':{**challenge,'browserReportedAt':now(),'evidence':evidence}})
                flow.pop('challenge',None)
            elif action in ('checkpoint','pause'):
                if action == 'checkpoint' and flow['state'] in ('waiting_user','recheck_required','blocked'):
                    raise Invalid('验证尚未处理或平台拒绝访问，不能直接续跑')
                stage = data.get('stage',flow.get('stage','image_search'))
                if stage not in STAGES:
                    raise Invalid('未知采集阶段')
                tab_ref = clean_text(data.get('tabRef',''),100)
                if not tab_ref:
                    raise Invalid('需要原浏览器标签引用，供人工接管及复核')
                def safe_url(value):
                    value=clean_text(value,2000)
                    if not value:
                        return ''
                    parsed=urlparse(value)
                    host=parsed.hostname or ''
                    if parsed.scheme!='https' or not (host=='1688.com' or host.endswith('.1688.com')) or parsed.username or parsed.password:
                        raise Invalid('进度仅接受1688官方HTTPS页面')
                    # Do not persist tokens or session-bound query parameters.
                    return parsed._replace(query='',fragment='').geturl()
                urls=data.get('completedUrls',flow.get('completedUrls',[]))
                if not isinstance(urls,list) or len(urls)>100:
                    raise Invalid('已完成商品链接列表格式不正确')
                flow.update({'stage':stage,'tabRef':tab_ref,'pageUrl':safe_url(data.get('pageUrl','')),
                             'completedUrls':list(dict.fromkeys(safe_url(u) for u in urls if u)),
                             'note':clean_text(data.get('note',''),1000)})
                if action == 'pause':
                    kind=data.get('kind')
                    if kind not in CHALLENGES:
                        raise Invalid('未知验证类型')
                    old=flow.get('challenge',{})
                    flow['challenge'] = old if old.get('kind')==kind and flow['state']=='waiting_user' else {'id':short_id('verify_'),'kind':kind,'createdAt':now()}
                    flow['state']='blocked' if kind=='risk_control' else 'waiting_user'
                else:
                    flow['state']='running'
            else:
                raise Invalid('未知工作流操作')
            flow['updatedAt']=now()
            db.execute('UPDATE tasks SET payload=? WHERE id=?',(json.dumps(task,ensure_ascii=False),task_id))
            self.event(db,task_id,'workflow_'+action,{'state':flow['state'],'stage':flow['stage']})
        return self.get_task(task_id)

    def get_task(self, task_id):
        with self.connection() as db:
            row = db.execute('SELECT payload FROM tasks WHERE id=?', (task_id,)).fetchone()
            if row is None:
                raise Invalid('采购单不存在')
            task = json.loads(row['payload'])
            candidates = [json.loads(r['payload']) for r in db.execute('SELECT payload FROM candidates WHERE task_id=? ORDER BY rowid', (task_id,))]
            plans = [json.loads(r['payload']) for r in db.execute('SELECT payload FROM plans WHERE task_id=? ORDER BY rowid DESC', (task_id,))]
        ranked = rank(task, candidates)
        return {**task, 'candidates': ranked, 'plans': plans, 'inquiries': inquiries(task, candidates), 'brief': procurement_brief(task)}

    def import_candidates(self, task_id, data):
        task = self.get_task(task_id)
        if not isinstance(data, dict) or data.get('mode') != task['mode']:
            raise Invalid('数据模式与采购单不一致，禁止混用示例与真实商品')
        records = data.get('candidates')
        if not isinstance(records, list) or not 1 <= len(records) <= 10:
            raise Invalid('一次导入1至10个候选，不能凑数或超过候选池上限')
        validated = [validate_candidate(r, task['mode']) for r in records]
        urls = [c['url'] for c in validated if c['url']]
        if len(urls) != len(set(urls)):
            raise Invalid('存在重复商品链接，请先合并同一商品')
        with self.connection() as db:
            if db.execute('SELECT 1 FROM plans WHERE task_id=?', (task_id,)).fetchone():
                raise Invalid('本采购单已有确认方案；请新建或复用方案，避免改动已确认记录')
            db.execute('DELETE FROM candidates WHERE task_id=?', (task_id,))
            for c in validated:
                c['id'] = short_id('item_')
                db.execute('INSERT INTO candidates VALUES(?,?,?)', (c['id'], task_id, json.dumps(c, ensure_ascii=False)))
            self.event(db, task_id, 'candidates_imported', {'count': len(validated), 'mode': task['mode']})
        return self.get_task(task_id)

    def update_candidate(self, task_id, candidate_id, changes):
        task = self.get_task(task_id)
        original = next((c for c in task['candidates'] if c['id'] == candidate_id), None)
        if original is None:
            raise Invalid('候选商品不存在')
        validated = validate_candidate({**original, **changes}, task['mode'])
        validated['id'] = candidate_id
        with self.connection() as db:
            if db.execute('SELECT 1 FROM plans WHERE task_id=?', (task_id,)).fetchone():
                raise Invalid('方案已确认，原始核验记录已锁定')
            db.execute('UPDATE candidates SET payload=? WHERE id=? AND task_id=?', (json.dumps(validated, ensure_ascii=False), candidate_id, task_id))
            self.event(db, task_id, 'candidate_updated', {'id': candidate_id})
        return self.get_task(task_id)

    def confirm(self, task_id, candidate_id, decision):
        if decision not in ('buy_now', 'wait'):
            raise Invalid('请选择现在采购或等待活动')
        with self.connection() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT payload FROM tasks WHERE id=?', (task_id,)).fetchone()
            if not row:
                raise Invalid('采购单不存在')
            task = json.loads(row['payload'])
            if task.get('workflow',{}).get('state') in ('waiting_user','recheck_required','blocked'):
                raise Invalid('浏览器验证尚未完成复核，不能确认本次采集方案')
            candidates = [json.loads(r['payload']) for r in db.execute('SELECT payload FROM candidates WHERE task_id=?', (task_id,))]
            candidate = next((c for c in rank(task, candidates) if c['id'] == candidate_id), None)
            if not candidate or candidate['state'] != 'eligible':
                raise Invalid('规格、报价及侧重点信息尚未核实，不能确认该商品')
            existing = db.execute('SELECT payload FROM plans WHERE task_id=?', (task_id,)).fetchone()
            if existing:
                plan = json.loads(existing['payload'])
                if plan['candidate']['id'] == candidate_id and plan['decision'] == decision:
                    return plan
                raise Invalid('本采购单已有确认方案，请创建新采购单')
            plan = {'id': short_id('plan_'), 'taskId': task_id, 'mode': task['mode'], 'title': task['title'],
                    'spec': task['spec'], 'quantity': task['quantity'], 'primary': task['primary'], 'secondary': task['secondary'],
                    'candidate': candidate, 'decision': decision, 'confirmedAt': now(),
                    'status': 'waiting_activity' if decision == 'wait' else 'selected', 'platformCartStatus': 'not_connected'}
            db.execute('INSERT INTO plans VALUES(?,?,?)', (plan['id'], task_id, json.dumps(plan, ensure_ascii=False)))
            task['status'] = 'confirmed'
            db.execute('UPDATE tasks SET payload=? WHERE id=?', (json.dumps(task, ensure_ascii=False), task_id))
            self.event(db, task_id, 'plan_confirmed', {'planId': plan['id'], 'decision': decision})
            return plan

    def repurchase(self, task_id):
        old = self.get_task(task_id)
        if not old['plans']:
            raise Invalid('请先确认一个采购方案')
        plan = old['plans'][0]
        task = self.create_task({**old, 'method': 'repurchase'}, old['mode'])
        c = copy.deepcopy(plan['candidate'])
        # Historical observations are not evidence of current price, stock or dispatch.
        c.update({'specStatus': 'unknown', 'unitPrice': None, 'shipping': None, 'moq': None,
                  'reviewRate': None, 'reviewCount': None, 'sales': None, 'dispatchDays': None,
                  'evidence': {}, 'activity': {}, 'reply': '', 'capturedAt': now()})
        return self.import_candidates(task['id'], {'mode': old['mode'], 'candidates': [c]})

    def demo(self):
        task = self.create_task({'title': '透明带盖收纳盒', 'spec': 'PP材质，透明带盖，约28×18×15cm；不接受无盖款',
                                'quantity': 10, 'primary': 'price', 'secondary': 'review'}, 'demo')
        rows = [
            ('澄物家居', 8.9, 15, 97.2, 320, 3, 1, 'confirmed'),
            ('简序日用', 9.8, 8, 99.1, 580, 2, 1, 'confirmed'),
            ('方寸工厂', 10.5, 0, 98.4, 218, 1, 1, 'confirmed'),
            ('容与生活', 8.6, 12, 96.8, 426, 5, 1, 'confirmed'),
            ('轻居优品', 5.2, 8, 95.2, 80, 2, 1, 'mismatch'),
            ('集物供应', 6.5, 20, 97.6, 166, 3, 100, 'confirmed'),
            ('一格日用', 8.2, None, 98.6, 272, 2, 1, 'confirmed'),
            ('素物仓储', 8.5, 10, None, None, None, 1, 'unknown'),
        ]
        candidates = []
        for i, (shop, price, shipping, review, count, days, moq, spec_status) in enumerate(rows):
            ev = {key: '演示来源：虚构页面数据，仅用于体验筛选，不代表真实商品或商家承诺。' for key in ('spec', 'price', 'shipping', 'moq', 'review', 'sales', 'dispatch')}
            c = {'title': ('无盖透明收纳盒' if spec_status == 'mismatch' else 'PP透明带盖收纳盒 28×18×15cm'), 'shop': shop + '（示例）',
                 'spec': '无盖款' if spec_status == 'mismatch' else task['spec'], 'url': '', 'unit': '个', 'unitPrice': price,
                 'shipping': shipping, 'moq': moq, 'reviewRate': review, 'reviewCount': count, 'sales': (i+2)*256,
                 'dispatchDays': days, 'specStatus': spec_status, 'available': True, 'evidence': ev, 'activity': {'status': 'none'}, 'capturedAt': now()}
            if i == 3:
                c['activity'] = {'status': 'verified', 'startsAt': (dt.date.today()+dt.timedelta(days=3)).isoformat(),
                    'benefit': '商品金额满80元减5元（演示）', 'conditions': '此规格适用，需领券，不与其他券叠加；运费不参与',
                    'evidence': '演示客服回复：三天后有满80减5活动，具体以届时结算为准。'}
            candidates.append(c)
        return self.import_candidates(task['id'], {'mode': 'demo', 'candidates': candidates})
