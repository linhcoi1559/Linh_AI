import sys, tempfile, unittest, threading
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'server'))
import publishing_safety as s

class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.db=s.Ledger(Path(self.tmp.name)/'safety.sqlite3')

    def test_atomic_claim(self):
        results=[]; barrier=threading.Barrier(6)
        def claim():
            barrier.wait(); results.append(self.db.claim('same'))
        threads=[threading.Thread(target=claim) for _ in range(6)]
        for t in threads:t.start()
        for t in threads:t.join()
        self.assertEqual(sum(results),1)

    def test_timeout_never_reuploads(self):
        calls=[]
        def upload(): calls.append(1); raise TimeoutError()
        first=s.run_publish(self.db,'a',upload,lambda r:r)
        second=s.run_publish(self.db,'a',upload,lambda r:r)
        self.assertFalse(first['ok']); self.assertEqual(second['status'],'uncertain')
        self.assertEqual(len(calls),1)

    def test_processing_reconciles_without_upload(self):
        calls=[]; ready=[False]
        def upload():calls.append(1); return {'ok':False,'api_id':'123','status':'processing'}
        def verify(r):return dict(r,ok=ready[0],status='published' if ready[0] else 'processing')
        self.assertFalse(s.run_publish(self.db,'b',upload,verify)['ok'])
        ready[0]=True
        self.assertTrue(s.run_publish(self.db,'b',upload,verify)['ok'])
        self.assertEqual(calls,[1])

    def test_nested_failed_publish_not_success(self):
        r=s.curator_result({'ok':True,'published':{'ok':False,'error':'Meta rejected'}})
        self.assertFalse(r['ok']); self.assertEqual(r['status'],'failed')
        self.assertEqual(s.curator_result({'ok':True,'published':None})['status'],'draft')

    def test_daily_admission_shared_connections(self):
        second=s.Ledger(self.db.path)
        self.assertTrue(self.db.admit_ai('account',2,day='2026-12-10'))
        self.assertTrue(second.admit_ai('account',2,day='2026-12-10'))
        self.assertFalse(self.db.admit_ai('account',2,day='2026-12-10'))
        self.assertTrue(second.admit_ai('account',2,day='2026-12-11'))

    def test_cache_expiry(self):
        self.db.cache_put('prompt','answer',ttl=10,now=100)
        self.assertEqual(self.db.cache_get('prompt',now=105),'answer')
        self.assertIsNone(self.db.cache_get('prompt',now=111))

    def test_verified_duplicate_never_uploads(self):
        self.db.claim('c'); self.db.finish('c',{'ok':True,'api_id':'42','status':'published'})
        def no_upload():self.fail('duplicate upload')
        self.assertTrue(s.run_publish(self.db,'c',no_upload,lambda r:r)['already_published'])

    def test_definite_rejection_can_retry_after_correction(self):
        first=s.run_publish(self.db,'rejected',lambda:{'ok':False,'status':'rejected','error':'quality'},lambda r:r)
        self.assertEqual(first['status'],'rejected')
        second=s.run_publish(self.db,'rejected',lambda:{'ok':True,'api_id':'12'},lambda r:dict(r,ok=True,status='published'))
        self.assertTrue(second['ok'])

    def test_followup_side_effect_once(self):
        calls=[]
        s.followup_once(self.db,'follow',lambda:calls.append(1))
        s.followup_once(self.db,'follow',lambda:calls.append(1))
        self.assertEqual(calls,[1])

    def test_meta_processing_is_not_success(self):
        result=s.meta_result({'api_id':'12'},{'id':'12','status':{'video_status':'processing'}},True)
        self.assertFalse(result['ok'])
        self.assertFalse(s.meta_result({'api_id':'12'},{'id':'13','status':{'video_status':'ready'}},True)['ok'])

    def test_async_processing_never_reuploads(self):
        import asyncio
        calls=[]
        async def upload():calls.append(1); return {'video_id':'77','ok':False}
        async def verify(r):return dict(r,ok=False,status='processing')
        asyncio.run(s.run_publish_async(self.db,'async',upload,verify))
        asyncio.run(s.run_publish_async(self.db,'async',upload,verify))
        self.assertEqual(calls,[1])

    def test_processing_cannot_overwrite_published(self):
        self.db.claim('race')
        self.db.finish('race',{'ok':True,'status':'published','api_id':'a'})
        self.db.finish('race',{'ok':False,'status':'processing','api_id':'a'})
        self.assertEqual(self.db.read('race')['status'],'published')

    def test_standalone_recovery_lifecycle(self):
        import asyncio, types
        from unittest.mock import patch
        callbacks={}
        app=types.SimpleNamespace(state=types.SimpleNamespace(),on_event=lambda kind:lambda fn:callbacks.setdefault(kind,fn))
        s.install_recovery(app)
        async def run():
            with patch.dict(__import__('os').environ,{'JAVIS_STATE_DIR':self.tmp.name}),patch.object(s,'reconcile_pending',return_value=0) as check:
                # No ledger under the standard filename means no credential lookup or network.
                await callbacks['startup'](); await asyncio.sleep(0)
                check.assert_not_called()
                await callbacks['shutdown']()
                self.assertTrue(app.state.publishing_safety_recovery.cancelled())
        asyncio.run(run())

if __name__=='__main__': unittest.main()
