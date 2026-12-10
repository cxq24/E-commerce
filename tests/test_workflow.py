import copy
import tempfile
import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Store, Invalid, assess

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.store=Store(Path(self.tmp.name)/'workflow.sqlite3')
        self.task=self.store.demo()
        self.id=self.task['id']
        self.pause={'action':'pause','kind':'slider','stage':'detail_verification','tabRef':'tab-7',
                    'pageUrl':'https://detail.1688.com/offer/123.html?token=do-not-save#fragment',
                    'completedUrls':['https://detail.1688.com/offer/123.html?x=1'], 'note':'原标签出现滑块，等待用户处理'}

    def tearDown(self):self.tmp.cleanup()

    def test_pause_persists_progress_and_strips_session_params(self):
        task=self.store.workflow(self.id,self.pause)
        self.assertEqual(task['workflow']['state'],'waiting_user')
        self.assertEqual(task['workflow']['pageUrl'],'https://detail.1688.com/offer/123.html')
        self.assertEqual(task['workflow']['completedUrls'],['https://detail.1688.com/offer/123.html'])
        self.assertEqual(len(task['candidates']),8)
        self.assertEqual(Store(self.store.path).get_task(self.id)['workflow'],task['workflow'])

    def test_user_resume_is_not_verification_success(self):
        task=self.store.workflow(self.id,self.pause)
        challenge=task['workflow']['challenge']
        task=self.store.workflow(self.id,{'action':'request_resume'})
        self.assertEqual(task['workflow']['state'],'recheck_required')
        candidate=next(c for c in task['candidates'] if c.get('rank')==1)
        with self.assertRaises(Invalid):self.store.confirm(self.id,candidate['id'],'buy_now')
        with self.assertRaises(Invalid):self.store.workflow(self.id,{'action':'checkpoint','tabRef':'tab-7'})
        task=self.store.workflow(self.id,{'action':'verify','verificationId':challenge['id'],'tabRef':'tab-7',
            'pageUsable':True,'verificationPresent':False,'evidence':'原标签可见规格选项及商品标题，滑块对话框已消失'})
        self.assertEqual(task['workflow']['state'],'running')
        self.assertNotIn('challenge',task['workflow'])
        self.assertEqual(task['workflow']['stage'],'detail_verification')
        self.store.confirm(self.id,candidate['id'],'buy_now')

    def test_verify_requires_same_tab_and_current_challenge(self):
        task=self.store.workflow(self.id,self.pause)
        key=task['workflow']['challenge']['id']
        self.store.workflow(self.id,{'action':'request_resume'})
        correct={'action':'verify','verificationId':key,'tabRef':'tab-7','pageUsable':True,'verificationPresent':False,'evidence':'目标页面恢复'}
        for patch in [{'tabRef':'another-tab'},{'verificationId':'old-id'},{'pageUsable':False},{'verificationPresent':True},{'evidence':''}]:
            with self.assertRaises(Invalid):self.store.workflow(self.id,{**correct,**patch})
        self.assertEqual(self.store.get_task(self.id)['workflow']['state'],'recheck_required')

    def test_checkpoint_cannot_bypass_challenge(self):
        self.store.workflow(self.id,self.pause)
        with self.assertRaises(Invalid):self.store.workflow(self.id,{'action':'checkpoint','tabRef':'tab-7'})

    def test_hard_denial_stops_task(self):
        task=self.store.workflow(self.id,{**self.pause,'kind':'risk_control'})
        self.assertEqual(task['workflow']['state'],'blocked')
        for action in ({'action':'request_resume'},self.pause,{'action':'checkpoint','tabRef':'tab-7'}):
            with self.assertRaises(Invalid):self.store.workflow(self.id,action)

    def test_image_first_candidates_require_origin(self):
        task={**self.task,'mode':'live','imageData':'has-original-image','method':'image'}
        c=copy.deepcopy(next(c for c in self.task['candidates'] if c.get('rank')==1))
        self.assertEqual(assess(task,c)['state'],'pending')
        c.update(sourceMethod='keyword',sourceEvidence='关键词搜索结果')
        self.assertIn('未获准使用非图搜候选',assess(task,c)['reasons'])
        c.update(sourceMethod='image',sourceEvidence='用户原图上传后的1688图搜结果中选取')
        self.assertEqual(assess(task,c)['state'],'eligible')

    def test_keyword_fallback_requires_explicit_approval(self):
        with self.assertRaises(Invalid):self.store.workflow(self.id,{'action':'allow_keyword_fallback','approved':False,'reason':'图搜不可用'})
        task=self.store.workflow(self.id,{'action':'allow_keyword_fallback','approved':True,'reason':'图搜无合适结果，用户点选同意补搜'})
        candidate=copy.deepcopy(next(c for c in task['candidates'] if c.get('rank')==1))
        candidate.update(sourceMethod='keyword',sourceEvidence='关键词补搜结果')
        task.update(mode='live',imageData='has-original-image',method='image')
        self.assertEqual(assess(task,candidate)['state'],'eligible')

    def test_repeated_pause_keeps_verification_identity(self):
        a=self.store.workflow(self.id,self.pause)
        b=self.store.workflow(self.id,self.pause)
        self.assertEqual(a['workflow']['challenge']['id'],b['workflow']['challenge']['id'])

if __name__=='__main__':unittest.main()
