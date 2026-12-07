"""Versioned, local startup handshake. No market API or credentials in journal."""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import time
import maintenance as maint

GATE = r'Local\MiniMarket.Update.63E83799'
MANIFEST = 'transaction.json'
HEALTH = 'healthy.json'
COMMIT = 'committed.json'
HISTORY = 'update-result.json'
CONFIG_NAMES = ('settings.json', 'settings.json.bak')
TIMEOUT = 90


def make_manifest(stage, tag, digest, repo=""):
    data = dict(protocol=1, token=secrets.token_hex(32), previous=maint.VERSION,
                version='.'.join(map(str, maint.version_tuple(tag))), digest=digest, repo=maint.repo_name(repo) if repo else '')
    maint.atomic_json(Path(stage)/MANIFEST, data)
    return data


def manifest(stage):
    d = maint.read_json(Path(stage)/MANIFEST)
    if (d.get('protocol') != 1 or not isinstance(d.get('token'), str) or
            not re.fullmatch('[0-9a-f]{64}', d['token']) or
            not isinstance(d.get('digest'), str) or not re.fullmatch('[0-9a-f]{64}', d['digest']) or
            maint.version_tuple(d.get('version')) <= maint.version_tuple(d.get('previous'))):
        raise ValueError('Invalid update transaction')
    return d


def receipt(data):
    return {'token': data['token'], 'version': data['version']}


def matches(path, data):
    try:
        return maint.read_json(path) == receipt(data)
    except (OSError, ValueError):
        return False


def startup_transaction(args, executable):
    """Only a direct sibling staging folder and exact expected version are accepted."""
    if len(args) != 3 or args[0] != '--update-health':
        raise ValueError('Invalid health arguments')
    target = Path(executable).resolve(); stage = Path(args[1]).resolve()
    if (target.name.lower() != 'minimarket.exe' or stage.parent != target.parent or
            not stage.name.startswith('.minimarket-update-') or not stage.is_dir()):
        raise ValueError('Invalid health path')
    d = manifest(stage)
    if args[2] != d['token'] or maint.version_tuple(d['version']) != maint.version_tuple(maint.VERSION):
        raise ValueError('Unexpected version or transaction token')
    return stage, d


def snapshot(stage, config):
    stage, config = Path(stage), Path(config)
    result = {}
    for name in CONFIG_NAMES:
        source = config.parent/name
        dest = stage/(name+'.before')
        if source.exists():
            if not source.is_file() or source.stat().st_size > maint.MAX_CONFIG:
                raise ValueError('Invalid settings backup')
            with source.open('rb') as src, dest.open('xb') as dst:
                shutil.copyfileobj(src, dst); dst.flush(); os.fsync(dst.fileno())
            result[name] = True
        else:
            result[name] = False
    maint.atomic_json(stage/'settings-snapshot.json', result)
    return result


def restore(stage, config, state, replace=os.replace):
    stage, config = Path(stage), Path(config)
    for name in CONFIG_NAMES:
        target = config.parent/name
        if state[name]:
            temp = config.parent/(name+'.update-restore.tmp')
            shutil.copyfile(stage/(name+'.before'), temp)
            replace(temp, target)
        else:
            target.unlink(missing_ok=True)


def record(config, data, status, reason=''):
    # Keep a small, local last-result file, no paths, keys or remote body.
    maint.atomic_json(Path(config).parent/HISTORY, dict(previous=data['previous'],
        version=data['version'], repo=data.get('repo',''), status=status, reason=reason, time=int(time.time())))


def failed_release(config, repo, tag):
    try:
        data=maint.read_json(Path(config).parent/HISTORY)
        return (data.get('repo','').casefold()==repo.casefold() and
                data.get('status') in {'rolled-back','unchanged','manual-recovery','prepared','testing'} and
                maint.version_tuple(data.get('version'))==maint.version_tuple(tag))
    except (OSError,ValueError,AttributeError): return False


def incomplete_update(config):
    try: return maint.read_json(Path(config).parent/HISTORY).get('status') in {'prepared','testing','manual-recovery'}
    except (OSError,ValueError): return False


def await_health(stage, data, process, timeout=TIMEOUT, clock=time.monotonic, sleep=time.sleep):
    deadline = clock()+timeout
    while clock() < deadline:
        if process.poll() is not None:
            raise RuntimeError('startup-exit')
        if matches(Path(stage)/HEALTH, data):
            return
        sleep(.2)
    raise TimeoutError('startup-timeout')


class WindowsJob:
    """Launch suspended, assign to a Windows Job before resuming (including onefile children).
    On failure terminate only this job, never a name-based taskkill or unrelated PID.
    No KILL_ON_JOB_CLOSE: releasing a successfully launched app leaves it running.
    """
    def __init__(self, args, cwd):
        import _winapi
        self.api = _winapi
        self.k = k = ctypes.WinDLL('kernel32', use_last_error=True)
        for name, types, restype in (
            ('CreateJobObjectW', [ctypes.c_void_p, wintypes.LPCWSTR], wintypes.HANDLE),
            ('AssignProcessToJobObject', [wintypes.HANDLE, wintypes.HANDLE], wintypes.BOOL),
            ('TerminateJobObject', [wintypes.HANDLE, wintypes.UINT], wintypes.BOOL),
            ('ResumeThread', [wintypes.HANDLE], wintypes.DWORD),
        ):
            fn = getattr(k, name); fn.argtypes = types; fn.restype = restype
        self.job = k.CreateJobObjectW(None, None)
        self.process = None
        if not self.job: raise ctypes.WinError(ctypes.get_last_error())
        thread = None
        try:
            self.process, thread, _, _ = _winapi.CreateProcess(str(args[0]),
                subprocess.list2cmdline([str(a) for a in args]), None, None, False,
                0x00000004 | 0x08000000, {**os.environ, 'PYINSTALLER_RESET_ENVIRONMENT':'1'},
                str(cwd), subprocess.STARTUPINFO())
            if not k.AssignProcessToJobObject(self.job, self.process):
                raise ctypes.WinError(ctypes.get_last_error())
            if k.ResumeThread(thread) == 0xFFFFFFFF:
                raise ctypes.WinError(ctypes.get_last_error())
        except Exception:
            if self.process is not None:
                try: _winapi.TerminateProcess(self.process, 1)
                except OSError: pass
            self.close(); raise
        finally:
            if thread is not None: _winapi.CloseHandle(thread)

    def poll(self):
        if self.api.WaitForSingleObject(self.process, 0) == 258: return None
        return self.api.GetExitCodeProcess(self.process)

    def stop(self):
        if not self.k.TerminateJobObject(self.job, 1):
            raise ctypes.WinError(ctypes.get_last_error())
        if self.api.WaitForSingleObject(self.process, 15000) != 0:
            raise TimeoutError('Updated process did not exit')

    def close(self):
        for name in ('process','job'):
            handle = getattr(self, name, None)
            if handle:
                self.api.CloseHandle(handle); setattr(self, name, None)
