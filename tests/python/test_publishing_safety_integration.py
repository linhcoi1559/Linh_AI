"""Offline integration tests: all Meta, credentials and post hooks are mocked."""
import asyncio, os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch, Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'server'))
import publishing_safety as s
import fb_group_curator as group
import fb_video_publisher as video

class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.media=self.root/'clip.mp4'; self.media.write_bytes(b'test media')
        self.db=s.Ledger(self.root/'state.sqlite3')
        self.enter=__import__('contextlib').ExitStack(); self.addCleanup(self.enter.close)
        self.enter.enter_context(patch.object(s,'ledger',return_value=self.db))
        self.enter.enter_context(patch.object(group,'get_target_page_token',return_value=('123','fake','Page','page')))
        self.enter.enter_context(patch.object(video,'get_page_credentials',return_value=('123','fake','Page')))
        self.history={'processed_posts':{'post':{'processed_video':str(self.media),'media_type':'video'}}}
        self.enter.enter_context(patch.object(group,'load_history',return_value=self.history))

    def test_processing_does_not_fallback_to_browser(self):
        with patch.object(group,'_publish_post_to_page_api',return_value={'ok':False,'api_id':'42','page_id':'123','page_key':'personal','post_id':'post'} ) as upload, \
             patch.object(s,'verify_meta',side_effect=lambda r,*a:dict(r,ok=False,status='processing')), \
             patch.object(group,'publish_post_to_page_playwright',create=True) as browser:
            r=group.publish_post_to_page('post')
            self.assertFalse(r['ok']); self.assertEqual(r['status'],'processing'); browser.assert_not_called()
            group.publish_post_to_page('post'); self.assertEqual(upload.call_count,1)

    def test_legacy_history_reuses_existing_meta_id(self):
        self.history['processed_posts']['post'].update(status='published',published_api_id='old',published_page='Page')
        with patch.object(group,'_publish_post_to_page_api') as upload, \
             patch.object(s,'verify_meta',side_effect=lambda r,*a:dict(r,ok=True,status='published')), \
             patch.object(s,'finalize_receipt',side_effect=lambda r:r):
            r=group.publish_post_to_page_api('post'); self.assertTrue(r['ok']); upload.assert_not_called()
            self.assertEqual(r['api_id'],'old')

    def test_recovery_runs_finalizer_without_upload(self):
        key='recovery'; self.db.claim(key)
        self.db.finish(key,{'status':'processing','ok':False,'api_id':'42','page_id':'123','page_key':'personal','post_id':'post'})
        with patch.object(s,'verify_meta',side_effect=lambda r,*a:dict(r,ok=True,status='published')), \
             patch.object(s,'finalize_receipt',side_effect=lambda r:r) as finalize, \
             patch.object(group,'_publish_post_to_page_api') as upload:
            self.assertEqual(s.reconcile_pending(),1); finalize.assert_called_once(); upload.assert_not_called()
            self.assertEqual(self.db.read(key)['status'],'published')

    def test_async_adapter_recovery_runs_finalizer_once(self):
        ready=[False]
        async def verify(r,*a):return dict(r,ok=ready[0],status='published' if ready[0] else 'processing')
        with patch.object(video,'_publish_video_to_facebook',__import__('unittest.mock',fromlist=['AsyncMock']).AsyncMock(return_value={'ok':False,'video_id':'42','page_id':'123'})) as upload, \
             patch.object(s,'verify_meta_async',side_effect=verify), \
             patch.object(s,'finalize_receipt',side_effect=lambda r:r) as finalize:
            self.assertFalse(asyncio.run(video.publish_video_to_facebook(self.media))['ok'])
            ready[0]=True
            self.assertTrue(asyncio.run(video.publish_video_to_facebook(self.media))['ok'])
            self.assertTrue(asyncio.run(video.publish_video_to_facebook(self.media))['already_published'])
            self.assertEqual(upload.call_count,1); finalize.assert_called_once()

    def test_article_budget_and_cache_apply_across_calls(self):
        calls=[]
        @s.editorial_job
        def ask(prompt):
            if not s.admit_editorial('account','fake'):return ''
            calls.append(prompt); return 'answer:'+prompt
        @s.editorial_scope
        def article():return [ask('hook'),ask('hook'),ask('caption'),ask('proof')]
        with patch.dict(os.environ,{'NOVA_EDITORIAL_ARTICLE_CALLS':'2','NOVA_EDITORIAL_DAILY_CALLS':'10','NOVA_EDITORIAL_CACHE_NAMESPACE':''}):
            r=article(); self.assertEqual(calls,['hook','caption']); self.assertEqual(r[-1],'')

    def test_quota_denial_does_not_call_network(self):
        client=Mock()
        with patch.dict(os.environ,{'NOVA_EDITORIAL_DAILY_CALLS':'0'}):
            response=s.editorial_post(client,'p','a','https://invalid.test')
        self.assertEqual(response.status_code,429); client.post.assert_not_called()

    def test_raw_upload_is_not_reported_published(self):
        from unittest.mock import AsyncMock
        client=AsyncMock()
        response=Mock(status_code=200); response.json.return_value={'id':'new-video'}
        client.post.return_value=response
        with patch.object(video,'check_deduplication',return_value=None), \
             patch.object(video.httpx,'AsyncClient') as factory, \
             patch.object(video,'post_first_comment') as comment,patch.object(video,'save_history') as history:
            factory.return_value.__aenter__.return_value=client
            r=asyncio.run(video._publish_video_to_facebook(self.media,first_comment='hello'))
            self.assertFalse(r['ok']); self.assertEqual(r['status'],'processing')
            comment.assert_not_called(); history.assert_not_called()

    def test_finalization_failure_does_not_reupload(self):
        calls=[]
        def upload():calls.append(1); return {'api_id':'9'}
        def fail(r):raise OSError('history disk unavailable')
        self.assertFalse(s.run_publish(self.db,'disk',upload,fail)['ok'])
        self.assertFalse(s.run_publish(self.db,'disk',upload,fail)['ok'])
        self.assertEqual(calls,[1])

    def test_legacy_receipt_does_not_add_comments(self):
        r={'api_id':'old','page_id':'123','page_key':'personal','post_id':'post','legacy_receipt':True,'url':'https://example.test/post'}
        with patch.object(group,'save_history'),patch.object(group,'post_top_comment_to_page') as comment:
            self.assertTrue(group.finalize_published_receipt(r,'fake','Page')['already_published'])
            comment.assert_not_called()

    def test_background_recovery_preserves_first_comment_once(self):
        from unittest.mock import AsyncMock
        r={'video_id':'bg42','page_id':'123','video_path':str(self.media),'first_comment':'hello','post_url':'https://example.test/post'}
        history=[]
        with patch.object(video,'load_history',side_effect=lambda:list(history)), \
             patch.object(video,'save_history',side_effect=lambda records:history.__setitem__(slice(None),records)), \
             patch.object(video,'post_first_comment',AsyncMock(return_value='comment42')) as comment:
            video.finalize_published_receipt(r,'fake'); video.finalize_published_receipt(r,'fake')
            self.assertEqual(comment.call_count,1); self.assertEqual(len(history),1)

    def test_recovery_rotates_past_unready_receipts(self):
        seen=[]
        for i in range(7):
            self.db.claim(str(i)); self.db.finish(str(i),{'ok':False,'status':'processing','api_id':str(i),'page_id':'123','page_key':'personal'})
        def verify(r,*a):seen.append(r['api_id']); return dict(r,ok=False,status='processing')
        with patch.object(s,'verify_meta',side_effect=verify):
            s.reconcile_pending(5); s.reconcile_pending(5)
        self.assertEqual(len(set(seen)),7)

    def test_internal_budget_does_not_poison_provider_cooldown(self):
        import grok_engine as engine
        with patch.dict(os.environ,{'NOVA_EDITORIAL_DAILY_CALLS':'0'}), \
             patch.object(engine,'get_xai_api_key',return_value='fake'), \
             patch.object(engine,'_LAST_XAI_KEY','fake',create=True),patch.object(engine,'_XAI_SKIP_UNTIL',0), \
             patch.object(engine,'_save_llm_cooldown_state') as save, \
             patch.object(engine,'_call_deepseek_fallback',return_value=''),patch.object(engine,'_call_chatgpt_oauth_fallback',return_value=''):
            self.assertEqual(engine.call_grok_chat('budget cooldown test'),'')
            self.assertEqual(engine._XAI_SKIP_UNTIL,0); save.assert_not_called()

    def test_force_is_rejected_explicitly(self):
        r=asyncio.run(video.publish_video_to_facebook(self.media,force=True))
        self.assertFalse(r['ok']); self.assertEqual(r['status'],'rejected')

    def test_personal_receipt_does_not_dispatch_inherited_hooks(self):
        receipt={'api_id':'new42','page_id':'123','page_key':'personal',
                 'post_id':'post','media_type':'video','url':'https://example.test/post'}
        with patch.object(group,'save_history'),patch.object(group,'post_top_comment_to_page') as comment:
            first=group.finalize_published_receipt(receipt,'fake','Personal Page')
            second=group.finalize_published_receipt(receipt,'fake','Personal Page')
            self.assertTrue(first['ok']);self.assertTrue(second['ok'])
            self.assertEqual(self.history['processed_posts']['post']['published_page'],'Personal Page')
            comment.assert_not_called()

if __name__=='__main__':unittest.main()
