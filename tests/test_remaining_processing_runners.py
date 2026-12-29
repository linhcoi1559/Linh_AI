import sys,json,subprocess,unittest,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import la_sport_schedule_runner as la
import frost_chronicles_runner as frost
import la_sport_publish_0955 as morning
from publisher_receipts import publisher_result

class RemainingProcessing(unittest.TestCase):
 def setUp(self):
  self.receipt={'success':False,'pending':True,'status':'processing','upload_complete':True,'publish_requested':True,'video_url':'https://youtu.be/existing'}
  self.proc=subprocess.CompletedProcess([],1,json.dumps(self.receipt),'')
 def test_nonzero_processing_is_opt_in(self):
  self.assertEqual(publisher_result(self.proc),{})
  self.assertEqual(publisher_result(self.proc,accept_processing=True),self.receipt)
  self.assertEqual(publisher_result(subprocess.CompletedProcess([],1,'{"success":true}',''),accept_processing=True),{})
 def test_la_reserves_without_fake_posted_or_false_error(self):
  state={};slot={};messages=[]
  with patch.object(la,'_save_state') as save:
   la._store_youtube_result(state,slot,messages,self.proc,self.proc.stdout)
   save.assert_called_once()
  self.assertTrue(slot['youtube_pending']);self.assertNotIn('youtube_done',slot)
  self.assertNotIn('Lỗi',' '.join(messages))
  with patch.object(la,'_save_state') as save:
   messages=[];slot={};la._store_youtube_result({},slot,messages,subprocess.CompletedProcess([],0,'',''),'')
   save.assert_not_called();self.assertIn('Lỗi',messages[0])
 def test_frost_reserves_pending_and_does_not_mark_posted(self):
  state={'posted':{}};video=Path('E:/isolated/shorts-test.mp4')
  with patch.object(sys,'argv',['frost','--kind','shorts']),patch.object(frost,'acquire_pid_lock',return_value=True),patch.object(frost,'release_pid_lock'),patch.object(frost,'_load_posted',return_value=state),patch.object(frost,'_find_next_video',return_value=video),patch.object(frost,'_get_meta',return_value=('title','desc',None)),patch.object(frost.subprocess,'run',return_value=self.proc),patch.object(frost,'_save_posted') as save:
   self.assertEqual(frost.main(),0);save.assert_called_once()
  self.assertEqual(state['posted'],{});self.assertEqual(state['pending'][video.name]['video_url'],self.receipt['video_url'])
 def test_morning_pending_is_accepted_but_not_published(self):
  state={}
  with tempfile.TemporaryDirectory() as d:
   q=Path(d);(q/'2026-12-13-0955-video.mp4').write_bytes(b'fixture');(q/'2026-12-13-0955-caption.txt').write_text('caption')
   with patch.object(sys,'argv',['morning','--date','2026-12-13']),patch.object(morning,'LA_SPORT_DIR',q),patch.object(morning,'_load_state',return_value=state),patch.object(morning,'_save_state'),patch.object(morning,'_acquire_lock',return_value=True),patch.object(morning,'_release_lock'),patch.object(morning,'_run_fb',return_value={'success':True}),patch.object(morning,'_run_tiktok',return_value={'success':True}),patch.object(morning,'_run_youtube',return_value={'success':False,'result':self.receipt}),self.assertRaises(SystemExit) as end:
    morning.main()
   self.assertEqual(end.exception.code,0);self.assertTrue(state['2026-12-13_0955']['youtube_pending']);self.assertNotIn('youtube_done',state['2026-12-13_0955'])
 def test_morning_wrapper_does_not_notify_false_failure(self):
  payload={'facebook':{'success':True},'tiktok':{'success':True},'youtube':{'success':False,'result':self.receipt}}
  proc=subprocess.CompletedProcess([],0,json.dumps(payload),'')
  with patch.object(la,'_SlotLock') as lock,patch.object(la,'ChromePauseGuard'),patch.object(la,'_load_state',return_value={}),patch.object(la,'_run_py',return_value=proc),patch.object(la,'send_telegram') as notify,patch.dict('os.environ',{'NOVA_NOTIFY_SUCCESS':'0'}):
   lock.return_value.__enter__.return_value.acquired=True
   self.assertEqual(la.cmd_publish_0955('2026-12-13'),0);notify.assert_not_called()

if __name__=='__main__':unittest.main()
