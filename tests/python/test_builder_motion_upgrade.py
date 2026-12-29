import copy
import importlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
import nova_video_motion as motion

class MotionTests(unittest.TestCase):
    def test_cut_plan_has_no_gap_or_duration_loss(self):
        shots=motion.shot_plan(10.1,3.5)
        self.assertEqual(shots[0]['start'],0)
        self.assertAlmostEqual(shots[-1]['end'],10.1)
        for a,b in zip(shots,shots[1:]):self.assertAlmostEqual(a['end'],b['start'])
        self.assertTrue(all(0<s['end']-s['start']<=3.5 for s in shots))

    def test_invalid_duration_rejected(self):
        for value in [0,-1,float('inf'),float('nan')]:
            with self.assertRaises(ValueError):motion.shot_plan(value)

    def test_subtitles_keep_all_words_and_fit_safe_phrases(self):
        text='Một ý tưởng rõ ràng có thể trở thành video chuyển động tự nhiên và dễ theo dõi.'
        cues=motion.subtitle_cues(text,2,9,max_words=6,max_chars=32)
        self.assertEqual(' '.join(c[2].replace(r'\N',' ') for c in cues),text)
        self.assertEqual(cues[0][0],2);self.assertEqual(cues[-1][1],9)
        self.assertTrue(all(len(c[2].split())<=6 for c in cues))

    def test_caption_cannot_inject_ass_commands(self):
        cues=motion.subtitle_cues(r'{\pos(0,0)} Xin chào',0,2)
        self.assertNotIn('{',cues[0][2]);self.assertNotIn('\\pos',cues[0][2])

    def test_nested_builder_finalizes_only_once(self):
        @motion.motion_builder('inner')
        def inner(spec,out):return out
        @motion.motion_builder('outer')
        def outer(spec,out):return inner(spec,out)
        spec={'slug':'sample','motion':{'enabled':True}};original=copy.deepcopy(spec)
        with patch.object(motion,'finish_video',return_value={'verified':True}) as finish:
            self.assertEqual(outer(spec,Path('fixture.mp4')),Path('fixture.mp4'))
            finish.assert_called_once();self.assertEqual(finish.call_args.kwargs['profile'],'outer')
        self.assertEqual(spec,original)

    def test_five_builder_modules_are_integrated(self):
        expected={'la_sport_split_news_builder':['build_video'],
                  'la_sport_sales_video_builder':['build_sales_video'],
                  'giaima_doc_short_builder':['build_doc_short','build_doc_long'],
                  'sinhton_24h_long_builder':['build_sinhton_long','build_sinhton_short'],
                  'english_story_builder':['build_english_story']}
        for module,functions in expected.items():
            mod=importlib.import_module(module)
            for name in functions:self.assertTrue(hasattr(getattr(mod,name),'__wrapped__'),module+'.'+name)

    def test_documentary_motion_filter_preserves_dimensions(self):
        f=motion.reframe_filter(1080,1920,20,interval=3.5)
        self.assertIn('scale=1080:1920',f);self.assertNotIn('setpts',f)

    def test_stageshow_text_validation(self):
        with self.assertRaises(ValueError):motion.validate_scene({'title':''})
        with self.assertRaises(ValueError):motion.validate_scene({'title':'Title','duration':0})

    def test_english_voice_does_not_leak_to_other_jobs(self):
        from concurrent.futures import ThreadPoolExecutor
        fn=lambda *a:None
        self.assertIsNone(motion.current_tts_provider())
        with motion.tts_provider(fn):
            self.assertIs(motion.current_tts_provider(),fn)
            with ThreadPoolExecutor(1) as pool:self.assertIsNone(pool.submit(motion.current_tts_provider).result())
        self.assertIsNone(motion.current_tts_provider())

    def test_each_profile_checks_actual_finished_media(self):
        for name in ['sports_news','sports_sales','documentary','survival','english']:
            @motion.motion_builder(name)
            def fake_builder(spec):return Path('finished.mp4')
            with patch.object(motion,'finish_video',return_value={'verified':True}) as finish:
                fake_builder({'slug':'sample'})
                self.assertEqual(finish.call_args.kwargs['profile'],name)

    def test_missing_audio_is_not_reported_success(self):
        with patch.object(motion,'probe_video',return_value={'duration':3,'width':640,'height':360,'has_audio':False}):
            with self.assertRaisesRegex(ValueError,'audio'):motion.finish_video(Path('f.mp4'),{},profile='test')

    def test_short_cues_use_shared_safe_phrase_splitter(self):
        import giaima_doc_short_builder as g
        text='One two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen.'
        cues=g._split_sub_cues(text,0,5,50)
        self.assertGreater(len(cues),1)
        self.assertEqual(' '.join(x[2] for x in cues),text)

    def test_karaoke_uses_real_boundaries(self):
        value=motion.karaoke_phrase([{'text':'Xin','offset_s':0,'duration_s':.5},{'text':'chào','offset_s':.5,'duration_s':.5}],.12,1.12)
        self.assertEqual(value,r'{\kf50}Xin {\kf50}chào')

    def test_invalid_slug_stops_before_touching_work_directory(self):
        called=[]
        @motion.motion_builder('test')
        def build(spec):called.append(1)
        with self.assertRaises(ValueError):build({'slug':'../../elsewhere'})
        self.assertEqual(called,[])

    def test_failed_stageshow_render_keeps_original_file(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'video.mp4';p.write_bytes(b'original video bytes')
            with patch.object(motion,'probe_video',return_value={'duration':10,'width':640,'height':360,'has_audio':True}),patch.object(motion,'render_stageshow_scene',side_effect=RuntimeError('fixture failure')):
                with self.assertRaises(RuntimeError):motion.finish_video(p,{'motion':{'stageshow':{'title':'Test','duration':2,'start':'midpoint'}}},profile='test')
            self.assertEqual(p.read_bytes(),b'original video bytes')

if __name__=='__main__':unittest.main()
