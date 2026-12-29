"""19:55 deterministic publishing for the three longs not covered by dedicated jobs."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse
import datetime
import json
import subprocess
import sys
from publish_dedup_guard import acquire_pid_lock, release_pid_lock
from publisher_receipts import publisher_result, is_existing, receipt_time, is_processing_receipt

ROOT = Path(__file__).resolve().parent.parent
TARGETS = [
 ('main','la-sport','UCflwZeNJ0KO6Nb_ca-KBRVg'),
 ('loannguyenhn1559','frost-chronicles','UCoXQ2uxP_Ldk_0kGiDuieTw'),
]

def build_plan(root, day, issues=None):
    root=Path(root)
    if datetime.date.fromisoformat(day).isoformat()!=day: raise ValueError('Invalid date')
    accounts=json.loads((root/'data'/'youtube_pw_accounts.json').read_text(encoding='utf-8'))['accounts']
    result=[]
    for account,channel,cid in TARGETS:
        try:
            if accounts.get(account,{}).get('channel_id')!=cid: raise ValueError('Channel binding changed: '+account)
            video=root/'brains'/'Brain Default'/channel/f'long-{day}.mp4'
            if not video.is_file() or video.stat().st_size<500000: raise ValueError('Missing long video: '+channel)
            if channel=='la-sport':
                from la_sport_highlight_policy import highlight_block_reason
                reason=highlight_block_reason(video,root)
                if reason: raise ValueError(reason)
            meta=json.loads(video.with_suffix('.json').read_text(encoding='utf-8'))
            if not str(meta.get('title') or '').strip() or not str(meta.get('description') or '').strip(): raise ValueError('Empty metadata: '+channel)
            thumb=video.with_name(video.stem+'-thumb.jpg')
            if not thumb.exists():
                thumb=Path(meta.get('thumbnail') or '')
            if not thumb.is_file(): raise ValueError('Missing thumbnail: '+channel)
            result.append({'account':account,'channel':channel,'channel_id':cid,'video':str(video),'thumbnail':str(thumb),'title':meta['title'],'description':meta['description']})
        except (ValueError, OSError) as exc:
            if issues is None: raise
            issues.append({'account':account,'channel':channel,'error':str(exc)})
    return result

def commands(root,plan):
    root=Path(root); python=str(root/'.venv'/'Scripts'/'python.exe'); tools=root/'tools'
    groups={'la':[],'shared_frost_lo':[]}
    for entry in plan:
        account=entry['account']
        cmd=[python,'-X','utf8',str(tools/'youtube_publisher_pw.py'),'post','--account',account,'--video',entry['video'],'--title',entry['title'],'--description',entry['description'],'--thumbnail',entry['thumbnail'],'--privacy','PUBLIC','--headed']
        if account=='main':
            from la_sport_highlight_policy import highlights_only
            if highlights_only(root):
                groups['la']=[('la-youtube-long',cmd)]
                continue
            groups['la']=[('la-youtube-long',cmd),('la-facebook-long',[python,'-X','utf8',str(tools/'fb_personal_publisher.py'),'publish','--account','main','--page','100063454729141','--text',entry['title']+'\n\n'+entry['description'],'--media',entry['video'],'--ai-label'])]
        else:groups['shared_frost_lo'].append(('lo-long' if account=='locontentai' else 'frost-long',cmd))
    return groups


def save_youtube_receipt(cmd,receipt):
    account=cmd[cmd.index('--account')+1]
    state_name={'locontentai':'lo_content_ai_posted.json','loannguyenhn1559':'frost_chronicles_posted.json'}.get(account)
    if not state_name: return
    path=ROOT/'data'/state_name
    state=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'posted':{}}
    video=Path(cmd[cmd.index('--video')+1])
    at=receipt_time(receipt,datetime.datetime.now().isoformat(timespec='seconds'))
    entry={'kind':'long','posted_at':at,'existing_duplicate':is_existing(receipt)}
    if account=='locontentai': entry.update({'youtube_ok':True,'tiktok_ok':None,'youtube_url':receipt['video_url'],'youtube_posted_at':at})
    else: entry.update({'account':account,'video_url':receipt['video_url']})
    state.setdefault('posted',{})[video.name]=entry
    temp=path.with_suffix('.evening-tmp'); temp.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8'); temp.replace(path)

def execute_group(group,out):
    result=[]
    for name,cmd in group:
        started=datetime.datetime.now().isoformat()
        try:
            if name=='la-facebook-long':
                from la_sport_schedule_runner import ChromePauseGuard
                with ChromePauseGuard('main',wait_sec=20):
                    proc=subprocess.run(cmd,cwd=str(ROOT),capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=2700)
            else:
                proc=subprocess.run(cmd,cwd=str(ROOT),capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=2700)
            (out/(name+'.log')).write_text((proc.stdout or '')+'\n'+(proc.stderr or ''),encoding='utf-8')
            item={'name':name,'exit_code':proc.returncode,'started_at':started,'finished_at':datetime.datetime.now().isoformat()}
            if name!='la-facebook-long':
                receipt=publisher_result(proc, accept_processing=True)
                if is_processing_receipt(receipt):
                    item.update(exit_code=0,status='processing',video_url=receipt['video_url'])
                elif receipt.get('success') is True and receipt.get('video_url'):
                    save_youtube_receipt(cmd,receipt)
                    item['video_url']=receipt['video_url']
                else: item['exit_code']=1
        except subprocess.TimeoutExpired:
            item={'name':name,'exit_code':1,'error_type':'TimeoutExpired','started_at':started,'remaining_group_stopped':True}
            (out/(name+'-result.json')).write_text(json.dumps(item,indent=2),encoding='utf-8')
            result.append(item)
            # A child browser may still own the profile; never start the next upload after a timeout.
            break
        except Exception as e:
            item={'name':name,'exit_code':1,'error_type':type(e).__name__,'started_at':started,'finished_at':datetime.datetime.now().isoformat()}
        # A zero exit is a completed command, not independent proof of a public post.
        (out/(name+'-result.json')).write_text(json.dumps(item,indent=2),encoding='utf-8')
        result.append(item)
    return result

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--dry-run',action='store_true'); parser.add_argument('--date',default=datetime.date.today().isoformat()); args=parser.parse_args()
    issues=[]; plan=build_plan(ROOT,args.date,issues=issues); groups=commands(ROOT,plan)
    if args.dry_run:
        print(json.dumps({'preflight_issues':issues,'date':args.date,'targets':[{k:x[k] for k in ['account','channel','video','thumbnail']} for x in plan],'execution_groups':{k:[x[0] for x in v] for k,v in groups.items()},'scheduled_time':'19:55','publishing_started':False},ensure_ascii=False)); return 0
    lock=ROOT/'data'/'evening_long_dispatch.lock'
    if not acquire_pid_lock(lock,owner='prepared-long-1955'): print('Existing evening batch active; skipped.'); return 0
    try:
        out=ROOT/'data'/('evening-long-'+args.date); out.mkdir(exist_ok=True)
        (out/'preflight-issues.json').write_text(json.dumps(issues,ensure_ascii=False,indent=2),encoding='utf-8')
        if issues: print(json.dumps({'blocked_targets':issues},ensure_ascii=False))
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda group:execute_group(group,out),groups.values()))
        (out/'batch-result.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
        return 0 if not issues and all(x['exit_code']==0 for group in results for x in group) else 1
    finally: release_pid_lock(lock)
if __name__=='__main__': sys.exit(main())
