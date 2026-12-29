import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from nova_media_quality import (MediaQualityError, require_video_range, plan_shots,
                                reserve_shots, reset_usage, validate_story,
                                validate_sales_timeline, validate_visual_mix)


class QualityTests(unittest.TestCase):
    def test_short_source_is_rejected_not_looped(self):
        with self.assertRaises(MediaQualityError):
            require_video_range(Path('clip.mp4'), 2, 5, probe=lambda p: 6)

    def test_nonfinite_and_negative_offsets_rejected(self):
        for start, duration in [(-1, 2), (0, float('nan')), (0, 0)]:
            with self.assertRaises(MediaQualityError):
                require_video_range(Path('clip.mp4'), start, duration, probe=lambda p: 20)

    def test_explicit_shots_are_used_and_last_is_trimmed(self):
        shots = plan_shots({'shots': [{'file': 'a.mp4', 'start': 4, 'duration': 3},
                                      {'file': 'b.mp4', 'start': 7, 'duration': 4}]}, 5,
                           probe=lambda p: 20)
        self.assertEqual([(s['start'], s['duration']) for s in shots], [(4, 3), (7, 2)])

    def test_insufficient_plan_is_not_padded(self):
        with self.assertRaises(MediaQualityError):
            plan_shots({'shots': [{'file': 'a.mp4', 'duration': 2}]}, 8, probe=lambda p: 20)

    def test_plain_still_is_rejected(self):
        with self.assertRaises(MediaQualityError):
            plan_shots({'local_media': 'a.jpg'}, 4, probe=lambda p: 20)

    def test_evidence_still_needs_specific_annotation_and_short_duration(self):
        b = {'local_media': 'a.jpg', 'image_role': 'archival_evidence',
             'visual_purpose': 'Đối chiếu nét chữ trong tài liệu gốc'}
        self.assertEqual(plan_shots(b, 4, probe=lambda p: 20)[0]['kind'], 'image')
        with self.assertRaises(MediaQualityError):
            plan_shots(b, 20, probe=lambda p: 20)

    def test_repeated_span_rejected_even_with_file_alias(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); a = d/'a.mp4'; b = d/'b.mp4'
            a.write_bytes(b'identical video bytes'); b.write_bytes(a.read_bytes())
            reset_usage(d)
            reserve_shots(d, [{'file':str(a),'start':0,'duration':4,'kind':'video'}], 0)
            with self.assertRaises(MediaQualityError):
                reserve_shots(d, [{'file':str(b),'start':2,'duration':4,'kind':'video'}], 1)

    def test_adjacent_distinct_spans_allowed_and_ledger_written(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d); a=d/'a.mp4'; a.write_bytes(b'video'); reset_usage(d)
            reserve_shots(d,[{'file':str(a),'start':0,'duration':3,'kind':'video'}],0)
            reserve_shots(d,[{'file':str(a),'start':3,'duration':3,'kind':'video'}],1)
            self.assertEqual(len(json.loads((d/'visual-plan.json').read_text())['shots']),2)

    def test_duplicate_narration_is_rejected(self):
        sentence='This is a deliberately repeated narration sentence with enough meaningful words to detect padding.'
        with self.assertRaises(MediaQualityError):
            validate_story({'beats':[{'text':sentence},{'text':sentence}]})

    def test_distinct_narration_allowed(self):
        validate_story({'beats':[{'text':'Explain the first observation.'},{'text':'Test a different hypothesis.'}]})

    def test_long_photo_sales_hold_rejected(self):
        with self.assertRaises(MediaQualityError):
            validate_sales_timeline([{'dur':30,'scene':{'photo':'a.jpg','voice_text':'Mô tả áo đội thực tế'}}])

    def test_photo_only_album_is_not_a_product_demonstration(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'product.jpg';p.write_bytes(b'image')
            with self.assertRaises(MediaQualityError):
                validate_sales_timeline([{'dur':3,'scene':{'photo':str(p),'caption':'Chi tiết cổ áo đội bóng'}}])

    def test_concurrent_duplicate_reservations_are_atomic(self):
        from concurrent.futures import ThreadPoolExecutor
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);p=d/'a.mp4';p.write_bytes(b'video');reset_usage(d)
            def attempt(i):
                try:reserve_shots(d,[{'file':str(p),'start':0,'duration':3,'kind':'video'}],i);return 'ok'
                except MediaQualityError:return 'rejected'
            with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(attempt,[0,1]))
            self.assertCountEqual(results,['ok','rejected'])

    def test_failed_video_fetch_does_not_fall_back_to_image(self):
        import giaima_doc_short_builder as g
        with tempfile.TemporaryDirectory() as d, patch.object(g,'fetch_yt_clip',return_value=None), patch.object(g,'fetch_wikimedia_image') as image:
            with self.assertRaises(MediaQualityError):
                g._prepare_beat_media({'yt_query':'real event','img_query':'filler','image_role':'archival_evidence'},Path(d),0,4)
            image.assert_not_called()

    def test_low_level_both_documentary_formats_reject_short_input(self):
        import giaima_doc_short_builder as g
        with patch('nova_media_quality.media_duration',return_value=2), patch.object(g,'_run') as run:
            for fn in [g._prepare_video_clip,g._prepare_video_clip_16x9]:
                with self.assertRaises(MediaQualityError):fn(Path('a.mp4'),Path('out.mp4'),5,0)
            run.assert_not_called()

    def test_survival_low_level_rejects_short_input(self):
        import sinhton_24h_long_builder as s
        with patch('nova_media_quality.media_duration',return_value=2),patch.object(s,'_run') as run:
            with self.assertRaises(MediaQualityError):s._transform_survival_clip_16x9(Path('a.mp4'),Path('out.mp4'),5,0)
            run.assert_not_called()

    def test_documentary_cut_uses_requested_start_without_visual_loop(self):
        import giaima_doc_short_builder as g
        with patch('nova_media_quality.media_duration',return_value=20),patch.object(g,'_run') as run:
            g._prepare_video_clip(Path('a.mp4'),Path('out.mp4'),4,0,source_start=7)
            args=run.call_args.args[0]
            self.assertNotIn('-stream_loop',args)
            self.assertEqual(args[args.index('-ss')+1],'7')

    def test_image_album_fails_documentary_mix(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);p=d/'a.jpg';p.write_bytes(b'image');reset_usage(d)
            reserve_shots(d,[{'file':str(p),'start':0,'duration':4,'kind':'image'}],0)
            with self.assertRaises(MediaQualityError):validate_visual_mix(d)

    def test_content_tutorial_refuses_unrelated_search_fallback(self):
        from lo_content_video_builder import build_content_video
        with self.assertRaises(MediaQualityError):
            build_content_video({'slug':'test','beats':[{'text':'Explain this operation.','yt_query':'generic computer'}]})

    def test_original_platform_intervals_rejected_across_different_encodes(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);a=d/'a.mp4';b=d/'b.mp4';a.write_bytes(b'first encode');b.write_bytes(b'different section encode')
            for p,offset in [(a,10),(b,12)]:p.with_suffix('.source.json').write_text(json.dumps({'origin_id':'youtube:same-id','origin_start':offset}))
            reset_usage(d)
            reserve_shots(d,plan_shots({'local_media':str(a)},4,probe=lambda p:10),0)
            with self.assertRaises(MediaQualityError):reserve_shots(d,plan_shots({'local_media':str(b)},4,probe=lambda p:10),1)

    def test_video_duration_not_longer_container_audio(self):
        import nova_media_quality as q
        data=json.dumps({'streams':[{'duration':'2'}],'format':{'duration':'10'}}).encode()
        with patch.object(q.subprocess,'check_output',return_value=data) as probe:
            self.assertEqual(q.media_duration(Path('video-short-audio-long.mp4')),2)
            self.assertIn('v:0',probe.call_args.args[0])

    def test_authored_working_demo_does_not_require_fake_product_footage(self):
        validate_sales_timeline([{'dur':5,'scene':{'demo_type':'order_flow','demo_steps':['Ghi từng người','Đối chiếu tên số','Chốt danh sách']}}])

    def test_sales_timeline_has_no_unvalidated_tail(self):
        import asyncio
        import la_sport_sales_video_builder as s
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'vo_00.mp3').write_bytes(b'a'*1000)
            with patch.object(s,'_get_dur',return_value=2),patch.object(s.subprocess,'run'):
                timeline,total=asyncio.run(s._prepare_all_voices([{'voice_text':'Test scene','min_dur':30}],d,'unused','+0%'))
            self.assertEqual(total,timeline[-1]['end'])
            self.assertLess(total,3)

