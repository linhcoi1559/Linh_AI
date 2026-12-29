"""Durable publish receipts and bounded editorial calls; no network on import."""
from __future__ import annotations
import asyncio
from contextvars import ContextVar
from contextlib import contextmanager
from datetime import datetime
from functools import wraps
import hashlib
import inspect
import json
import os
from pathlib import Path
import sqlite3
import time


class Ledger:
    def __init__(self, path):
        self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as c:
            c.executescript('''CREATE TABLE IF NOT EXISTS publish_jobs(key TEXT PRIMARY KEY,status TEXT,result TEXT);
            CREATE TABLE IF NOT EXISTS ai_daily(account TEXT,day TEXT,calls INTEGER,PRIMARY KEY(account,day));
            CREATE TABLE IF NOT EXISTS ai_cache(key TEXT PRIMARY KEY,answer TEXT,expires REAL);''')
            if 'last_checked' not in {r['name'] for r in c.execute('PRAGMA table_info(publish_jobs)')}:
                try:c.execute('ALTER TABLE publish_jobs ADD COLUMN last_checked REAL NOT NULL DEFAULT 0')
                except sqlite3.OperationalError:
                    if 'last_checked' not in {r['name'] for r in c.execute('PRAGMA table_info(publish_jobs)')}:raise

    @contextmanager
    def connect(self):
        c=sqlite3.connect(self.path,timeout=15); c.row_factory=sqlite3.Row
        try:
            with c:yield c
        finally:c.close()

    def claim(self,key):
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute("DELETE FROM publish_jobs WHERE key=? AND status='rejected'",(key,))
            return c.execute("INSERT OR IGNORE INTO publish_jobs(key,status,result) VALUES (?,'submitting','{}')",(key,)).rowcount==1

    def read(self,key):
        with self.connect() as c:
            r=c.execute('SELECT * FROM publish_jobs WHERE key=?',(key,)).fetchone()
        return dict(r) if r else None

    def finish(self,key,result):
        with self.connect() as c:
            c.execute("UPDATE publish_jobs SET status=?,result=?,last_checked=? WHERE key=? AND (status<>'published' OR ?='published')",
                      (result.get('status','uncertain'),json.dumps(result,ensure_ascii=False),time.time(),key,result.get('status')))

    def admit_ai(self,account,cap,day=None):
        day=day or datetime.now().astimezone().strftime('%Y-%m-%d')
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('INSERT OR IGNORE INTO ai_daily VALUES (?,?,0)',(account,day))
            return c.execute('UPDATE ai_daily SET calls=calls+1 WHERE account=? AND day=? AND calls<?',
                             (account,day,cap)).rowcount==1

    def cache_put(self,key,answer,ttl=3600,now=None):
        with self.connect() as c:
            c.execute('INSERT OR REPLACE INTO ai_cache VALUES (?,?,?)',(key,answer,(time.time() if now is None else now)+ttl))
            c.execute('DELETE FROM ai_cache WHERE expires<?',(time.time() if now is None else now,))

    def cache_get(self,key,now=None):
        with self.connect() as c:
            row=c.execute('SELECT answer FROM ai_cache WHERE key=? AND expires>?',(key,time.time() if now is None else now)).fetchone()
        return row['answer'] if row else None


def ledger():
    return Ledger(Path(os.environ.get('JAVIS_STATE_DIR',str(Path(__file__).parent)))/'publishing_safety.sqlite3')


def content_key(page,paths):
    h=hashlib.sha256(str(page).encode())
    if not paths: raise ValueError('No publishing media')
    for p in paths:
        p=Path(p)
        if not p.is_file(): raise ValueError('Publishing media is missing')
        filehash=hashlib.sha256()
        with p.open('rb') as f:
            for chunk in iter(lambda:f.read(1024*1024),b''):filehash.update(chunk)
        h.update(filehash.digest())
    return h.hexdigest()


def external_id(result):
    return str(result.get('api_id') or result.get('video_id') or '')


def existing_result(db,key):
    row=db.read(key); result=json.loads(row['result'])
    if row['status']=='published':return dict(result,already_published=True,api_id=external_id(result))
    if external_id(result):return result
    return {'ok':False,'status':'uncertain','retry_allowed':False,
            'error':'Submission may have reached Meta; reconcile manually before any repost.'}


