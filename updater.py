"""Opt-in public GitHub Release updater for the Windows one-file EXE.
The configured repository is the trust root. SHA256 is integrity, not signing.
No admin rights, tokens, shell commands, or source-tree replacement.
"""
import ctypes
from ctypes import wintypes
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener

import maintenance as maint
import update_health as health
import windows_integration as win

EXE = 'MiniMarket.exe'
SUM = 'SHA256SUMS.txt'
HELPER = 'MiniMarket-updater.exe'
PREFIX = '.minimarket-update-'
MAX_EXE = 250 * 1024 * 1024
MAX_SUM = 64 * 1024
HEX = re.compile(r'[0-9a-f]{64}')
HOSTS = {'github.com', 'release-assets.githubusercontent.com', 'objects.githubusercontent.com', 'github-releases.githubusercontent.com'}


def executable_supported():
    return sys.platform == 'win32' and getattr(sys, 'frozen', False) and Path(sys.executable).name.lower() == EXE.lower()


def release_info(repo, request):
    repo = maint.repo_name(repo)
    raw = request('https://api.github.com/repos/'+repo+'/releases/latest', {'Accept': 'application/vnd.github+json'})
    if not isinstance(raw, dict): raise ValueError('GitHub Release 回應格式錯誤')
    if raw.get('draft') or raw.get('prerelease'):
        raise ValueError('沒有正式 Release')
    tag = raw.get('tag_name')
    newer = maint.version_tuple(tag) > maint.version_tuple(maint.VERSION)
    base = 'https://github.com/'+repo+'/releases/download/'+tag+'/'
    result = dict(repo=repo, tag=tag, newer=newer, url='https://github.com/'+repo+'/releases/tag/'+tag, assets={})
    for name, limit in ((EXE, MAX_EXE), (SUM, MAX_SUM)):
        matches = [a for a in raw.get('assets', []) if isinstance(a, dict) and a.get('name') == name]
        if len(matches) != 1:
            continue
        a = matches[0]; size = a.get('size')
        if a.get('state') != 'uploaded' or type(size) is not int or not 0 < size <= limit or a.get('browser_download_url') != base+name:
            continue
        digest = a.get('digest')
        if digest is not None and (not isinstance(digest,str) or not re.fullmatch(r'sha256:[0-9a-fA-F]{64}',digest)):
            continue
        result['assets'][name] = dict(url=base+name,size=size,digest=digest.lower()[7:] if digest else None)
    return result


def allowed_url(url):
    u = urlsplit(url)
    if u.scheme != 'https' or u.hostname not in HOSTS or u.username is not None or u.password is not None or u.port not in (None,443):
        raise ValueError('更新下載網址不受信任')
    return url


class GithubRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        allowed_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def download(asset, path, limit, opener=None):
    opener = opener or build_opener(GithubRedirect())
    size = asset['size']; expected = asset.get('digest')
    if not 0 < size <= limit: raise ValueError('更新檔大小不合法')
    h = hashlib.sha256(); total = 0; deadline = time.monotonic()+600
    req = Request(allowed_url(asset['url']), headers={'User-Agent':'MiniMarket/'+maint.VERSION, 'Accept':'application/octet-stream'})
    with opener.open(req,timeout=20) as r, Path(path).open('xb') as f:
        allowed_url(r.geturl())
        while True:
            if time.monotonic() > deadline: raise TimeoutError('更新下載逾時')
            block = r.read(128*1024)
            if not block: break
            total += len(block)
            if total > size or total > limit: raise ValueError('更新檔超過宣告大小')
            h.update(block); f.write(block)
        f.flush(); os.fsync(f.fileno())
    if total != size or (expected and h.hexdigest() != expected): raise ValueError('更新檔大小或 GitHub digest 不符')
    return h.hexdigest()


def checksum(text):
    matches = []
    for line in text.splitlines():
        m = re.fullmatch(r'([0-9a-fA-F]{64})[ \t]+\*?MiniMarket\.exe', line.strip())
        if m: matches.append(m[1].lower())
    if len(matches)!=1: raise ValueError('SHA256SUMS.txt 缺少唯一的 MiniMarket.exe 校驗值')
    return matches[0]


def sha256(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(128*1024),b''): h.update(block)
    return h.hexdigest()


