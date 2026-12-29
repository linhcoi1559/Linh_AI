"""Editorial media coverage: no implicit image fallback, loops or repeated spans.

Technical provenance is not a factual/editorial approval of a narration.
"""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import threading


class MediaQualityError(ValueError):
    pass


_lock = threading.RLock()
_usage: dict[str, list[dict]] = {}
_hash_cache: dict[tuple, str] = {}
_duration_cache: dict[tuple, float] = {}
_duration_lock = threading.Lock()
IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.bmp'}
VIDEO_EXTENSIONS = {'.mp4', '.mov', '.mkv', '.webm', '.ogv', '.ogg', '.avi', '.m4v'}


def media_duration(path):
    p = Path(path)
    st = p.stat()
    key = (str(p.resolve()), st.st_mtime_ns, st.st_size)
    with _duration_lock:
        if key in _duration_cache:
            return _duration_cache[key]
        data = json.loads(subprocess.check_output([
            'ffprobe', '-v', 'error', '-select_streams','v:0',
            '-show_entries', 'stream=duration', '-of', 'json', str(p)], timeout=40))
        streams=data.get('streams') or []
        if not streams: raise MediaQualityError(f'{p.name}: no video stream.')
        value=streams[0].get('duration')
        if value not in (None,'N/A'):
            res = float(value)
            _duration_cache[key] = res
            return res
        # WebM/OGV may lack stream duration. Inspect video packets, never substitute
        # container duration (which may belong to a much longer audio stream).
        rows=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
            '-show_entries','packet=pts_time,duration_time','-of','csv=p=0',str(p)],timeout=180).decode()
        ends=[]
        for row in rows.splitlines():
            parts=row.split(',')
            try:ends.append(float(parts[0])+(float(parts[1]) if len(parts)>1 and parts[1]!='N/A' else 0))
            except ValueError:continue
        if not ends:raise MediaQualityError('Cannot verify video stream duration.')
        res = max(ends)
        _duration_cache[key] = res
        return res


def require_video_range(path, start, duration, *, probe=None):
    start, duration, available = float(start), float(duration), float((probe or media_duration)(Path(path)))
    if not all(math.isfinite(n) for n in (start, duration, available)) or start < 0 or duration <= 0:
        raise MediaQualityError('Invalid source start/duration; cannot manufacture missing footage.')
    if start + duration > available + 1/60:
        raise MediaQualityError(
            f'{Path(path).name}: need {duration:.3f}s from {start:.3f}s, '
            f'but source ends at {available:.3f}s. Add a distinct shot or shorten narration; no loop/freeze fallback.')
    return duration


def plan_shots(beat, duration, *, probe=None):
    duration = float(duration)
    if not math.isfinite(duration) or duration <= 0:
        raise MediaQualityError('Scene duration must be finite and positive.')
    planned = beat.get('shots')
    if planned is None:
        if not beat.get('local_media'):
            raise MediaQualityError('A scene needs licensed local footage or an explicit shot plan.')
        planned = [{'file':beat['local_media'], 'start':beat.get('source_start', 0), 'duration':duration}]
    if not isinstance(planned, list) or not planned:
        raise MediaQualityError('Shot plan is empty.')
    result = []; remaining = duration
    for item in planned:
        if remaining <= 1e-6:
            break
        p = Path(item.get('file') or item.get('src') or '')
        if not str(item.get('file') or item.get('src') or '').strip():
            raise MediaQualityError('Shot is missing its source file.')
        span = float(item.get('duration', remaining))
        start = float(item.get('start', 0))
        if not math.isfinite(span) or span <= 0 or not math.isfinite(start) or start < 0:
            raise MediaQualityError('Invalid shot interval.')
        span = min(span, remaining)
        image = p.suffix.lower() in IMAGE_EXTENSIONS
        purpose = str(item.get('visual_purpose') or beat.get('visual_purpose') or '').strip()
        if image:
            role = item.get('image_role') or beat.get('image_role')
            if role not in {'product_detail', 'archival_evidence', 'diagram_detail'} or len(purpose) < 12:
                raise MediaQualityError('Still images need an explicit evidence/detail role and a specific visual_purpose; no fallback slideshow.')
            if span > 6.0:
                raise MediaQualityError('A still detail may be shown for at most 6s; use a real demonstration or shorten this scene.')
        else:
            if p.suffix.lower() not in VIDEO_EXTENSIONS:
                raise MediaQualityError(f'Unsupported visual source: {p.name}')
            require_video_range(p, start, span, probe=probe)
        provenance={}
        sidecar=p.with_suffix('.source.json')
        if sidecar.exists():provenance=json.loads(sidecar.read_text(encoding='utf-8'))
        result.append({'file':str(p), 'start':start, 'duration':span,
                       'kind':'image' if image else 'video', 'visual_purpose':purpose,
                       'origin_id':provenance.get('origin_id'),
                       'origin_start':float(provenance.get('origin_start',0))+start})
        remaining -= span
    if remaining > 1/60:
        raise MediaQualityError(f'Shot plan is short by {remaining:.3f}s. Add relevant footage or shorten the scene; padding is disabled.')
    return result