def run_publish(db,key,upload,verify):
    if not db.claim(key):
        result=existing_result(db,key)
        if result.get('already_published') or not external_id(result):return result
    else:
        try: result=upload()
        except Exception:
            result={'ok':False,'status':'uncertain','error':'Upload raised an exception; do not repost automatically.'}
        # Persist the external ID before making another network request.
        result=dict(result,status='processing' if external_id(result) else ('rejected' if result.get('status')=='rejected' else 'uncertain'))
        db.finish(key,result)
    if external_id(result):
        try: result=verify(result)
        except Exception: result=dict(result,ok=False,status='processing',error='Awaiting Meta verification')
    if result.get('status')!='published': result=dict(result,ok=False)
    db.finish(key,result)
    saved=db.read(key)
    return json.loads(saved['result']) if saved['status']=='published' else result


async def run_publish_async(db,key,upload,verify):
    if not db.claim(key):
        result=existing_result(db,key)
        if result.get('already_published') or not external_id(result):return result
    else:
        try: result=await upload()
        except Exception:
            result={'ok':False,'status':'uncertain','error':'Upload raised an exception; do not repost automatically.'}
        result=dict(result,status='processing' if external_id(result) else ('rejected' if result.get('status')=='rejected' else 'uncertain')); db.finish(key,result)
    if external_id(result):
        try: result=await verify(result)
        except Exception: result=dict(result,ok=False,status='processing',error='Awaiting Meta verification')
    if result.get('status')!='published':result=dict(result,ok=False)
    db.finish(key,result)
    saved=db.read(key)
    return json.loads(saved['result']) if saved['status']=='published' else result


def meta_result(result,body,is_video):
    if body.get('error') or str(body.get('id') or '')!=external_id(result):
        return dict(result,ok=False,status='processing',error='Meta has not confirmed this object')
    if is_video and (body.get('status') or {}).get('video_status')!='ready':
        if (body.get('status') or {}).get('video_status') in ('error','failed'):
            return dict(result,ok=False,status='failed',error='Meta video processing failed; manual review required')
        return dict(result,ok=False,status='processing',error='Meta video processing is not ready')
    url=body.get('permalink_url') or result.get('post_url') or result.get('url')
    checked=dict(result,ok=True,status='published',verified=True,url=url,post_url=url,api_id=external_id(result))
    checked.pop('error',None)
    return checked


def verify_meta(result,token,is_video):
    import httpx
    with httpx.Client(timeout=25,trust_env=False) as c:
        r=c.get('https://graph.facebook.com/v21.0/'+external_id(result),
                params={'access_token':token,'fields':'id,status' if is_video else 'id,permalink_url'})
    return meta_result(result,r.json(),is_video)


async def verify_meta_async(result,token,is_video=True):
    import httpx
    async with httpx.AsyncClient(timeout=25,trust_env=False) as c:
        r=await c.get('https://graph.facebook.com/v21.0/'+external_id(result),
                    params={'access_token':token,'fields':'id,status' if is_video else 'id,permalink_url'})
    return meta_result(result,r.json(),is_video)


def curator_result(result):
    published=result.get('published')
    if isinstance(published,dict):
        status=published.get('status') or ('published' if published.get('ok') else 'failed')
        return dict(result,ok=bool(published.get('ok')),status=status,error=published.get('error',''))
    return dict(result,status='draft' if result.get('ok') else 'failed')


def truthful_curator(fn):
    @wraps(fn)
    def wrapped(*a,**kw):return curator_result(fn(*a,**kw))
    return wrapped


def followup_once(db,key,callback):
    # A crashed side effect is left uncertain, never blindly repeated.
    if not db.claim('followup:'+key):return
    try:
        callback()
        db.finish('followup:'+key,{'status':'published','ok':True})
    except Exception:
        db.finish('followup:'+key,{'status':'uncertain','ok':False})
        raise


def finalize_receipt(result):
    """Finalize local history and optional post hooks for first-run and recovery alike."""
    if result.get('page_key') is not None:
        import fb_group_curator as curator
        actual,token,name,_=curator.get_target_page_token(result['page_key'])
        if str(actual)!=str(result['page_id']):raise ValueError('Page identity changed')
        return curator.finalize_published_receipt(result,token,name)
    import fb_video_publisher as publisher
    actual,token,_=publisher.get_page_credentials(str(result['page_id']))
    if str(actual)!=str(result['page_id']):raise ValueError('Page identity changed')
    return publisher.finalize_published_receipt(result,token)


_job=ContextVar('editorial_job',default=None)


def editorial_scope(fn):
    """Share a request-attempt budget over the whole article, including nested calls."""
    @wraps(fn)
    def wrapped(*args,**kwargs):
        reset=_job.set({'attempts':0,'limit':int(os.environ.get('NOVA_EDITORIAL_ARTICLE_CALLS','12')),'cache':{}}) if _job.get() is None else None
        try:return fn(*args,**kwargs)
        finally:
            if reset is not None:_job.reset(reset)
    @wraps(fn)
    async def async_wrapped(*args,**kwargs):
        reset=_job.set({'attempts':0,'limit':int(os.environ.get('NOVA_EDITORIAL_ARTICLE_CALLS','12')),'cache':{}}) if _job.get() is None else None
        try:return await fn(*args,**kwargs)
        finally:
            if reset is not None:_job.reset(reset)
    return async_wrapped if inspect.iscoroutinefunction(fn) else wrapped


