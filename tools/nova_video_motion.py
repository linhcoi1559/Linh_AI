"""Shared motion, bounded captions and output receipts for Nova's five builders."""
from __future__ import annotations
import contextvars
from contextlib import contextmanager
import copy
from functools import wraps
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
from nova_media_quality import validate_story

ROOT=Path(__file__).resolve().parent.parent
_depth=contextvars.ContextVar('nova_builder_depth',default=0)
_tts=contextvars.ContextVar('nova_tts_provider',default=None)

@contextmanager
def tts_provider(provider):
    token=_tts.set(provider)
    try:yield
    finally:_tts.reset(token)

def current_tts_provider():
    return _tts.get()

def shot_plan(duration,interval=3.5):
    duration=float(duration);interval=float(interval)
    if not math.isfinite(duration) or duration<=0 or not math.isfinite(interval) or interval<=0:
        raise ValueError('Duration and shot interval must be finite and positive')
    return [{'start':i*interval,'end':min(duration,(i+1)*interval)} for i in range(math.ceil(duration/interval))]

def subtitle_cues(text,start,end,max_words=7,max_chars=56):
    if end<=start:return []
    # ASS instructions are never accepted from narration text.
    words=re.sub(r'\\[A-Za-z]+(?:\([^)]*\))?','',str(text)).replace('{','').replace('}','').split()
    chunks=[];chunk=[]
    for word in words:
        if chunk and (len(chunk)>=max_words or len(' '.join(chunk+[word]))>max_chars):
            chunks.append(' '.join(chunk));chunk=[]
        chunk.append(word)
    if chunk:chunks.append(' '.join(chunk))
    weight=sum(len(c) for c in chunks) or 1;cursor=float(start);out=[]
    for i,c in enumerate(chunks):
        stop=float(end) if i==len(chunks)-1 else cursor+(end-start)*len(c)/weight
        out.append((cursor,stop,c));cursor=stop
    return out

def karaoke_phrase(events,start,end,tempo=1.0,max_chars=42):
    """Karaoke only from real TTS boundary events, not invented word timestamps."""
    if tempo<=0:raise ValueError('Tempo must be positive')
    parts=[];line=''
    for i,event in enumerate(events):
        text=str(event['text']).replace('{','').replace('}','').replace('\\','').strip()
        if not text:continue
        if line and len(line)+1+len(text)>max_chars:parts.append(r'\N');line=''
        elif line:parts.append(' ')
        current=max(start,float(event['offset_s'])/tempo+.12)
        stop=(float(events[i+1]['offset_s'])/tempo+.12 if i+1<len(events) else end)
        ticks=max(1,round(max(0,min(end,stop)-current)*100))
        parts.append(r'{\kf'+str(ticks)+'}'+text);line=(line+' '+text).strip()
    return ''.join(parts)

def reframe_filter(width,height,duration,interval=3.5):
    shot_plan(duration,interval)
    # A bounded 2.5% reframe; never alter the narration speed or timeline.
    return (f"crop=trunc(iw/1.025/2)*2:trunc(ih/1.025/2)*2:"
            f"x='(iw-ow)*(0.5+0.45*sin(t*0.55+floor(t/{interval:.3f})*1.7))':"
            "y='(ih-oh)*(0.5+0.35*cos(t*0.4))',"
            f"scale={int(width)}:{int(height)}")

def validate_scene(scene):
    if not isinstance(scene,dict) or not str(scene.get('title','')).strip():raise ValueError('Stageshow scene needs a title')
    duration=float(scene.get('duration',4))
    if not math.isfinite(duration) or not 0.5<=duration<=60:raise ValueError('Stageshow duration must be 0.5..60 seconds')
    if len(str(scene['title']))>180:raise ValueError('Stageshow title is too long')
    steps=scene.get('steps',[])
    if not isinstance(steps,list) or len(steps)>4 or any(not isinstance(x,str) or len(x)>100 for x in steps):raise ValueError('Use at most four short Stageshow steps')
    return dict(scene,duration=duration,steps=steps)

def probe_video(path):
    raw=subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)],timeout=45)
    info=json.loads(raw);video=next((s for s in info['streams'] if s['codec_type']=='video'),None)
    if not video:raise ValueError('Output has no video stream')
    duration=float(info['format']['duration']);shot_plan(duration)
    return {'duration':duration,'width':int(video['width']),'height':int(video['height']),
            'fps':video.get('avg_frame_rate') or video.get('r_frame_rate'),
            'has_audio':any(s['codec_type']=='audio' for s in info['streams'])}

def render_stageshow_scene(scene,out,width=1920,height=1080,fps=30):
    scene=validate_scene(scene)
    out=Path(out).resolve();out.parent.mkdir(parents=True,exist_ok=True)
    if width<16 or height<16 or width>3840 or height>3840 or width%2 or height%2:raise ValueError('Invalid render dimensions')
    if fps not in (24,25,30,50,60):raise ValueError('Unsupported frame rate')
    kit=ROOT/'.claude/skills/stageshow/kit/index.ts'
    if not kit.is_file():raise RuntimeError('Stageshow is not installed in Nova')
    with tempfile.TemporaryDirectory(prefix='stageshow-',dir=out.parent) as work:
        work=Path(work);config=work/'scene.json';config.write_text(json.dumps(dict(scene,width=width,height=height,fps=fps),ensure_ascii=False),encoding='utf-8')
        temp=work/'render.mp4'
        subprocess.run(['node',str(ROOT/'tools/stageshow_scene/render.mjs'),str(config),str(temp)],check=True,timeout=max(180,scene['duration']*45),cwd=ROOT/'tools/stageshow_scene')
        actual=probe_video(temp)
        if abs(actual['duration']-scene['duration'])>0.12:raise ValueError('Stageshow render duration mismatch')
        os.replace(temp,out)
    return out

