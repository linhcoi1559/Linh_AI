"""Lò Content: actual workflow recordings or authored explanatory animations.

This entry point deliberately has no search-to-stock or photo fallback.
"""
from pathlib import Path
from nova_media_quality import MediaQualityError
from nova_video_motion import motion_builder
from giaima_doc_short_builder import build_doc_short, build_doc_long

ROOT = Path(__file__).resolve().parent.parent


@motion_builder('content_tutorial')
def build_content_video(spec, mode='short', out_dir=ROOT/'brains/Brain Default/lo-content-ai'):
    if mode != 'short':
        raise MediaQualityError('Lò Content is Shorts-only by owner instruction dated 2026-12-16; long builds are disabled.')
    for i, beat in enumerate(spec.get('beats') or []):
        if not beat.get('shots') and not beat.get('local_media'):
            raise MediaQualityError(f'Lò Content scene {i}: supply the actual recording or authored animation, not unrelated search footage.')
        if len(str(beat.get('visual_purpose','')).strip()) < 12:
            raise MediaQualityError(f'Lò Content scene {i}: state what operation or concept is demonstrated.')
    if not spec.get('beats'):
        raise MediaQualityError('Lò Content needs a narrated workflow shot plan.')
    spec.setdefault('brand_label','LÒ CONTENT AI')
    spec.setdefault('watermark','@LoContentAI')
    spec.setdefault('accent_hex','#087F83')
    return (build_doc_short if mode=='short' else build_doc_long)(spec,out_dir=Path(out_dir))
