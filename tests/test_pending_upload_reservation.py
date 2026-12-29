import unittest,tempfile,sys,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import youtube_publisher_pw as y

class PendingReservation(unittest.TestCase):
 def test_completed_transfer_prevents_browser_even_when_forced(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);video=root/'shorts-test.mp4';video.write_bytes(b'fixture')
   with patch.object(y,'DATA_DIR',root),patch.object(y,'editorial_block_reason',return_value=None),patch.object(y,'_resolve_thumbnail_file',return_value=None),patch.object(y,'_upload_and_publish_inner') as upload:
    r=y._save_processing_receipt('test',video,'title','https://youtu.be/abc123')
    for force in [False,True]:self.assertEqual(y.upload_and_publish('test',str(video),'title',force=force),r)
    upload.assert_not_called()
    self.assertIsNone(y._existing_processing_receipt('test',video,'different title'))
    path=root/'youtube_pending_uploads/test-shorts-test.json';r['upload_complete']=False;path.write_text(json.dumps(r))
    self.assertIsNone(y._existing_processing_receipt('test',video,'title'))

if __name__=='__main__':unittest.main()