def finish_video(path,spec,*,profile):
    path=Path(path).resolve();before=probe_video(path)
    if spec.get('require_audio',True) and not before['has_audio']:raise ValueError('Finished builder video is missing narration/audio')
    options=spec.get('motion') or {};scene=options.get('stageshow')
    if scene:
        scene=validate_scene(scene)
        requested_start=scene.get('start',0)
        start=before['duration']*.45 if requested_start=='midpoint' else float(requested_start)
        if not math.isfinite(start) or start<0 or start+scene['duration']>before['duration']+0.01:raise ValueError('Stageshow scene exceeds the video timeline')
        with tempfile.TemporaryDirectory(prefix='nova-motion-',dir=path.parent) as work:
            work=Path(work);clip=render_stageshow_scene(scene,work/'scene.mp4',before['width'],before['height'],30)
            temp=work/'final.mp4';end=start+scene['duration']
            graph=f"[1:v]setpts=PTS-STARTPTS+{start:.6f}/TB[scene];[0:v][scene]overlay=eof_action=pass:enable='gte(t,{start:.6f})*lt(t,{end:.6f})':format=auto[v]"
            subprocess.run(['ffmpeg','-y','-v','error','-i',str(path),'-i',str(clip),'-filter_complex',graph,
                            '-map','[v]','-map','0:a?','-c:v','libx264','-preset','veryfast','-crf','19',
                            '-r',before['fps'],'-c:a','copy','-t',str(before['duration']),'-movflags','+faststart',str(temp)],check=True,timeout=max(180,before['duration']*15))
            after=probe_video(temp)
            if abs(after['duration']-before['duration'])>0.12 or after['has_audio']!=before['has_audio']:raise ValueError('Motion integration changed duration or lost audio')
            os.replace(temp,path)
    actual=probe_video(path)
    receipt=dict(actual,quality_policy="review_required_v1",profile=profile,verified=True,technical_verified=True,editorial_verified=False,
                 editorial_status="requires scene/content/source review; technical checks do not certify facts",stageshow=bool(scene),
                 shot_interval_s=float(options.get('shot_interval',3.5 if actual['height']>actual['width'] else 6)),
                 subtitle_timing='word boundaries where available; otherwise estimated phrase timing',
                 size_bytes=path.stat().st_size)
    dest=path.with_suffix('.motion.json');tmp=dest.with_suffix('.json.tmp');tmp.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(tmp,dest)
    return receipt

def motion_builder(profile):
    def decorate(fn):
        @wraps(fn)
        def wrapped(spec,*args,**kwargs):
            if _depth.get():return fn(spec,*args,**kwargs)
            token=_depth.set(1)
            try:
                local=copy.deepcopy(spec)
                validate_story(local)
                if 'slug' in local and not re.fullmatch(r'[\w.-]+',str(local['slug'])):
                    raise ValueError('slug must be a local filename, not a path')
                scene=(local.get('motion') or {}).get('stageshow')
                if scene:validate_scene(scene)
                result=fn(local,*args,**kwargs)
                path=result.get('output') if isinstance(result,dict) else result
                if not path:raise ValueError('Builder did not return an output path')
                receipt=finish_video(path,local,profile=profile)
                if isinstance(result,dict):result.update(motion=receipt,size_bytes=Path(path).stat().st_size)
                return result
            finally:_depth.reset(token)
        return wrapped
    return decorate

def main():
    import argparse
    parser=argparse.ArgumentParser(description='Nova Stageshow bridge and video verification')
    sub=parser.add_subparsers(dest='command',required=True)
    scene=sub.add_parser('scene');scene.add_argument('--spec',required=True);scene.add_argument('--out',required=True)
    scene.add_argument('--width',type=int,default=1920);scene.add_argument('--height',type=int,default=1080);scene.add_argument('--fps',type=int,default=30)
    qa=sub.add_parser('verify');qa.add_argument('--video',required=True);qa.add_argument('--allow-silent',action='store_true')
    args=parser.parse_args()
    if args.command=='scene':
        output=render_stageshow_scene(json.loads(Path(args.spec).read_text(encoding='utf-8-sig')),Path(args.out),args.width,args.height,args.fps)
        print(json.dumps({'output':str(output),'scene_only':True,**probe_video(output)},ensure_ascii=False))
    else:
        info=probe_video(Path(args.video))
        if not args.allow_silent and not info['has_audio']:raise ValueError('Finished video is missing audio; use --allow-silent only for an intentionally silent scene')
        print(json.dumps(info,ensure_ascii=False))

if __name__=='__main__':main()
