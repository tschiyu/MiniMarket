"""Bounded network recovery, local backup and opt-in release lookup (no secrets)."""
import json
import os
import re
import socket
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError

VERSION = '2.6.0'
MAX_CONFIG = 2 * 1024 * 1024


def read_json(path):
    with Path(path).open('rb') as f:
        raw = f.read(MAX_CONFIG + 1)
    if len(raw) > MAX_CONFIG:
        raise ValueError('設定檔超過 2 MiB')
    data = json.loads(raw.decode('utf-8-sig'))
    if not isinstance(data, dict):
        raise ValueError('設定檔須為 JSON 物件')
    return data


def atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         prefix=path.name+'.', suffix='.tmp', delete=False) as f:
            temp = Path(f.name)
            json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def retry_request(call, sleep=None):
    """At most one immediate retry. 429/403 and invalid JSON are not retried."""
    sleep = sleep or time.sleep
    for attempt in range(2):
        try:
            return call()
        except HTTPError as e:
            if attempt or e.code not in (408, 500, 502, 503, 504) or e.headers and e.headers.get('Retry-After'):
                raise
        except (URLError, TimeoutError, socket.timeout, ConnectionError):
            if attempt:
                raise
        sleep(0.75)


def version_tuple(tag):
    match = re.fullmatch(r'[vV]?(\d{1,6})\.(\d{1,6})(?:\.(\d{1,6}))?', tag if isinstance(tag, str) else '')
    if not match:
        raise ValueError('不支援的正式版本標籤')
    return tuple(int(v or 0) for v in match.groups())


def release_error(exc):
    """Actionable diagnostics without logging remote response bodies or secrets."""
    if isinstance(exc, HTTPError):
        return {404:'HTTP 404：Repository 不存在、非公開或尚無正式 Release。',
                403:'HTTP 403：GitHub 拒絕查詢或 API 已達限額。',
                429:'HTTP 429：GitHub API 查詢過於頻繁，請稍後再試。'}.get(exc.code, f'HTTP {exc.code}：GitHub 查詢失敗。')
    if isinstance(exc, json.JSONDecodeError): return 'GitHub 回應不是有效 JSON。'
    if isinstance(exc, ValueError):
        if str(exc) in ('不支援的正式版本標籤','沒有正式 Release','請輸入 GitHub owner/repository，例如 myname/MiniMarket','GitHub Release 回應格式錯誤'):
            return str(exc)
        return 'ValueError：GitHub 回應資料格式錯誤。'
    if isinstance(exc, (URLError, TimeoutError, ConnectionError)): return '網路連線失敗或逾時，請確認網路及代理設定。'
    return type(exc).__name__


def repo_name(raw):
    raw = raw.strip()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}', raw) or raw.split('/')[1] in ('.','..'):
        raise ValueError('請輸入 GitHub owner/repository，例如 myname/MiniMarket')
    return raw


def check_release(repo, request):
    repo = repo_name(repo)
    result = request('https://api.github.com/repos/'+repo+'/releases/latest',
                     {'Accept':'application/vnd.github+json'})
    if result.get('draft') or result.get('prerelease'):
        raise ValueError('沒有正式 Release')
    tag = result.get('tag_name')
    newer = version_tuple(tag) > version_tuple(VERSION)
    # Construct a trusted URL rather than using arbitrary response links.
    return tag, newer, 'https://github.com/'+repo+'/releases/latest'
