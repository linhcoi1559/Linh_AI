"""Free local Vietnamese speech in an isolated E-drive runtime, no service/listener."""
from pathlib import Path
import json
import os
import subprocess
import tempfile
from publish_dedup_guard import acquire_pid_lock, release_pid_lock

HOME=Path('E:/NovaTools/tts')
PYTHON=HOME/'.venv/Scripts/python.exe'
WORKER=HOME/'worker.py'


def synthesize(text, output, *, voice='Hải Đăng', timeout=240):
    if not PYTHON.is_file() or not WORKER.is_file():return False
    output=Path(output).resolve();output.parent.mkdir(parents=True,exist_ok=True)
    lock=HOME/'worker.lock'
    if not acquire_pid_lock(lock,owner='free-offline-tts',wait_sec=120):
        raise RuntimeError('Local TTS is busy; no overlapping model processes started.')
    try:
        with tempfile.TemporaryDirectory(prefix='tts-',dir=HOME) as temp:
            temp=Path(temp);request=temp/'request.json';wav=temp/'speech.wav'
            request.write_text(json.dumps({'text':str(text),'voice':voice,'output':str(wav)},ensure_ascii=False),encoding='utf-8')
            env=dict(os.environ,HF_HOME='E:/NovaTools/cache/huggingface',HF_HUB_CACHE='E:/NovaTools/cache/huggingface/hub',XDG_CACHE_HOME='E:/NovaTools/cache',TEMP='E:/NovaTools/tmp',TMP='E:/NovaTools/tmp',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',HF_HUB_OFFLINE='1')
            proc=subprocess.run([str(PYTHON),'-X','utf8',str(WORKER),str(request)],env=env,cwd=HOME,capture_output=True,timeout=timeout)
            if proc.returncode or not wav.exists() or wav.stat().st_size<1000:
                raise RuntimeError('Local Vietnamese TTS did not produce complete audio; see isolated runtime.')
            staged=temp/('encoded'+output.suffix)
            subprocess.run(['ffmpeg','-y','-v','error','-i',str(wav),str(staged)],check=True,capture_output=True,timeout=45)
            # Never expose an empty or partially generated output to a builder.
            output.write_bytes(staged.read_bytes())
            return True
    finally:release_pid_lock(lock)