class EditorialGateTests(unittest.TestCase):
    def test_file_bound_review(self):
        import hashlib
        from nova_media_quality import editorial_block_reason
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'video.mp4';p.write_bytes(b'original')
            r=p.with_suffix('.quality-review.json')
            self.assertIsNone(editorial_block_reason(p))
            r.write_text(json.dumps({'status':'needs_correction','reason':'wrong scene'}))
            self.assertIn('wrong scene',editorial_block_reason(p))
            r.write_text(json.dumps({'status':'approved','sha256':hashlib.sha256(p.read_bytes()).hexdigest()}))
            self.assertIsNone(editorial_block_reason(p))
            p.write_bytes(b'different-video')
            self.assertIn('changed',editorial_block_reason(p))
            for invalid in ['[]','null','123','true']:
                r.write_text(invalid)
                self.assertIn('invalid',editorial_block_reason(p))
            r.write_text('invalid json')
            self.assertIn('invalid',editorial_block_reason(p))

    def test_new_output_without_review_is_held_legacy_unaffected(self):
        from nova_media_quality import editorial_block_reason
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'new.mp4';p.write_bytes(b'video')
            self.assertIsNone(editorial_block_reason(p))
            p.with_suffix('.motion.json').write_text(json.dumps({'quality_policy':'review_required_v1','editorial_verified':False}))
            self.assertIn('has not received',editorial_block_reason(p))

    def test_reviewed_bad_video_cannot_publish_even_force(self):
        import youtube_publisher_pw as yt
        import tiktok_publisher as tt
        import fb_personal_publisher as fb
        from precheck_common import nonempty_file
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'held.mp4';p.write_bytes(b'video')
            p.with_suffix('.quality-review.json').write_text(json.dumps({'status':'needs_correction','reason':'test hold'}))
            with patch.object(yt,'find_recent_duplicate',side_effect=AssertionError('must not proceed')):
                result=yt.upload_and_publish('not-real',str(p),'test',force=True)
                self.assertTrue(result['editorial_hold'])
            with patch.object(tt,'find_recent_duplicate',side_effect=AssertionError('must not proceed')):
                self.assertTrue(tt.upload_and_publish('not-real',str(p),'test',force=True)['editorial_hold'])
            self.assertFalse(fb.publish_post('not-real',media_paths=[str(p)],force=True))
            self.assertFalse(nonempty_file(p))