def _identity(path):
    p = Path(path).resolve(); st = p.stat(); key = (str(p), st.st_size, st.st_mtime_ns)
    if key not in _hash_cache:
        h = hashlib.sha256()
        with p.open('rb') as f:
            for block in iter(lambda:f.read(4*1024*1024), b''):
                h.update(block)
        _hash_cache[key] = h.hexdigest()
    return _hash_cache[key]


LONG_PLAN_SECONDS = {'sinh-ton-24h':(900,1200),'giai-ma-xep-hang-60s':(600,900),'nhip-cong-nghe-60s':(480,720)}

def long_plan_block_reason(path):
    p=Path(path)
    contract=LONG_PLAN_SECONDS.get(p.parent.name)
    if not contract or not p.name.startswith('long-') or not p.exists():return None
    try:
        duration=media_duration(p)
        low,high=contract
        if not math.isfinite(duration) or not low<=duration<=high:
            return f'Editorial hold: long-form plan requires {low//60}-{high//60} minutes; actual video is {duration:.1f}s. Expand meaningful content; no padding.'
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        return 'Editorial hold: cannot verify planned long-form duration: '+str(exc)
    return None


def editorial_block_reason(path):
    """Honor an explicit file-bound editorial review; never certify an unseen file."""
    p=Path(path)
    if p.name.startswith('long-') and any(parent.name == 'lo-content-ai' for parent in p.parents):
        return 'Editorial hold: Lò Content is Shorts-only by owner instruction dated 2026-12-16; do not publish long videos.'
    try:
        from la_sport_highlight_policy import highlight_block_reason
    except ModuleNotFoundError:
        from tools.la_sport_highlight_policy import highlight_block_reason
    highlight_hold=highlight_block_reason(p)
    if highlight_hold:return highlight_hold
    duration_hold=long_plan_block_reason(p)
    if duration_hold:return duration_hold
    source_hold=foreign_adaptation_block_reason(p)
    if source_hold:return source_hold
    review=p.with_suffix('.quality-review.json')
    if not review.exists():
        motion=p.with_suffix('.motion.json')
        if motion.exists():
            try:
                receipt=json.loads(motion.read_text(encoding='utf-8'))
                if isinstance(receipt,dict) and receipt.get('quality_policy')=='review_required_v1':
                    return 'Editorial hold: new builder output has not received a file-bound content review.'
            except (OSError,ValueError,TypeError):
                return 'Editorial hold: invalid new output receipt.'
        return None  # Existing unrelated queues are unchanged.
    try:
        data=json.loads(review.read_text(encoding='utf-8'))
        if not isinstance(data,dict):return 'Editorial hold: invalid review structure.'
        if data.get('status')!='approved':
            return 'Editorial hold: '+str(data.get('reason') or 'video needs content correction/review')
        if data.get('sha256')!=_identity(p):
            return 'Editorial hold: video changed after its review; recheck the new file.'
    except (OSError,ValueError,TypeError):
        return 'Editorial hold: missing or invalid file-bound review.'
    return None


def foreign_adaptation_block_reason(path):
    """Owner's channel-specific source contract; does not change publishing schedules."""
    p=Path(path)
    policy=Path(__file__).resolve().parents[1]/'data/channel_content_policy.json'
    if not policy.exists():return None
    try:
        cfg=json.loads(policy.read_text(encoding='utf-8'))
        required=set(cfg.get('required_channels',[]))
        if not any(part.name in required for part in p.parents):return None
        record=p.with_suffix('.adaptation.json')
        if not record.exists():
            return 'Editorial hold: this channel requires foreign viral source footage, reviewed translation, subtitles and a custom thumbnail; original schematic replacements are not accepted.'
        data=json.loads(record.read_text(encoding='utf-8'))
        if data.get('sha256')!=_identity(p):return 'Editorial hold: adaptation evidence does not match this video.'
        sources=data.get('sources') or []
        if not sources or not all(isinstance(s,dict) and str(s.get('url','')).startswith('https://') and
                s.get('origin_language') and s.get('usage_permission') and s.get('viral_evidence') for s in sources):
            return 'Editorial hold: foreign source, permission or viral evidence is missing.'
        if data.get('source_footage_used') is not True:return 'Editorial hold: source footage must be used, not replaced with diagrams.'
        for field in ['translation','subtitles']:
            item=data.get(field) or {}
            file=Path(str(item.get('file') or ''))
            if not file.is_absolute():file=p.parent/file
            if item.get('reviewed') is not True or not file.is_file() or file.stat().st_size==0:
                return f'Editorial hold: {field} file and review are required.'
        thumb=Path(str(data.get('thumbnail') or ''))
        if not thumb.is_absolute():thumb=p.parent/thumb
        if not thumb.is_file() or thumb.stat().st_size==0:return 'Editorial hold: custom thumbnail is missing.'
    except (OSError,ValueError,TypeError,AttributeError):
        return 'Editorial hold: invalid adaptation evidence; verify before publishing.'
    return None


