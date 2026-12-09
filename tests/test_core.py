import copy
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Store, Invalid, assess, rank, validate_candidate, validate_task

class ProcurementTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/'test.sqlite3'
        self.store = Store(self.path)
        self.task = self.store.demo()

    def tearDown(self):
        self.tmp.cleanup()

    def best(self, task=None):
        return next(c for c in (task or self.task)['candidates'] if c.get('rank') == 1)

    def test_price_includes_shipping_and_quantity(self):
        winner = self.best()
        self.assertEqual(winner['total'], 98)
        self.assertTrue(winner['shop'].startswith('容与'))
        self.assertEqual(next(c for c in self.task['candidates'] if c['shop'].startswith('澄物'))['total'], 104)

    def test_primary_changes_result(self):
        by_review = self.store.preferences(self.task['id'], {'primary':'review','secondary':'price'})
        self.assertTrue(self.best(by_review)['shop'].startswith('简序'))
        by_dispatch = self.store.preferences(self.task['id'], {'primary':'dispatch','secondary':'review'})
        self.assertTrue(self.best(by_dispatch)['shop'].startswith('方寸'))

    def test_secondary_breaks_primary_tie(self):
        ready = [copy.deepcopy(c) for c in self.task['candidates'] if c['state']=='eligible'][:2]
        for c in ready:
            c['unitPrice']=10
            c['shipping']=0
        ready[0]['reviewRate']=90
        ready[1]['reviewRate']=99
        self.assertEqual(rank(self.task,ready)[0]['id'],ready[1]['id'])

    def test_unknown_shipping_is_not_free(self):
        candidate=next(c for c in self.task['candidates'] if c['shipping'] is None)
        self.assertEqual(candidate['state'],'pending')
        self.assertIsNone(candidate['total'])
        with self.assertRaises(Invalid):
            self.store.confirm(self.task['id'],candidate['id'],'buy_now')

    def test_spec_and_moq_are_hard_filters(self):
        excluded=[c for c in self.task['candidates'] if c['state']=='excluded']
        self.assertEqual(len(excluded),2)
        self.assertTrue(any('关键规格不一致' in c['reasons'] for c in excluded))
        self.assertTrue(any('起订量超过本次需求' in c['reasons'] for c in excluded))

    def test_numbers_without_evidence_do_not_qualify(self):
        candidate=copy.deepcopy(self.best())
        candidate['evidence']['shipping']=''
        self.assertEqual(assess(self.task,candidate)['state'],'pending')
        candidate=copy.deepcopy(self.best())
        candidate['reviewCount']=None
        self.assertEqual(assess(self.task,candidate)['state'],'pending')

    def test_irrelevant_unknown_metric_does_not_block(self):
        candidate=copy.deepcopy(self.best())
        candidate['dispatchDays']=None
        self.assertEqual(assess(self.task,candidate)['state'],'eligible')
        other={**self.task,'secondary':'dispatch'}
        self.assertEqual(assess(other,candidate)['state'],'pending')

    def test_availability_cannot_be_assumed(self):
        candidate=copy.deepcopy(self.best())
        candidate['available']=None
        self.assertEqual(assess(self.task,candidate)['state'],'pending')
        candidate['available']=False
        self.assertEqual(assess(self.task,candidate)['state'],'excluded')

    def test_no_duplicate_or_invalid_priorities(self):
        for patch in ({'primary':'price','secondary':'price'},{'primary':'other'}):
            with self.assertRaises(Invalid):
                self.store.preferences(self.task['id'],patch)

    def test_confirm_is_idempotent_and_snapshot_locked(self):
        candidate=self.best()
        one=self.store.confirm(self.task['id'],candidate['id'],'buy_now')
        two=self.store.confirm(self.task['id'],candidate['id'],'buy_now')
        self.assertEqual(one['id'],two['id'])
        self.assertEqual(len(self.store.get_task(self.task['id'])['plans']),1)
        with self.assertRaises(Invalid):
            self.store.update_candidate(self.task['id'],candidate['id'],{'unitPrice':1})
        with self.assertRaises(Invalid):
            self.store.preferences(self.task['id'],{'primary':'dispatch','secondary':'price'})

    def test_concurrent_confirm_does_not_duplicate(self):
        candidate=self.best()
        with ThreadPoolExecutor(max_workers=4) as pool:
            plans=list(pool.map(lambda _:self.store.confirm(self.task['id'],candidate['id'],'buy_now'),range(4)))
        self.assertEqual(len({p['id'] for p in plans}),1)

    def test_activity_never_reduces_current_total(self):
        candidate=self.best()
        self.assertEqual(candidate['activity']['status'],'verified')
        self.assertEqual(candidate['total'],98)
        plan=self.store.confirm(self.task['id'],candidate['id'],'wait')
        self.assertEqual(plan['status'],'waiting_activity')
        self.assertEqual(plan['platformCartStatus'],'not_connected')

    def test_repurchase_requires_fresh_verification(self):
        self.store.confirm(self.task['id'],self.best()['id'],'buy_now')
        new=self.store.repurchase(self.task['id'])
        self.assertNotEqual(new['id'],self.task['id'])
        candidate=new['candidates'][0]
        self.assertIsNone(candidate['unitPrice'])
        self.assertIsNone(candidate['shipping'])
        self.assertEqual(candidate['specStatus'],'unknown')
        self.assertEqual(candidate['activity']['status'],'unknown')
        self.assertEqual(candidate['state'],'pending')
        self.assertFalse(new['plans'])

    def test_live_and_demo_cannot_mix(self):
        with self.assertRaises(Invalid):
            self.store.import_candidates(self.task['id'],{'mode':'live','candidates':[self.best()]})

    def test_import_validation_preserves_existing_candidates(self):
        with self.assertRaises(Invalid):
            self.store.import_candidates(self.task['id'],{'mode':'demo','candidates':[self.best(),{'title':'bad'}]})
        self.assertEqual(len(self.store.get_task(self.task['id'])['candidates']),8)
        with self.assertRaises(Invalid):
            self.store.import_candidates(self.task['id'],{'mode':'demo','candidates':[self.best()]*11})

    def test_url_and_numeric_validation(self):
        for url in ['javascript:alert(1)','https://evil1688.com/x','https://1688.com.evil.test/x','https://user:pass@detail.1688.com/offer/1.html']:
            with self.assertRaises(Invalid):validate_candidate({**self.best(),'url':url},'live')
        for value in [float('nan'),float('inf'),-1,True]:
            with self.assertRaises(Invalid):validate_candidate({**self.best(),'shipping':value},'demo')

    def test_persisted_plan_survives_new_store(self):
        plan=self.store.confirm(self.task['id'],self.best()['id'],'buy_now')
        restored=Store(self.path).get_task(self.task['id'])
        self.assertEqual(restored['plans'][0],plan)

    def test_inquiries_are_grouped_and_exclude_rejected(self):
        groups=self.task['inquiries']
        ids={i for g in groups for i in g['candidateIds']}
        self.assertEqual(len(ids),6)
        for c in self.task['candidates']:
            self.assertEqual(c['id'] in ids,c['state']!='excluded')
        self.assertTrue(all('近期是否有活动' in g['message'] for g in groups))

    def test_fake_image_and_incomplete_verified_activity_rejected(self):
        with self.assertRaises(Invalid):
            validate_task({**self.task,'imageData':'data:image/png;base64,YWJj'})
        with self.assertRaises(Invalid):
            validate_candidate({**self.best(),'activity':{'status':'verified','benefit':'优惠'}},'demo')

if __name__=='__main__':
    unittest.main()