class PrecheckPostedTests(unittest.TestCase):
    def test_partial_platform_completion_does_not_request_sales_rebuild(self):
        import importlib.util,contextlib,io
        path=Path(__file__).resolve().parents[1]/'brains/Brain Default/Javis/scripts/la_sport_0830_precheck.py'
        spec=importlib.util.spec_from_file_location('la_precheck_test',path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
        state={'2026-12-12_0955':{'fb_done':True,'tiktok_done':True},'2026-12-12_1955':{'fb_done':True}}
        with patch.object(m,'today_str',return_value='2026-12-12'),patch.object(m,'load_json',return_value=state),patch.object(m,'nonempty_file',side_effect=lambda p,*args:p.name!='2026-12-12-0955-video.mp4'),patch.object(m,'is_dry_run',return_value=True),contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(m.main(),0)
        self.assertIn('precheck OK',out.getvalue())

class LongPlanDurationTests(unittest.TestCase):
    def test_two_minute_draft_cannot_count_as_planned_long(self):
        import nova_media_quality as q
        with tempfile.TemporaryDirectory() as d:
            for channel,low,high in [('sinh-ton-24h',900,1200),('giai-ma-xep-hang-60s',600,900),('nhip-cong-nghe-60s',480,720)]:
                p=Path(d)/channel/'long-test.mp4';p.parent.mkdir();p.write_bytes(b'file')
                with patch.object(q,'media_duration',return_value=140):self.assertIn('plan requires',q.editorial_block_reason(p))
                with patch.object(q,'media_duration',return_value=low):self.assertIsNone(q.long_plan_block_reason(p))
                with patch.object(q,'media_duration',return_value=high+1):self.assertIsNotNone(q.long_plan_block_reason(p))
                with patch.object(q,'media_duration',return_value=float('nan')):self.assertIsNotNone(q.long_plan_block_reason(p))


if __name__ == '__main__': unittest.main()