def is_pe(path):
    with Path(path).open('rb') as f:
        header=f.read(64)
        if len(header)!=64 or header[:2]!=b'MZ': return False
        offset=int.from_bytes(header[60:64],'little')
        if offset < 64 or offset > 1024*1024: return False
        f.seek(offset)
        # PE signature, AMD64 machine, and executable (not DLL).
        coff=f.read(24)
        return len(coff)==24 and coff[:6]==b'PE\0\0\x64\x86' and bool(int.from_bytes(coff[22:24],'little')&2) and not bool(int.from_bytes(coff[22:24],'little')&0x2000)


def prepare(info, target, fetch=download):
    target=Path(target).resolve()
    if target.name.lower()!=EXE.lower() or not target.is_file(): raise ValueError('更新僅支援原名 MiniMarket.exe')
    if not info['newer'] or set(info['assets'])!={EXE,SUM}: raise ValueError('正式 Release 缺少必要更新附件')
    stage=Path(tempfile.mkdtemp(prefix=PREFIX,dir=target.parent))
    try:
        fetch(info['assets'][SUM],stage/SUM,MAX_SUM)
        expected=checksum((stage/SUM).read_text(encoding='utf-8-sig'))
        actual=fetch(info['assets'][EXE],stage/EXE,MAX_EXE)
        if expected!=actual or sha256(stage/EXE)!=expected or not is_pe(stage/EXE): raise ValueError('EXE 校驗失敗或不是 Windows x64 執行檔')
        shutil.copyfile(target,stage/HELPER)
        health.make_manifest(stage,info['tag'],expected,info['repo'])
        return stage,expected
    except Exception:
        shutil.rmtree(stage,ignore_errors=True); raise


def spawn(args, cwd):
    return subprocess.Popen([str(a) for a in args], cwd=str(cwd), env={**os.environ,'PYINSTALLER_RESET_ENVIRONMENT':'1'}, close_fds=True)


def start_helper(stage,target,expected):
    return spawn([stage/HELPER,'--apply-update',str(target),str(os.getpid()),expected],target.parent)


def wait_for_exit(pid, timeout=120):
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]; k.OpenProcess.restype=wintypes.HANDLE
    k.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]; k.WaitForSingleObject.restype=wintypes.DWORD
    k.CloseHandle.argtypes=[wintypes.HANDLE]; k.CloseHandle.restype=wintypes.BOOL
    handle=k.OpenProcess(0x00100000,False,pid)  # SYNCHRONIZE
    if not handle:
        if ctypes.get_last_error()==87: return  # process already exited
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if k.WaitForSingleObject(handle,int(timeout*1000))!=0: raise TimeoutError('原程式未結束，取消更新')
    finally: k.CloseHandle(handle)


def replace_retry(source,target,seconds=30):
    deadline=time.monotonic()+seconds
    while True:
        try: os.replace(source,target); return
        except PermissionError:
            if time.monotonic()>=deadline: raise
            time.sleep(.5)


def install(stage,target,expected,launch=spawn,replace=replace_retry):
    stage=Path(stage); target=Path(target); new=stage/EXE
    if not HEX.fullmatch(expected) or sha256(new)!=expected or not is_pe(new): raise ValueError('安裝前再次校驗失敗')
    backup=target.with_name(target.name+'.bak'); tmp=stage/'previous.tmp'
    shutil.copyfile(target,tmp)
    replace(tmp,backup)  # old EXE remains in place until atomic replacement succeeds
    replace(new,target)
    try:
        launch([target],target.parent)
    except Exception as launch_error:
        try:
            shutil.copyfile(backup,tmp); replace(tmp,target)
        except Exception as rollback_error:
            raise RuntimeError('啟動失敗且自動復原失敗，請手動還原 '+str(backup)) from rollback_error
        try: launch([target],target.parent)
        except Exception: pass
        raise RuntimeError('新版無法啟動，已還原舊版') from launch_error
    return backup


class UpdateRolledBack(RuntimeError): pass
class UpdateUnchanged(RuntimeError): pass