def reset_usage(work):
    with _lock:
        _usage[str(Path(work).resolve())] = []


def validate_visual_mix(work):
    with _lock:
        shots = _usage.get(str(Path(work).resolve()), [])
        total = sum(x['duration'] for x in shots)
        still = sum(x['duration'] for x in shots if x['kind'] == 'image')
        if total and still / total > .25:
            raise MediaQualityError('Evidence images exceed 25% of the film. Add meaningful footage or an authored demonstration; a slideshow is not a completed video.')


def reserve_shots(work, shots, scene):
    """Atomic across the existing parallel scene-render workers."""
    work = Path(work); key = str(work.resolve())
    with _lock:
        previous = _usage.setdefault(key, []); additions = []
        for shot in shots:
            current = dict(shot, scene=scene, source_sha256=_identity(shot['file']))
            for old in previous + additions:
                same_file=old['source_sha256']==current['source_sha256']
                same_origin=bool(current.get('origin_id') and old.get('origin_id')==current['origin_id'])
                if not same_file and not same_origin:continue
                a=old.get('origin_start',old['start']) if same_origin else old['start']
                b=current.get('origin_start',current['start']) if same_origin else current['start']
                overlap=min(a+old['duration'],b+current['duration'])-max(a,b)
                if current['kind'] == 'image' or overlap > 1/60:
                    raise MediaQualityError(f'Repeated visual source/span in scenes {old["scene"]} and {scene}: {Path(shot["file"]).name}. Use a distinct relevant shot.')
            additions.append(current)
        previous.extend(additions)
        work.mkdir(parents=True, exist_ok=True)
        target = work/'visual-plan.json'; temp = work/'visual-plan.json.tmp'
        temp.write_text(json.dumps({'no_visual_loop':True, 'shots':previous,
            'editorial_status':'requires content/source and visual review; not a fact-check certificate'},
            ensure_ascii=False, indent=2), encoding='utf-8')
        temp.replace(target)


def validate_story(spec):
    rows = spec.get('beats') or spec.get('scenes') or spec.get('chapters') or []
    texts = [str(r.get('text') or r.get('voice_text') or r.get('narration') or '') for r in rows]
    if spec.get('script'):
        texts.append(str(spec['script']))
    seen = {}
    for i, text in enumerate(texts):
        for sentence in re.split(r'[.!?。\n]+', text):
            normalized = ' '.join(re.findall(r'\w+', sentence.casefold()))
            if len(normalized.split()) < 12:
                continue
            if normalized in seen:
                raise MediaQualityError(f'Repeated narration sentence in sections {seen[normalized]} and {i}; do not repeat narration to reach a minimum runtime.')
            seen[normalized] = i


def validate_sales_timeline(timeline):
    seen = set(); total = 0.; still_seconds = 0.; video_spans=[]
    for item in timeline:
        scene = item['scene']; total += float(item['dur'])
        if scene.get('demo_type'):
            steps=scene.get('demo_steps') or []
            if scene['demo_type'] not in {'order_flow','size_check','print_proof'} or len(steps)!=3 or len(set(steps))!=3 or any(not isinstance(x,str) or not 4<=len(x)<=68 for x in steps):
                raise MediaQualityError('Authored demo needs a supported working model and three distinct content steps.')
            if float(item['dur'])>15:
                raise MediaQualityError('Split a long demonstration into specific operations instead of holding the same model.')
            continue
        if scene.get('video'):
            require_video_range(Path(scene['video']), scene.get('source_start',0), item['dur'])
            identity=_identity(scene['video']); start=float(scene.get('source_start',0)); end=start+item['dur']
            if any(h==identity and min(b,end)-max(a,start)>1/60 for h,a,b in video_spans):
                raise MediaQualityError('Product demonstration repeats an already used source interval.')
            video_spans.append((identity,start,end))
            continue
        p = Path(scene['photo']); still_seconds += float(item['dur'])
        if float(item['dur']) > 6:
            raise MediaQualityError('Product photo scene exceeds 6s. Shorten the line or supply a real product demonstration.')
        detail = str(scene.get('visual_purpose') or scene.get('caption') or scene.get('voice_text') or '').strip()
        if len(detail) < 12:
            raise MediaQualityError('Product photo needs a specific detail to explain, not a generic filler caption.')
        identity = _identity(p)
        if identity in seen:
            raise MediaQualityError('Product photo reused in one video. Select a distinct detail/source instead of another pan/zoom.')
        seen.add(identity)
    if total and still_seconds / total > .25:
        raise MediaQualityError('A product video must contain real demonstrations; still details may cover at most 25% of runtime. A photo album with pan/zoom is not a moving demonstration.')
