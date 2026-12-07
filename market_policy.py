"""Process-local REST budget and provider cooldowns; no credentials or URLs retained."""
from collections import deque
from datetime import timezone
from email.utils import parsedate_to_datetime
from threading import Lock
from urllib.error import HTTPError
from urllib.parse import urlsplit
import math
import time


class RequestBlocked(ValueError):
    pass


def provider_for(url):
    host = urlsplit(url).hostname or ''
    if host == 'api.fugle.tw':
        return 'Fugle'
    if host in ('query1.finance.yahoo.com', 'query2.finance.yahoo.com'):
        return 'Yahoo'
    return None


def error_reason(exc):
    if isinstance(exc, RequestBlocked):
        return str(exc)
    if isinstance(exc, HTTPError):
        return {401:'HTTP 401 金鑰無效或未授權', 403:'HTTP 403 存取遭拒（可能權限不足）',
                429:'HTTP 429 服務限流', 404:'HTTP 404 資源不存在'}.get(exc.code, f'HTTP {exc.code} 服務異常')
    if isinstance(exc, ValueError):
        return '行情資料缺漏或格式異常'
    return '連線或解析失敗'


def retry_after(headers, wall_time=None):
    raw = headers.get('Retry-After') if headers else None
    if raw is not None:
        try:
            seconds = float(raw)
        except (TypeError, ValueError):
            try:
                dt = parsedate_to_datetime(raw)
                if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
                seconds = dt.timestamp() - (time.time() if wall_time is None else wall_time)
            except (TypeError, ValueError, OverflowError):
                return 60
        if math.isfinite(seconds): return max(1, math.ceil(seconds))
    return 60


class MarketBudget:
    """Count each actual urlopen attempt (including retry), across all workers.

    Fugle stock/futures share a conservative local limit. Nonblocking admission:
    denied requests do not occupy worker slots or consume budget. Yahoo has
    independent server-directed cooldown but no assumed quota.
    """
    def __init__(self, limit=60, clock=None):
        self.clock = clock or time.monotonic
        self.lock = Lock()
        self.attempts = deque()
        self.limit = limit
        self.cooldowns = {}
        self.last = {}
        self.blocked = {'Fugle':0, 'Yahoo':0}

    def configure(self, limit):
        if type(limit) is not int or not 1 <= limit <= 2000:
            raise ValueError('Fugle 額度須為 1–2000 次/分鐘')
        with self.lock: self.limit = limit

    def _prune(self, now):
        while self.attempts and now-self.attempts[0][0] >= 60:
            self.attempts.popleft()

    def admit(self, provider, category='quote'):
        if provider is None: return
        with self.lock:
            now = self.clock(); self._prune(now)
            wait = self.cooldowns.get(provider, 0)-now
            if wait > 0:
                self.blocked[provider] += 1
                raise RequestBlocked(f'{provider} 服務冷卻中（約 {math.ceil(wait)} 秒）')
            if provider == 'Fugle':
                if len(self.attempts) >= self.limit:
                    self.blocked[provider] += 1
                    raise RequestBlocked('Fugle 本機每分鐘額度已滿')
                self.attempts.append((now, category))

    def finish(self, provider, exc=None):
        if provider is None: return
        with self.lock:
            if isinstance(exc, HTTPError) and (exc.code == 429 or (exc.code in (503, 502, 504, 408, 500) and exc.headers and exc.headers.get('Retry-After'))):
                self.cooldowns[provider] = max(self.cooldowns.get(provider, 0), self.clock()+retry_after(exc.headers))
            self.last[provider] = 'HTTP 成功' if exc is None else error_reason(exc)

    def snapshot(self):
        with self.lock:
            now = self.clock(); self._prune(now)
            return dict(used=len(self.attempts), limit=self.limit,
                        quotes=sum(c=='quote' for _,c in self.attempts),
                        candles=sum(c=='candles' for _,c in self.attempts),
                        blocked=dict(self.blocked), last=dict(self.last),
                        cooldown={p:max(0,math.ceil(self.cooldowns.get(p,0)-now)) for p in self.blocked})


def quote_age(ts, now):
    if ts is None: return '時間未知'
    age = now-ts
    if age < -5: return '時間異常（未來）'
    age = max(0,int(age))
    if age < 120: return f'{age} 秒前'
    if age < 3600: return f'{age//60} 分前（可能延遲／休市）'
    return f'{age//3600} 小時前（可能延遲／休市）'