def install_transaction(stage,target,expected,config,launch=health.WindowsJob,replace=replace_retry,wait=health.await_health):
    """Install only after verified backup; never report success before matching health receipt."""
    stage,target,config=Path(stage),Path(target),Path(config)
    try:
        d=health.manifest(stage); new=stage/EXE
        if d['previous']!=maint.VERSION or d['digest']!=expected or sha256(new)!=expected or not is_pe(new):
            raise ValueError('安裝前再次校驗失敗')
        state=health.snapshot(stage,config)
        backup=target.with_name(target.name+'.bak'); tmp=stage/'previous.tmp'
        shutil.copyfile(target,tmp); replace(tmp,backup)
        old_digest=sha256(backup)
        health.record(config,d,'prepared')
        replace(new,target)
    except Exception as exc:
        # No successful atomic replacement yet; original executable remains in place.
        try: health.record(config,d,'unchanged',type(exc).__name__)
        except (OSError,ValueError,UnboundLocalError): pass
        raise UpdateUnchanged('更新前置作業失敗，原程式未替換') from exc
    process=None
    try:
        health.record(config,d,'testing')
        process=launch([target,'--update-health',str(stage),d['token']],target.parent)
        wait(stage,d,process)
        if not health.matches(stage/health.HEALTH,d) or process.poll() is not None:
            raise RuntimeError('startup-unconfirmed')
        health.record(config,d,'healthy')
        maint.atomic_json(stage/health.COMMIT,health.receipt(d))
        return backup
    except Exception as exc:
        reason='startup-timeout' if isinstance(exc,TimeoutError) else 'startup-failed'
        try:
            if process is not None: process.stop()
            if sha256(backup)!=old_digest: raise ValueError('Backup changed')
            shutil.copyfile(backup,tmp); replace(tmp,target)
            health.restore(stage,config,state,replace)
            health.record(config,d,'rolled-back',reason)
        except Exception as rollback_error:
            try: health.record(config,d,'manual-recovery',type(rollback_error).__name__)
            except OSError: pass
            raise RuntimeError('自動復原未完成，請保留暫存及備份檔並手動復原') from rollback_error
        raise UpdateRolledBack('新版健康確認失敗，已還原舊版與設定') from exc
    finally:
        if process is not None: process.close()


def helper_main(args):
    if sys.platform!='win32' or not getattr(sys,'frozen',False): return 1
    try:
        if len(args)!=3: raise ValueError('更新參數不合法')
        target=Path(args[0]).resolve(); stage=Path(sys.executable).resolve().parent
        if (Path(sys.executable).name!=HELPER or target.name.lower()!=EXE.lower() or stage.parent!=target.parent or not stage.name.startswith(PREFIX) or not target.is_file()): raise ValueError('更新路徑不合法')
        pid=int(args[1]); expected=args[2]
        if pid<=0: raise ValueError('更新程序 ID 不合法')
        gate=win.SingleInstance(health.GATE)
        if not gate.primary:
            gate.close(); raise RuntimeError('另一個更新正在執行')
        config=Path(os.getenv('LOCALAPPDATA',str(Path.home())))/'MiniMarket'/'settings.json'
        try:
            wait_for_exit(pid)
            install_transaction(stage,target,expected,config)
        except (UpdateRolledBack,UpdateUnchanged):
            gate.close()
            try: spawn([target,'--rollback-restart'],target.parent)
            except OSError: pass
            raise
        finally: gate.close()
        return 0
    except Exception as e:
        ctypes.windll.user32.MessageBoxW(None,'更新未完成：'+str(e)+'\n請確認原程式或備份檔，必要時重新開啟 MiniMarket.exe。','Mini Market',0x10)
        return 1


def cleanup_stages(target, now=None):
    """Remove only our known staging files after 24 hours; never touch user files."""
    now=time.time() if now is None else now
    for stage in Path(target).parent.glob(PREFIX+'*'):
        try:
            if stage.is_symlink() or not stage.is_dir() or now-stage.stat().st_mtime<86400: continue
            # Never discard an uncommitted transaction/snapshot automatically.
            if (stage/'settings-snapshot.json').exists() and not (stage/health.COMMIT).exists(): continue
            entries=list(stage.iterdir())
            if any(p.is_symlink() or not p.is_file() or p.name not in {EXE,SUM,HELPER,'previous.tmp',health.MANIFEST,health.HEALTH,health.COMMIT,'settings-snapshot.json',*(n+'.before' for n in health.CONFIG_NAMES)} for p in entries): continue
            for p in entries: p.unlink()
            stage.rmdir()
        except OSError: pass
