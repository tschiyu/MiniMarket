"""V2.3: regular-session estimates and one optional Fugle stock stream.
No GUI access from the worker. No API keys in diagnostics or events.
"""
import json
import queue
import threading
import time
import performance as perf
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

TZ = timezone(timedelta(hours=8))
URL = 'wss://api.fugle.tw/marketdata/v1.0/stock/streaming'
MODES = ('rest', 'auto', 'websocket')


def session(kind, now=None):
    """Regular hours estimate only; holidays and special closings are not inferred."""
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError('aware datetime required')
    if kind == 'US':
        try:
            local = now.astimezone(ZoneInfo('America/New_York'))
        except ZoneInfoNotFoundError:
            return '未知', True  # fail open, never suppress updates without timezone data
        minute = local.hour * 60 + local.minute
        return ('美股一般盤', True) if local.weekday() < 5 and 570 <= minute <= 960 else ('一般盤外', False)
    local = now.astimezone(TZ)
    minute = local.hour * 60 + local.minute
    weekday = local.weekday()
    if kind == 'TW':
        return ('台股一般盤', True) if weekday < 5 and 540 <= minute <= 810 else ('一般盤外', False)
    if kind == 'FUT':
        if weekday < 5 and 525 <= minute <= 825:
            return '期貨日盤', True
        if (weekday < 5 and minute >= 900) or (1 <= weekday <= 5 and minute <= 300):
            return '期貨夜盤', True
        return '一般盤外', False
    return '未知', True


def rest_interval(kind, base, slow, closed_interval, ws_fresh=False, now=None):
    if slow and not session(kind, now)[1]:
        return max(base, closed_interval)
    return max(base, 120) if ws_fresh else base


def stream_symbols(items, limit):
    # Stock aggregates only: exclude indices, odd lots, futures and US stocks.
    result = []
    for kind, symbol, *_ in items:
        if kind != 'TW' or symbol.startswith('^') or symbol == 'IX0001':
            continue
        s = symbol.split('.')[0]
        if s and s[0].isdigit() and s.isalnum() and s not in result:
            result.append(s)
    return tuple(sorted(result[:limit]))


def packet(message, allowed):
    """Return a validated aggregate payload, or None for non-trade events."""
    if not isinstance(message, dict) or message.get('event') not in ('data', 'snapshot') or message.get('channel') != 'aggregates':
        return None
    d = message.get('data')
    if not isinstance(d, dict) or d.get('symbol') not in allowed or d.get('isTrial'):
        return None
    if not isinstance(d.get('lastTrade'), dict) or not d['lastTrade'].get('time'):
        return None
    return d


def connect(url):
    import websocket
    # Default TLS certificate and hostname verification remain enabled.
    return websocket.create_connection(url, timeout=5, enable_multithread=True)


class StockStream:
    """One connection, bounded queue, generation-tagged events, capped reconnect backoff."""
    def __init__(self, connector=connect, clock=time.monotonic):
        self.connector, self.clock = connector, clock
        self.events = queue.Queue(maxsize=2048)
        self.thread = None
        self.cancel = threading.Event()
        self.desired = ('', ())
        self.token = 0
        self.retry_at = 0
        self.failures = 0
        self.status = 'REST'
        self.fresh = {}
        self.connection_count = 0

    def configure(self, key, symbols):
        desired = (key, tuple(symbols))
        if desired != self.desired:
            self.desired = desired
            self.token += 1
            self.cancel.set()
            self.fresh.clear()
            self.failures = 0
            self.retry_at = self.clock() + (2 if self.thread else 0)
            self.status = '等待連線' if key and symbols else 'REST'
        if self.thread is not None and not self.thread.is_alive():
            self.thread = None
            if desired == self.desired and key and symbols and self.retry_at <= self.clock() and self.status not in ('等待連線','REST'):
                self.fresh.clear()
                self.status = 'REST 備援：連線中斷'
                self.retry_at = self.clock()+5
        if key and symbols and self.thread is None and self.clock() >= self.retry_at:
            self.cancel = threading.Event()
            self.status = '連線中'
            self.connection_count += 1
            perf.METRICS.add('ws_connections')
            if self.connection_count > 1: perf.METRICS.add('ws_reconnects')
            self.thread = threading.Thread(target=self._run, args=(self.token, key, tuple(symbols), self.cancel), daemon=True)
            self.thread.start()

    def emit(self, event):
        # Never silently discard crossing events. Overflow closes the connection and REST resumes.
        self.events.put(event, timeout=1)

    def _run(self, token, key, symbols, cancel):
        ws = None
        try:
            ws = self.connector(URL)
            if cancel.is_set():
                return
            ws.settimeout(1)
            ws.send(json.dumps({'event':'auth','data':{'apikey':key}}))
            started = last = self.clock()
            authenticated = False
            while not cancel.is_set():
                try:
                    raw = ws.recv()
                except Exception as e:
                    # websocket-client timeout class; test doubles may raise TimeoutError.
                    if not isinstance(e, TimeoutError) and type(e).__name__ != 'WebSocketTimeoutException':
                        raise
                    if self.clock()-last > 65 or (not authenticated and self.clock()-started > 12):
                        raise TimeoutError('stream timeout')
                    continue
                if not raw:
                    raise ConnectionError('closed')
                m = json.loads(raw)
                last = self.clock()
                if not isinstance(m, dict):
                    continue
                event = m.get('event')
                if event == 'error':
                    raise PermissionError('stream rejected')
                if event == 'authenticated' and not authenticated:
                    authenticated = True
                    for symbol in symbols:
                        ws.send(json.dumps({'event':'subscribe','data':{'channel':'aggregates','symbol':symbol}}))
                    self.emit((token,'status','已驗證，等待行情'))
                if not authenticated:
                    if self.clock()-started > 12:
                        raise TimeoutError('auth timeout')
                    continue
                d = packet(m, symbols)
                if d is not None:
                    self.emit((token,'quote',d))
        except Exception as exc:
            # Exception strings can contain credentials or server messages. Only class name is exposed.
            if not cancel.is_set():
                try:
                    self.emit((token,'failure',type(exc).__name__))
                except queue.Full:
                    pass
        finally:
            if ws is not None:
                try: ws.close(timeout=1)
                except Exception: pass
            if not cancel.is_set():
                # A second terminal event also handles normal close; queue overload is handled by pump.
                try: self.events.put((token,'ended',None),timeout=1)
                except queue.Full: pass

    def handle(self, token, event, value):
        if token != self.token:
            return False
        if event == 'status':
            self.status = value
        elif event == 'failure':
            perf.METRICS.add('ws_failures')
            self.status = 'REST 備援：'+value
            self.fresh.clear()
        elif event == 'ended':
            self.failures = min(self.failures+1,6)
            self.retry_at = self.clock()+min(120, 5*2**(self.failures-1))
            self.fresh.clear()
            if not self.status.startswith('REST 備援'):
                self.status = 'REST 備援：連線中斷'
        if event == 'quote': perf.METRICS.add('ws_quotes')
        return event == 'quote'

    def mark_quote(self, symbol):
        self.fresh[symbol] = self.clock()
        self.failures = 0
        self.status = '串流行情已收到'

    def is_fresh(self, symbol):
        return (self.thread is not None and self.thread.is_alive() and symbol in self.desired[1]
                and self.clock()-self.fresh.get(symbol, -1e9) <= 30)

    def close(self):
        self.cancel.set()
        self.token += 1
        self.fresh.clear()
        # Worker uses a 1-second receive timeout and 5-second connect timeout; it never calls Tk.
