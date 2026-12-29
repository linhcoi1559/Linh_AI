import unittest,tempfile,json,sys,subprocess
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import evening_long_dispatch as dispatch
import lo_content_ai_runner as lo
import la_sport_publish_0955 as morning

class NightRepairs(unittest.TestCase):
 def test_morning_pending_success_flag_is_not_public_confirmation(self):
  receipt={'success':True,'status':'processing','pending':True,'upload_complete':True,'publish_requested':True,'video_url':'https://youtu.be/existing'}
  proc=subprocess.CompletedProcess([],0,json.dumps(receipt),'')
  with patch.object(morning,'_wait_yt_profile_lock',return_value=True),patch.object(morning,'_release_yt_profile_lock'),patch.object(morning.subprocess,'run',return_value=proc):
   result=morning._run_youtube(Path('E:/isolated/clip.mp4'),'title','desc');self.assertFalse(result['success']);self.assertTrue(result['result']['pending'])
 def test_missing_la_does_not_discard_other_valid_targets(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'data').mkdir();accounts={a:{'channel_id':cid} for a,c,cid in dispatch.TARGETS};(root/'data/youtube_pw_accounts.json').write_text(json.dumps({'accounts':accounts}))
   for account,channel,cid in dispatch.TARGETS[1:]:
    q=root/'brains/Brain Default'/channel;q.mkdir(parents=True);v=q/'long-2026-12-13.mp4';v.write_bytes(b'x'*500001);v.with_suffix('.json').write_text(json.dumps({'title':'test','description':'desc'}));v.with_name(v.stem+'-thumb.jpg').write_bytes(b'thumb')
   issues=[];plan=dispatch.build_plan(root,'2026-12-13',issues);groups=dispatch.commands(root,plan)
   self.assertEqual(len(issues),1);self.assertEqual(issues[0]['channel'],'la-sport');self.assertEqual(groups['la'],[]);self.assertEqual(len(groups['shared_frost_lo']),2)
 def test_lo_pending_reserves_upload_and_advances_without_reupload(self):
  receipt={'success':True,'status':'processing','pending':True,'upload_complete':True,'publish_requested':True,'video_url':'https://youtu.be/existing'}
  with tempfile.TemporaryDirectory() as tmp:
   q=Path(tmp);v=q/'shorts-test.mp4';v.write_bytes(b'fixture');state={'posted':{v.name:{'tiktok_ok':True}}};proc=subprocess.CompletedProcess([],1,json.dumps(receipt),'')
   with patch.object(lo,'CHANNEL_DIR',q),patch.object(lo,'editorial_block_reason',return_value=None),patch.object(lo,'_load_posted',return_value=state),patch.object(lo,'_save_posted'),patch.object(lo,'acquire_pid_lock',return_value=True),patch.object(lo,'release_pid_lock'),patch.object(lo,'_get_meta',return_value=('title','desc',None)),patch.object(sys,'argv',['lo','--kind','shorts']),patch.object(lo.subprocess,'run',return_value=proc) as run:
    self.assertEqual(lo.main(),0);self.assertTrue(state['posted'][v.name]['youtube_pending']);self.assertFalse(state['posted'][v.name]['youtube_ok']);self.assertEqual(lo.main(),0);self.assertEqual(run.call_count,1)
 def test_dispatch_processing_is_not_public_or_failure(self):
  receipt={'success':True,'status':'processing','pending':True,'upload_complete':True,'publish_requested':True,'video_url':'https://youtu.be/existing'}
  with tempfile.TemporaryDirectory() as tmp,patch.object(dispatch.subprocess,'run',return_value=subprocess.CompletedProcess([],1,json.dumps(receipt),'')),patch.object(dispatch,'save_youtube_receipt') as save:
   result=dispatch.execute_group([('frost-long',['fixture'])],Path(tmp));self.assertEqual(result[0]['status'],'processing');self.assertEqual(result[0]['exit_code'],0);save.assert_not_called()

if __name__=='__main__':unittest.main()
