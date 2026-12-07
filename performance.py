"""V2.5 bounded process-local metrics and in-flight request sharing.
No watchlist, URL, credential, raw exception, or response is exported.
"""
from collections import deque
from concurrent.futures import Future
from copy import deepcopy
import ctypes
import hashlib
import json
import os
import sys
import threading
import time


class Metrics:
    def __init__(self):
        self.lock = threading.Lock()
        self.counts = {k: 0 for k in ('rest_attempts','rest_success','rest_failure','rest_shared','rest_blocked','ws_connections','ws_reconnects','ws_quotes','ws_failures','draw_rebuilds','draw_updates','draw_skipped','cell_updates','spark_paints','ticker_rebuilds','pump_calls','pump_events')}
        self.latency = {p: deque(maxlen=256) for p in ('Fugle','Yahoo')}
        self.started = time.monotonic()

    def add(self, key, n=1):
        with self.lock:
            self.counts[key] += n

    def request(self, provider, seconds, ok):
        with self.lock:
            self.counts['rest_attempts'] += 1
            self.counts['rest_success' if ok else 'rest_failure'] += 1
            if provider in self.latency:
                self.latency[provider].append(max(0, seconds)*1000)

    def snapshot(self):
        with self.lock:
            latency = {}
            for p, samples in self.latency.items():
                a = sorted(samples)
                latency[p] = dict(samples=len(a), mean_ms=round(sum(a)/len(a),1) if a else None,
                                  p95_ms=round(a[(95*len(a)+99)//100-1],1) if a else None)
            return dict(counts=dict(self.counts), latency=latency, uptime_s=int(time.monotonic()-self.started))


METRICS = Metrics()


class Inflight:
    """Only concurrent identical requests share a result, never a stale TTL cache.
    Keys are digests of the URL + exact headers. Each waiter gets its own copy.
    """
    def __init__(self, metrics=METRICS):
        self.lock = threading.Lock()
        self.pending = {}
        self.metrics = metrics

    def run(self, url, headers, action):
        ident = hashlib.sha256(json.dumps([url,sorted((k.lower(),v) for k,v in (headers or {}).items())],ensure_ascii=False).encode()).digest()
        with self.lock:
            future = self.pending.get(ident)
            leader = future is None
            if leader:
                future = self.pending[ident] = Future()
        if not leader:
            self.metrics.add('rest_shared')
            return deepcopy(future.result(timeout=35))
        try:
            result = action()
            future.set_result(result)
            return deepcopy(result)
        except BaseException as e:
            future.set_exception(e)
            raise
        finally:
            with self.lock:
                self.pending.pop(ident,None)


INFLIGHT = Inflight()


def working_set():
    """Resident bytes of this Python/GUI process, not PyInstaller parent/system."""
    try:
        if os.name == 'nt':
            from ctypes import wintypes
            class Counters(ctypes.Structure):
                _fields_ = [('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)] + [(k,ctypes.c_size_t) for k in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
            kernel=ctypes.WinDLL('kernel32',use_last_error=True)
            current=kernel.GetCurrentProcess; current.argtypes=[]; current.restype=wintypes.HANDLE
            get=kernel.K32GetProcessMemoryInfo; get.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]; get.restype=wintypes.BOOL
            counters=Counters(); counters.cb=ctypes.sizeof(counters)
            return int(counters.WorkingSetSize) if get(current(),ctypes.byref(counters),counters.cb) else None
        if sys.platform.startswith('linux'):
            with open('/proc/self/statm',encoding='ascii') as f:
                return int(f.read().split()[1])*os.sysconf('SC_PAGE_SIZE')
    except (OSError,ValueError,IndexError,AttributeError):
        pass
    return None


class ProcessSampler:
    def __init__(self, wall=time.monotonic, cpu=time.process_time, memory=working_set):
        self.wall,self.cpu,self.memory=wall,cpu,memory
        self.last=(wall(),cpu())
        self.history=deque(maxlen=120)
        self.peak_cpu=None; self.peak_rss=None; self.point={}

    def sample(self):
        now,cpu=self.wall(),self.cpu(); dt=now-self.last[0]
        pct=max(0,(cpu-self.last[1])/dt*100) if dt>=0.1 else None
        if dt>=0.1: self.last=(now,cpu)
        mem=self.memory()
        point=dict(cpu_pct=round(pct,2) if pct is not None else None,rss_mib=round(mem/1048576,2) if mem is not None else None)
        self.history.append(point)
        if point['cpu_pct'] is not None: self.peak_cpu=max(self.peak_cpu or 0,point['cpu_pct'])
        if point['rss_mib'] is not None: self.peak_rss=max(self.peak_rss or 0,point['rss_mib'])
        self.point=dict(point,peak_cpu_pct=self.peak_cpu,peak_rss_mib=self.peak_rss)
        return self.point


def pump_delay(busy, streaming, backlog, hidden=False):
    if backlog: return 15
    if busy or streaming: return 150
    return 500 if hidden else 350


def diagnostic_report(version, metrics, process, *, monitor_count, queue_depth, stream_depth, subscription_count, budget_used, budget_limit, hidden):
    # Explicit numeric allowlist. Never dump settings, log, symbol, path, key, URL or raw network errors.
    return dict(schema=1,version=version,platform=sys.platform,process={k:process.get(k) if type(process.get(k)) in (int,float) else None for k in ('cpu_pct','rss_mib','peak_cpu_pct','peak_rss_mib')},
                performance=metrics.snapshot(),monitor_count=int(monitor_count),queue_depth=int(queue_depth),stream_depth=int(stream_depth),subscription_count=int(subscription_count),budget_used=int(budget_used),budget_limit=int(budget_limit),tray_hidden=bool(hidden))