def editorial_job(fn):
    """Reuse exact successful text requests; cap actual outbound attempts per job."""
    @wraps(fn)
    def wrapped(*args,**kwargs):
        # Images/live search are time-sensitive; never cache those outputs.
        bound=inspect.signature(fn).bind(*args,**kwargs); bound.apply_defaults()
        cacheable=not bound.arguments.get('image_urls')
        namespace=os.environ.get('NOVA_EDITORIAL_CACHE_NAMESPACE','')
        key=hashlib.sha256(json.dumps([namespace,fn.__name__,bound.arguments],sort_keys=True,default=str,ensure_ascii=False).encode()).hexdigest()
        db=ledger()
        if cacheable and namespace:
            cached=db.cache_get(key)
            if cached is not None:return cached
        outer=_job.get() is None; reset=None
        if outer: reset=_job.set({'attempts':0,'limit':int(os.environ.get('NOVA_EDITORIAL_JOB_CALLS','4')),'cache':{}})
        try:
            if cacheable and key in _job.get()['cache']:return _job.get()['cache'][key]
            result=fn(*args,**kwargs)
            if cacheable and result:
                _job.get()['cache'][key]=result
                if namespace:db.cache_put(key,result)
            return result
        finally:
            if outer:_job.reset(reset)
    return wrapped


def admit_editorial(provider,account):
    job=_job.get()
    if job is None:job={'attempts':0}
    if job['attempts']>=job.get('limit',int(os.environ.get('NOVA_EDITORIAL_JOB_CALLS','4'))):return False
    # Hashed credential/account identifier only; never persist a token.
    identity=hashlib.sha256((provider+':'+str(account)).encode()).hexdigest()
    if not ledger().admit_ai(identity,int(os.environ.get('NOVA_EDITORIAL_DAILY_CALLS','200'))):return False
    job['attempts']+=1
    return True


def editorial_post(client,provider,account,url,**kwargs):
    if not admit_editorial(provider,account):
        import httpx
        return httpx.Response(429,headers={'X-Nova-Local-Budget':'exhausted'},json={'error':{'message':'Local editorial budget exhausted'}})
    return client.post(url,**kwargs)


def reconcile_pending(limit=5):
    """Verify accepted IDs without reuploading; finalize confirmed posts and guarded hooks."""
    db=ledger()
    with db.connect() as c:
        rows=c.execute("SELECT key,result FROM publish_jobs WHERE status='processing' ORDER BY last_checked,rowid LIMIT ?",(limit,)).fetchall()
    verified=0
    for row in rows:
        with db.connect() as c:
            c.execute('UPDATE publish_jobs SET last_checked=? WHERE key=?',(time.time(),row['key']))
        result=json.loads(row['result']); page_id=str(result.get('page_id') or '')
        if not external_id(result) or not page_id:continue
        try:
            if result.get('page_key') is not None:
                import fb_group_curator as curator
                actual,token,_,_=curator.get_target_page_token(result['page_key'])
            else:
                import fb_video_publisher as publisher
                actual,token,_=publisher.get_page_credentials(page_id)
            if str(actual)!=page_id or not token:continue
            checked=verify_meta(result,token,result.get('media_type','video')=='video')
            if checked.get('ok'):
                checked=finalize_receipt(dict(checked,recovered=True))
                verified+=1
            db.finish(row['key'],checked)
        except Exception:
            db.finish(row['key'],dict(result,ok=False,status='processing'))
    return verified


def install_recovery(app):
    """Run receipt recovery in the standalone server without enabling company curators."""
    @app.on_event('startup')
    async def start_recovery():
        async def recover():
            while True:
                try:
                    state=Path(os.environ.get('JAVIS_STATE_DIR',str(Path(__file__).parent)))
                    if (state/'publishing_safety.sqlite3').is_file():
                        await asyncio.to_thread(reconcile_pending)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    print('[publishing_safety] recovery deferred: '+type(exc).__name__,flush=True)
                await asyncio.sleep(120)
        app.state.publishing_safety_recovery=asyncio.create_task(recover())
        print('[publishing_safety] standalone receipt recovery started',flush=True)

    @app.on_event('shutdown')
    async def stop_recovery():
        task=getattr(app.state,'publishing_safety_recovery',None)
        if task is not None:
            task.cancel()
            try:await task
            except asyncio.CancelledError:pass
