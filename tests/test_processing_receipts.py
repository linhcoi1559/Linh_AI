import unittest,json,sys,subprocess,importlib
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from publisher_receipts import is_processing_receipt
class ProcessingTests(unittest.TestCase):
 def test_strict_pending_contract(self):
  r={'upload_complete':True,'publish_requested':True,'video_url':'https://youtu.be/test','pending':True,'success':False}
  self.assertTrue(is_processing_receipt(r))
  for key in ['upload_complete','publish_requested','video_url']:
   bad=dict(r);bad.pop(key);self.assertFalse(is_processing_receipt(bad))
  self.assertFalse(is_processing_receipt({}));self.assertFalse(is_processing_receipt({'success':False}))
 def test_both_runners_reserve_and_do_not_report_false_failure(self):
  for module in ['sinhton_24h_runner','nhip_cong_nghe_runner','giai_ma_xep_hang_runner']:
   with self.subTest(module=module):
    m=importlib.import_module(module);state={'posted':{},'posted_slots':{}};video=Path('E:/isolated-test/shorts-test.mp4')
    receipt={'success':False,'status':'processing','pending':True,'upload_complete':True,'publish_requested':True,'video_url':'https://youtu.be/existing-upload'}
    proc=subprocess.CompletedProcess([],1,json.dumps(receipt),'')
    with ExitStack() as stack:
     stack.enter_context(patch.object(m,'_load_posted',return_value=state));stack.enter_context(patch.object(m,'_find_unposted_video',return_value=video));stack.enter_context(patch.object(m,'_metadata_for_video',return_value=('test title','test description')));stack.enter_context(patch.object(m,'_wait_profile_lock',return_value=True))
     stack.enter_context(patch.object(m,'_release_file' if module!='nhip_cong_nghe_runner' else '_release_profile_lock'))
     run=stack.enter_context(patch.object(m.subprocess,'run',return_value=proc));notify=stack.enter_context(patch.object(m,'send_telegram'));save=stack.enter_context(patch.object(m,'_save_posted'))
     self.assertEqual(m._run_main('shorts'),0);notify.assert_not_called();save.assert_called_once();self.assertNotIn(video.name,state['posted']);self.assertEqual(state['posted_slots'],{});self.assertEqual(state['pending'][video.name]['video_url'],receipt['video_url'])
     run.reset_mock();self.assertEqual(m._run_main('shorts'),0);run.assert_not_called()
if __name__=='__main__':unittest.main()
