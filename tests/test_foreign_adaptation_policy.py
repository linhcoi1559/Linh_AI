import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('quality',ROOT/'tools/nova_media_quality.py')
q=importlib.util.module_from_spec(spec);spec.loader.exec_module(q)

class ForeignPolicyTests(unittest.TestCase):
    def test_original_camera_rejected(self):
        self.assertIn('foreign viral',q.foreign_adaptation_block_reason(Path('E:/NovaMedia/brains/Brain Default/sinh-ton-24h/unreviewed.mp4')))

    def test_technology_and_sport_exempt(self):
        for slug in ['nhip-cong-nghe-60s','la-sport']:
            self.assertIsNone(q.foreign_adaptation_block_reason(Path('E:/NovaMedia')/slug/'example.mp4'))

    def test_evidence_bound_to_file_and_requires_subtitles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'sinh-ton-24h';root.mkdir();video=root/'demo.mp4';video.write_bytes(b'fixture-video')
            evidence={'sha256':q._identity(video),'source_footage_used':True,'sources':[{'url':'https://example.org/source','origin_language':'ru','usage_permission':'fixture license evidence','viral_evidence':'fixture metric evidence'}], 'translation':{'reviewed':True,'file':'translation.txt'},'subtitles':{'reviewed':True,'file':'translated.srt'},'thumbnail':'thumbnail.jpg'}
            (root/'translation.txt').write_text('Reviewed translation');(root/'thumbnail.jpg').write_bytes(b'fixture')
            video.with_suffix('.adaptation.json').write_text(json.dumps(evidence))
            self.assertIn('subtitles',q.foreign_adaptation_block_reason(video))
            (root/'translated.srt').write_text('1\n00:00:00,000 --> 00:00:01,000\nExample\n')
            self.assertIsNone(q.foreign_adaptation_block_reason(video))
            evidence['sha256']='wrong';video.with_suffix('.adaptation.json').write_text(json.dumps(evidence))
            self.assertIn('does not match',q.foreign_adaptation_block_reason(video))

if __name__=='__main__':unittest.main()
