"""Mini Market - Windows desktop watchlist; Python 3.10+ standard library."""
import os, sys, json, time, math, threading, queue, re, uuid
import windows_integration as win
import maintenance as maint
import updater
import logging, webbrowser
from logging.handlers import RotatingFileHandler
from pathlib import Path
from datetime import datetime, timezone, timedelta
from urllib.request import Request, urlopen
from urllib.parse import quote, urlencode
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog

TZ = timezone(timedelta(hours=8))
BG, PANEL, FG, MUTED, RED, GREEN = '#191c21','#242830','#e1e4e9','#9299a3','#f37b80','#70cfa2'
CONFIG = Path(os.getenv('LOCALAPPDATA', str(Path.home()))) / 'MiniMarket' / 'settings.json'
DEFAULT = {'items': [ ['TW','^TWII','加權指數'], ['FUT','TXF1!','台指期近月'], ['TW','2330','台積電'], ['TW','0050','元大台灣50'], ['US','NVDA','NVIDIA'], ['US','^IXIC','NASDAQ'], ['US','^SOX','費半'], ['US','^GSPC','S&P 500'], ['US','^DJI','道瓊'] ], 'interval':30, 'top':True,'alpha':1.0,'mono':False,'mode':'mini','geometry':'350x300','index':0,'ticker_width':760,'ticker_speed':55,'ticker_geometry':'','window_geometries':{}, 'pages':[], 'active_page':''}

MAX_PAGES=12
MAX_ALERTS=30
COLUMN_LABELS={'price':'價格','pct':'漲跌幅','change':'漲跌','range':'高 / 低','spark':'走勢','time':'時間','source':'來源','code':'代號'}
DEFAULT_COLUMNS={'mini':['price','pct','range','spark','time'], 'full':['code','price','pct','change','range','spark','time','source'], 'tiny':['price','pct','time'], 'ticker':['price','pct','time']}
COLUMN_ORDER=['code','price','pct','change','range','spark','time','source']
DEFAULT.update(alerts=[],alert_sound=False,columns=DEFAULT_COLUMNS,font_size=9,row_padding=1,spark_width=68)
DEFAULT_ROTATION={'enabled':False,'interval':15,'all_pages':True,'page_ids':[],'pause_hover':True,'skip_empty':True}
DEFAULT['rotation']=DEFAULT_ROTATION
DEFAULT_DESKTOP={'minimize_to_tray':True,'close_to_tray':False,'startup_hidden':False}
DEFAULT['desktop']=DEFAULT_DESKTOP
DEFAULT['update_repo']=''
DEFAULT['update_on_start']=False
LOG=logging.getLogger('MiniMarket')
CONFIG_NOTICE=''

def valid_geometry(value, fallback=''):
    return value if isinstance(value,str) and re.fullmatch(r'[1-9]\d{0,4}x[1-9]\d{0,4}(?:[+-]\d{1,6}[+-]\d{1,6})?',value) else fallback


def normalize_desktop(raw):
    raw=raw if isinstance(raw,dict) else {}
    return {k:raw[k] if isinstance(raw.get(k),bool) else v for k,v in DEFAULT_DESKTOP.items()}


def normalize_rotation(raw,pages):
    raw=raw if isinstance(raw,dict) else {}
    cfg=DEFAULT_ROTATION.copy()
    for k in ('enabled','all_pages','pause_hover','skip_empty'):
        if isinstance(raw.get(k),bool): cfg[k]=raw[k]
    try: cfg['interval']=max(5,min(60,int(raw.get('interval',15))))
    except (TypeError,ValueError,OverflowError): pass
    ids=raw.get('page_ids'); ids=ids if isinstance(ids,list) else []
    cfg['page_ids']=[p['id'] for p in pages if p['id'] in ids]
    return cfg


def rotation_pages(cfg):
    r=cfg['rotation']
    return [p['id'] for p in cfg['pages'] if (r['all_pages'] or p['id'] in r['page_ids']) and (not r['skip_empty'] or p['items'])]


def next_rotation_page(cfg):
    eligible=rotation_pages(cfg)
    if len(eligible)<2: return None
    current=cfg['active_page']
    # When a manual selection is excluded, continue from its position in tab order.
    order=[p['id'] for p in cfg['pages']]; i=order.index(current)
    return next((order[(i+j)%len(order)] for j in range(1,len(order)+1) if order[(i+j)%len(order)] in eligible),None)


def allowed_columns(mode):
    return COLUMN_ORDER if mode in ('mini','full') else ['code','price','pct','change','time']

def normalize_columns(raw):
    raw=raw if isinstance(raw,dict) else {}
    return {m:[k for k in allowed_columns(m) if k in (raw[m] if isinstance(raw.get(m),list) else defaults)] for m,defaults in DEFAULT_COLUMNS.items()}

def normalize_alerts(raw):
    out=[]; ids=set()
    for a in raw if isinstance(raw,list) else []:
        try:
            item=parse_items('|'.join(a['item']))[0]; target=number(a['target']); created=epoch(a['created']); direction=a['direction']; aid=a['id']
            if not isinstance(aid,str) or not aid or aid in ids or direction not in ('above','below') or target is None or target<=0 or not created: continue
            status=a.get('status','armed')
            if status not in ('armed','paused','fired'): continue
            out.append(dict(id=aid,item=item,target=target,direction=direction,created=created,status=status,fired_at=epoch(a.get('fired_at')),fired_price=number(a.get('fired_price')),fired_quote=epoch(a.get('fired_quote')),fired_source=str(a.get('fired_source',''))[:100])); ids.add(aid)
            if len(out)>=MAX_ALERTS: break
        except (KeyError,ValueError,TypeError,IndexError): continue
    return out

def alert_matches(alert,q,now):
    if alert['status']!='armed' or not q: return False
    ts=epoch(q.get('ts')); price=number(q.get('price')); source=q.get('source','')
    # Do not notify on pre-rule, stale, future, trial or incomplete-session quotes.
    if ts is None or price is None or ts<=alert['created'] or not -5<=now-ts<=1800 or '試撮' in source or source.endswith('*'): return False
    return price>=alert['target'] if alert['direction']=='above' else price<=alert['target']



def default_config():
    cfg=json.loads(json.dumps(DEFAULT,ensure_ascii=False))
    cfg['pages']=[{'id':'page1','name':'分頁 1','items':cfg['items']}]; cfg['active_page']='page1'
    return cfg

def active_page(cfg):
    return next(p for p in cfg['pages'] if p['id']==cfg['active_page'])

def sync_page(cfg):
    # Keep legacy items as a compatibility mirror of the active page.
    active_page(cfg)['items']=cfg['items']

def normalize_config(saved):
    cfg=default_config()
    if not isinstance(saved,dict): raise ValueError('設定檔須為 JSON 物件')
    cfg.update({k:v for k,v in saved.items() if k in cfg and k not in ('pages','active_page','items')})
    pages=[]; ids=set(); names=set()
    for page in saved.get('pages',[]) if isinstance(saved.get('pages'),list) else []:
        try:
            pid=page['id']; name=page['name'].strip()
            if not isinstance(pid,str) or not pid or pid in ids or not name or name.casefold() in names: continue
            items=parse_items('\n'.join('|'.join(x) for x in page['items']),allow_empty=True)
            pages.append({'id':pid,'name':name,'items':items}); ids.add(pid); names.add(name.casefold())
            if len(pages)>=MAX_PAGES: break
        except (TypeError,KeyError,ValueError,AttributeError): continue
    if not pages:
        try: cfg['items']=parse_items('\n'.join('|'.join(x) for x in saved.get('items',cfg['items'])),allow_empty=True)
        except (TypeError,ValueError): pass
        pages=[{'id':'page1','name':'分頁 1','items':cfg['items']}]
    cfg['pages']=pages; cfg['active_page']=saved.get('active_page') if saved.get('active_page') in [p['id'] for p in pages] else pages[0]['id']; cfg['items']=active_page(cfg)['items']
    for field,lo,hi,cast in [('interval',15,600,int),('alpha',.5,1,float),('ticker_width',320,2400,int),('ticker_speed',15,180,int),('index',0,29,int),('font_size',8,14,int),('row_padding',0,8,int),('spark_width',48,120,int)]:
        try: cfg[field]=max(lo,min(hi,cast(cfg[field])))
        except (TypeError,ValueError,OverflowError): cfg[field]=DEFAULT[field]
    if cfg['mode'] not in ('mini','tiny','full','ticker'): cfg['mode']='mini'
    if not isinstance(cfg['window_geometries'],dict): cfg['window_geometries']={}
    cfg['window_geometries']={k:v for k,v in cfg['window_geometries'].items() if k in ('mini','full','tiny') and valid_geometry(v)}
    cfg['geometry']=valid_geometry(cfg['geometry'],DEFAULT['geometry']); cfg['ticker_geometry']=valid_geometry(cfg['ticker_geometry'])
    for field in ('top','mono','update_on_start'):
        if not isinstance(cfg[field],bool): cfg[field]=DEFAULT[field]
    try: cfg['update_repo']=maint.repo_name(cfg['update_repo']) if cfg['update_repo'] else ''
    except (ValueError,AttributeError,TypeError): cfg['update_repo']=''
    cfg['desktop']=normalize_desktop(cfg['desktop']); cfg['rotation']=normalize_rotation(cfg['rotation'],pages); cfg['columns']=normalize_columns(cfg['columns']); cfg['alerts']=normalize_alerts(cfg['alerts']); cfg['alert_sound']=cfg['alert_sound'] is True
    return cfg

def validated_config(saved, strict_alerts=True):
    # Reject an invalid import rather than quietly dropping a page or alert.
    if not isinstance(saved,dict) or not ('pages' in saved or 'items' in saved):
        raise ValueError('非 Mini Market 設定檔')
    if 'pages' in saved:
        pages=saved['pages']
        if not isinstance(pages,list) or not 1<=len(pages)<=MAX_PAGES:
            raise ValueError('分頁數量或格式錯誤')
        for page in pages:
            if not isinstance(page,dict) or not isinstance(page.get('items'),list):
                raise ValueError('分頁格式錯誤')
            if any(not isinstance(i,list) or len(i)!=3 or not all(isinstance(x,str) for x in i) for i in page['items']):
                raise ValueError('商品格式錯誤')
    elif not isinstance(saved['items'],list) or any(not isinstance(i,list) or len(i)!=3 or not all(isinstance(x,str) for x in i) for i in saved['items']):
        raise ValueError('商品格式錯誤')
    cfg=normalize_config(saved)
    if 'pages' in saved and (len(cfg['pages'])!=len(saved['pages']) or any(len(a['items'])!=len(b['items']) for a,b in zip(cfg['pages'],saved['pages']))):
        raise ValueError('分頁或商品資料有誤')
    if 'pages' not in saved and len(cfg['items'])!=len(saved['items']):
        raise ValueError('商品資料有誤')
    if strict_alerts and 'alerts' in saved and (not isinstance(saved['alerts'],list) or len(cfg['alerts'])!=len(saved['alerts'])):
        raise ValueError('到價通知資料有誤')
    return cfg


def load_config():
    global CONFIG_NOTICE
    CONFIG_NOTICE=''
    try: return validated_config(maint.read_json(CONFIG),strict_alerts=False)
    except FileNotFoundError:
        if not CONFIG.with_suffix('.json.bak').exists(): return default_config()
    except (OSError,ValueError,TypeError): pass
    try:
        cfg=validated_config(maint.read_json(CONFIG.with_suffix('.json.bak')))
        CONFIG_NOTICE='設定檔無法讀取，已載入上一份備份。'
        # Preserve the damaged primary for diagnosis before any subsequent save.
        if CONFIG.exists():
            CONFIG.replace(CONFIG.with_name('settings.json.corrupt-'+uuid.uuid4().hex[:8]))
        return cfg
    except (OSError,ValueError,TypeError):
        CONFIG_NOTICE='設定檔與備份無法讀取，已載入預設值；原檔將保留。'
        return default_config()


def save_config(cfg):
    sync_page(cfg)
    if CONFIG.exists():
        try:
            raw=maint.read_json(CONFIG); previous=validated_config(raw)
        except (OSError,ValueError,TypeError):
            # Never replace the known-good backup with broken input.
            CONFIG.replace(CONFIG.with_name('settings.json.corrupt-'+uuid.uuid4().hex[:8]))
        else:
            if raw==cfg: return
            maint.atomic_json(CONFIG.with_suffix('.json.bak'),previous)
    maint.atomic_json(CONFIG,cfg)

# Search catalog: official Taiwan end-of-day symbol/name lists, not live quotes.
CATALOG_URLS = [('https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL','.TW','Code','Name'),('https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes','.TWO','SecuritiesCompanyCode','CompanyName')]
_catalog_cache={}
ALIASES = [(['TW','^TWII','加權指數'],'台股大盤 台灣加權 TAIEX TWII'),(['FUT','TXF1!','台指期近月'],'台指期 台指 台灣期貨 TX TXF TXF1'),(['US','^IXIC','NASDAQ'],'那斯達克 納斯達克 IXIC'),(['US','^SOX','費半'],'費城半導體 SOX'),(['US','^GSPC','S&P 500'],'標普 SP500 GSPC'),(['US','^DJI','道瓊'],'道瓊工業 DJI'),(['US','NVDA','NVIDIA'],'輝達 英偉達'),(['US','AAPL','Apple'],'蘋果'),(['US','TSLA','Tesla'],'特斯拉')]

def item_identity(item):
    kind,symbol=item[:2]; symbol=symbol.upper()
    if kind=='TW': symbol=re.sub(r'\.(TW|TWO)$','',symbol)
    return kind,symbol

def search_symbols(query):
    query=query.strip(); q=query.casefold(); out={}; warnings=[]
    if not q: return [],[]
    def add(item):
        k=item_identity(item)
        if k not in out: out[k]=item
    for item,alias in ALIASES:
        if q in (' '.join(item[1:])+' '+alias).casefold(): add(item[:])
    taiwan=bool(re.search(r'[\u3400-\u9fff]',q) or re.match(r'^\d',q))
    if taiwan:
        def catalog(spec):
            url,suffix,code,name=spec; cached=_catalog_cache.get(url)
            if cached and time.monotonic()-cached[0]<3600: return cached[1],None
            try:
                data=data_request(url); rows=[]
                for x in data:
                    c=str(x.get(code,'')).strip(); n=str(x.get(name,'')).strip()
                    if c and n and re.fullmatch(r'[A-Za-z0-9]+',c): rows.append(['TW',c+suffix,n])
                if not rows: raise ValueError('空清單')
                _catalog_cache[url]=(time.monotonic(),rows); return rows,None
            except Exception: return (cached[1] if cached else []),'台股部分名錄無法更新'
        with ThreadPoolExecutor(max_workers=2) as pool:
            for rows,err in pool.map(catalog,CATALOG_URLS):
                if err: warnings.append(err)
                for item in rows:
                    if q in item[1].casefold() or q in item[2].casefold(): add(item)
    exact=any(q in (i[1].casefold(),item_identity(i)[1].casefold(),i[2].casefold()) for i in out.values())
    if not exact:
        try:
            data=data_request('https://query1.finance.yahoo.com/v1/finance/search?'+urlencode({'q':query,'quotesCount':20,'newsCount':0,'lang':'zh-TW','region':'TW'}))
            for x in data.get('quotes',[]):
                sym=str(x.get('symbol','')).upper(); exchange=x.get('exchange',''); typ=x.get('quoteType','')
                if not re.fullmatch(r'[A-Z0-9.^!_\-]+',sym) or typ not in ('EQUITY','ETF','INDEX'): continue
                if sym.endswith(('.TW','.TWO')): kind='TW'
                elif exchange in ('NMS','NGM','NCM','NYQ','ASE','PCX','BTS','PNK','OQB','OQX','DJI','SNP','NIM','WCB') or sym in ('^IXIC','^SOX','^GSPC','^DJI'): kind='US'
                else: continue
                add([kind,sym,x.get('shortname') or x.get('longname') or sym])
        except Exception: warnings.append('Yahoo 名稱搜尋失敗')
    # Verify exact codes using the existing quote endpoint if name search is blocked.
    if not exact and re.fullmatch(r'[A-Za-z0-9.^_\-]+',query):
        sym=query.upper(); kind='TW' if re.match(r'^\d',sym) or sym.endswith(('.TW','.TWO')) else 'US'
        if item_identity([kind,sym]) not in out:
            try:
                d=yahoo(kind,sym); actual=d.get('symbol') or sym
                if kind=='TW' or '.' not in actual or actual in ('^IXIC','^SOX','^GSPC','^DJI'):
                    add([kind,actual,d.get('name') or actual])
            except Exception: warnings.append('代號行情驗證失敗')
    def rank(i):
        code=i[1].casefold(); bare=item_identity(i)[1].casefold(); name=i[2].casefold()
        return (0 if q in (code,bare) else 1 if q==name else 2 if bare.startswith(q) else 3,code)
    return sorted(out.values(),key=rank)[:50],list(dict.fromkeys(warnings))

def parse_items(text,allow_empty=False):
    out=[]; seen=set()
    for i,line in enumerate(text.splitlines(),1):
        if not line.strip() or line.lstrip().startswith('#'): continue
        p=[x.strip() for x in line.split('|',2)]
        if len(p)!=3 or p[0].upper() not in ('TW','US','FUT') or not re.fullmatch(r'[A-Za-z0-9.^!_\-]+',p[1]) or not p[2]:
            raise ValueError(f'第 {i} 行格式錯誤：市場|代號|名稱')
        item=[p[0].upper(),p[1].upper(),p[2]]
        if item_identity(item) in seen: raise ValueError(f'第 {i} 行代號重複')
        seen.add(item_identity(item)); out.append(item)
    if not (0 if allow_empty else 1)<=len(out)<=30: raise ValueError('每分頁最多 30 檔商品')
    return out

def number(x):
    try:
        v=float(x); return v if math.isfinite(v) else None
    except (TypeError,ValueError,OverflowError): return None

def first(*args):
    return next((n for x in args if (n:=number(x)) is not None),None)

def epoch(x):
    n=number(x)
    if n is None or n<=0: return None
    while n>1e11: n/=1000
    return n

def stamp(x):
    try: return datetime.fromtimestamp(x,TZ).strftime('%m/%d %H:%M:%S') if x else '時間未知'
    except (ValueError, OSError, OverflowError): return '時間未知'

def quote_time(ts, full=False, now=None):
    """Exchange quote timestamp in Taiwan time, never the local polling time."""
    if not ts: return '—'
    try:
        dt=datetime.fromtimestamp(ts,TZ)
        if full: return stamp(ts)
        now=now or datetime.now(TZ)
        return dt.strftime('%H:%M' if dt.date()==now.date() else '%m/%d %H:%M')
    except (ValueError,OSError,OverflowError,TypeError): return '—'

def data_request(url,headers=None):
    req=Request(url,headers={'User-Agent':'Mozilla/5.0 MiniMarket/'+maint.VERSION,'Accept':'application/json',**(headers or {})})
    def read():
        with urlopen(req,timeout=8) as r: return json.load(r)
    return maint.retry_request(read)

def result(price,change,pct,ts,source,detail=''):
    price=number(price); change=number(change); pct=number(pct)
    if price is None: raise ValueError('無成交價')
    return dict(price=price,change=change,pct=pct,ts=epoch(ts),source=source,detail=detail)

def series_points(pairs, quote_ts):
    """Use only finite, timestamped source closes no later than the quote."""
    if not quote_ts: return []
    points={}
    for t,p in pairs:
        t=epoch(t); p=number(p)
        if t is not None and p is not None and t<=quote_ts: points[t]=p
    return sorted(points.items())


def yahoo_series(chart, q, kind):
    m=chart['meta']; indicator=(chart.get('indicators') or {}).get('quote') or [{}]
    points=series_points(zip(chart.get('timestamp') or [],(indicator[0] or {}).get('close') or []),q['ts'])
    # Yahoo range=1d returns regular-session bars; filter to the quote's exchange-local date.
    offset=number(m.get('gmtoffset'))
    if offset is None and kind=='TW': offset=28800
    if offset is not None and q['ts']:
        day=math.floor((q['ts']+offset)/86400)
        points=[(t,p) for t,p in points if math.floor((t+offset)/86400)==day]
    return points


def yahoo_parse(d,kind):
    chart=d['chart']['result'][0]; m=chart['meta']; price=number(m.get('regularMarketPrice'))
    prev=first(m.get('chartPreviousClose'),m.get('previousClose'))
    delta=price-prev if price is not None and prev is not None else None
    pct=delta/prev*100 if delta is not None and prev else None
    q=result(price,delta,pct,m.get('regularMarketTime'),'Yahoo 延遲/未保證' if kind=='TW' else 'Yahoo 未保證',str(m.get('currency','')))
    q.update(previous=prev,high=number(m.get('regularMarketDayHigh')),low=number(m.get('regularMarketDayLow')),volume=number(m.get('regularMarketVolume')),value=None,currency=m.get('currency',''),name=m.get('shortName') or m.get('longName') or '',symbol=m.get('symbol',''))
    q['series']=yahoo_series(chart,q,kind); q['series_status']='Yahoo 5 分 K' if q['series'] else '無分時資料'
    return q

def yahoo(kind,symbol):
    if kind=='TW' and not symbol.startswith('^') and not symbol.endswith(('.TW','.TWO')):
        symbols=[symbol+'.TW',symbol+'.TWO']
    else: symbols=[symbol]
    for s in symbols:
        try:
            u='https://query1.finance.yahoo.com/v8/finance/chart/'+quote(s,safe='')+'?range=1d&interval=5m'
            return yahoo_parse(data_request(u),kind)
        except Exception as e: last=e
    raise last

def fugle_parse(d, session):
    trial=d.get('isTrial',False); trade=d.get('lastTrial' if trial else 'lastTrade') or {}
    q=result(first(d.get('lastPrice'),trade.get('price'),d.get('closePrice')),d.get('change'),d.get('changePercent'),first(trade.get('time'),d.get('closeTime')),'Fugle '+session+(' 試撮' if trial else ''),d.get('symbol',''))
    total=d.get('total') or {}
    q.update(previous=number(d.get('previousClose')),high=number(d.get('highPrice')),low=number(d.get('lowPrice')),volume=number(total.get('tradeVolume')),value=number(total.get('tradeValue')),currency='TWD',name=d.get('name',''),symbol=d.get('symbol',''))
    q['session']=session; q['session_date']=d.get('date'); return q


_candle_cache={}
_candle_lock=threading.Lock()


def fugle_series(d,q):
    # The API's night-session date is the opening date, even after midnight.
    if not q.get('session_date') or d.get('date')!=q['session_date']: return []
    if q.get('symbol') and d.get('symbol')!=q['symbol']: return []
    pairs=[]
    for bar in d.get('data') or []:
        try:
            dt=datetime.fromisoformat(bar['date'].replace('Z','+00:00'))
            if dt.tzinfo is None: dt=dt.replace(tzinfo=TZ)
            pairs.append((dt.timestamp(),bar.get('close')))
        except (KeyError,AttributeError,TypeError,ValueError,OverflowError): continue
    return series_points(pairs,q.get('ts'))


def attach_fugle_series(q, root, sym, key):
    q['series']=[]; q['series_status']='無分時資料'
    if not q.get('session_date') or not q.get('ts'): return q
    session=q['session']; cache_key=(root,sym,session,q['session_date'],q.get('symbol'),hash(key))
    with _candle_lock: cached=_candle_cache.get(cache_key)
    try:
        if cached and time.monotonic()-cached[0]<60:
            data=cached[1]
        else:
            url=f'https://api.fugle.tw/marketdata/v1.0/{root}/intraday/candles/'+quote(sym,safe='')+'?timeframe=5'
            if session=='夜盤': url+='&session=afterhours'
            data=data_request(url,{'X-API-KEY':key})
            if data.get('date')==q['session_date'] and (not q.get('symbol') or data.get('symbol')==q['symbol']):
                with _candle_lock:
                    # Bound memory across page switches, contracts and dates.
                    for k,(t,_) in list(_candle_cache.items()):
                        if time.monotonic()-t>=60: _candle_cache.pop(k,None)
                    if len(_candle_cache)>=360: _candle_cache.pop(next(iter(_candle_cache)))
                    _candle_cache[cache_key]=(time.monotonic(),data)
        q['series']=fugle_series(data,q)
        if q['series']: q['series_status']='Fugle '+session+' 5 分 K'
    except Exception:
        # A candle failure must not discard the successfully received quote.
        q['series_status']='分時查詢失敗'
    return q


def fugle(kind,symbol,key,now=None):
    now=now or datetime.now(TZ); root='futopt' if kind=='FUT' else 'stock'
    base=f'https://api.fugle.tw/marketdata/v1.0/{root}/intraday/quote/'
    sym='IX0001' if symbol=='^TWII' else symbol.split('.')[0]
    if kind=='FUT':
        # Compare actual timestamps of day and night snapshots. Do not assume holiday calendar.
        quotes=[]; errors=[]
        for params,label in [('', '日盤'),('?session=afterhours','夜盤')]:
            try: quotes.append(fugle_parse(data_request(base+quote(sym,safe='')+params,{'X-API-KEY':key}),label))
            except Exception as e: errors.append(e)
        if not quotes: raise errors[-1]
        q=max(quotes,key=lambda x:x['ts'] or 0)
        if len(quotes)<2: q['source']+='*'; q['detail']+=' / 另一時段查詢失敗'
        return attach_fugle_series(q,root,sym,key)
    q=fugle_parse(data_request(base+quote(sym,safe=''),{'X-API-KEY':key}),'台股')
    return attach_fugle_series(q,root,sym,key)

def fetch(item, key):
    kind,symbol,_=item
    if kind=='FUT':
        if not key: raise ValueError('台指期需 Fugle API Key')
        return fugle(kind,symbol,key)
    if kind=='TW' and key:
        try: return fugle(kind,symbol,key)
        except Exception: pass
    return yahoo(kind,symbol)

def fmt(n, signed=False, percent=False):
    if n is None: return '—'
    return f'{n:+,.2f}' + ('%' if percent else '') if signed else f'{n:,.2f}'.rstrip('0').rstrip('.')

def paint_sparkline(canvas,q,mono=False):
    """Compact actual 5-minute closes; no simulated prices or filled missing bars."""
    canvas.delete('all')
    w=int(canvas.cget('width')); h=int(canvas.cget('height')); pad=3
    q=q or {}; points=q.get('series') or []
    if not points:
        canvas.create_text(w/2,h/2,text='—',fill=MUTED,tags='missing'); return
    prices=[p for _,p in points]; ref=number(q.get('previous'))
    lo=min(prices+([ref] if ref is not None else [])); hi=max(prices+([ref] if ref is not None else []))
    span=hi-lo; first_t,last_t=points[0][0],points[-1][0]
    def y(p): return h/2 if not span else h-pad-(p-lo)/span*(h-2*pad)
    def x(t): return w/2 if first_t==last_t else pad+(t-first_t)/(last_t-first_t)*(w-2*pad)
    color=FG if mono or ref is None or prices[-1]==ref else RED if prices[-1]>ref else GREEN
    coords=[v for t,p in points for v in (x(t),y(p))]
    if ref is not None: canvas.create_line(pad,y(ref),w-pad,y(ref),fill=MUTED,dash=(2,3),tags='reference')
    if len(points)==1:
        xx,yy=coords; canvas.create_oval(xx-2,yy-2,xx+2,yy+2,fill=color,outline='',tags='series')
    else: canvas.create_line(*coords,fill=color,width=1.5,tags='series')


class App:
    def __init__(self,root,desktop=False,instance=None,startup=False):
        self.root=root; self.cfg=load_config(); self.key=os.getenv('FUGLE_API_KEY','').strip(); self.quotes={}; self.errors={}; self.messages=queue.Queue(); self.busy=False; self.pending=False; self.generation=0; self.timer=None; self.closing=False
        self.ticker_job=None; self.ticker_offset=0.; self.ticker_period=0; self.ticker_paused=False; self.rendering=False; self.ticker_canvas=None
        self.row_drag=None; self.row_widgets=[]; self.row_canvas=None; self.row_hover=None; self.row_hover_job=None; self.row_scroll=0.; self.row_scroll_page=None
        self.rotation_job=None; self.rotation_due=0.; self.ticker_dragging=False
        self.alpha_save_job=None; self.alpha_dragging=False; self.alpha_scale=None; self.alpha_label=None
        self.desktop=desktop; self.instance=instance; self.tray=None; self.tray_messages=queue.Queue(); self.tray_hidden=False; self.desktop_job=None; self.startup_pending=bool(startup and self.cfg['desktop']['startup_hidden']); self.desktop_notice=''
        self.tray_ready=False; self.save_error=False; self.failed_batches=0; self.update_busy=False; self.update_job=None; self.startup_update_job=None
        root.title('Mini Market'); root.configure(bg=BG);
        try: root.iconphoto(True,tk.PhotoImage(file=str(Path(__file__).resolve().parent/'assets'/'minimarket.png')))
        except tk.TclError: pass
        root.geometry(self.cfg['geometry']); root.protocol('WM_DELETE_WINDOW',self.request_close)
        root.bind('<Control-r>',lambda e:self.toggle_rotation()); root.bind('<Control-Shift-R>',lambda e:self.rotation_settings()); root.bind('<Control-l>',lambda e:self.alert_manager()); root.bind('<Control-d>',lambda e:self.display_settings()); root.bind('<Control-Tab>',lambda e:self.step_page(1)); root.bind('<Control-Shift-Tab>',lambda e:self.step_page(-1)); root.bind('<Control-f>',lambda e:self.search()); root.bind('<F5>',lambda e:self.refresh()); root.bind('<Control-m>',lambda e:self.cycle_mode()); root.bind('<Control-comma>',lambda e:self.settings()); root.bind('<Control-t>',lambda e:self.toggle_top()); root.bind('<Configure>',self.geometry_changed); root.bind('<Escape>',lambda e:self.set_mode('mini') if self.cfg['mode']=='ticker' else None)
        self.render(resize=False); self.drain_job=self.root.after(100,self.drain); self.refresh(); self.reset_rotation()
        if self.desktop:
            root.bind('<Unmap>',self.desktop_unmap,add='+'); root.bind('<Control-h>',lambda e:self.hide_to_tray())
            self.tray=win.WindowsTray(self.tray_messages)
            self.desktop_job=root.after(100,self.desktop_poll)
        if CONFIG_NOTICE: root.after(200,lambda: messagebox.showwarning('設定復原',CONFIG_NOTICE,parent=root) if not self.closing else None)
        root.bind('<Control-b>',lambda e:self.maintenance_settings())
        if self.cfg['update_on_start'] and self.cfg['update_repo']:
            self.startup_update_job=root.after(2500,self.startup_update)
    def desktop_unmap(self,event):
        if event.widget==self.root and not self.rendering and not self.tray_hidden and self.cfg['desktop']['minimize_to_tray']:
            # Tk's internal unmap for render/withdraw is not a user minimize.
            if self.root.state()=='iconic': self.hide_to_tray()
    def hide_to_tray(self):
        if self.closing or self.tray_hidden: return 'break'
        if not self.tray_ready or not self.tray or not self.tray.ready:
            if self.root.state()=='normal' and self.cfg['mode']!='ticker': self.root.iconify()
            return 'break'
        # Never hide a modal or editing window unexpectedly.
        if self.root.grab_current() is not None or any(isinstance(w,tk.Toplevel) and w.winfo_exists() and w.winfo_ismapped() for w in self.root.winfo_children()):
            if self.root.state()=='iconic': self.root.deiconify()
            return 'break'
        if self.root.state()=='normal': self.remember_geometry()
        self.tray_hidden=True; self.stop_ticker(); self.cancel_row_drag(); self.cancel_row_hover(); self.stop_rotation(); self.save(); self.root.withdraw()
        return 'break'
    def show_from_tray(self):
        if self.closing: return
        was_hidden=self.tray_hidden; self.tray_hidden=False
        self.root.deiconify()
        if was_hidden: self.render(False); self.reset_rotation()
        self.root.lift()
        try: self.root.focus_force()
        except tk.TclError: pass
    def request_close(self):
        if self.cfg['desktop']['close_to_tray'] and self.tray_ready and self.tray and self.tray.ready:
            self.hide_to_tray()
        else: self.close()
    def desktop_poll(self):
        self.desktop_job=None
        if self.closing: return
        if self.instance:
            try:
                if self.instance.requested(): self.startup_pending=False; self.show_from_tray()
            except OSError: pass
        try:
            while True:
                command=self.tray_messages.get_nowait()
                if command=='ready':
                    self.tray_ready=True; self.desktop_notice=''; self.root.title('Mini Market')
                    if self.startup_pending: self.hide_to_tray()
                    self.startup_pending=False
                elif command=='failed':
                    self.tray_ready=False; self.startup_pending=False; self.desktop_notice='系統匣不可用；主視窗維持可見。請確認 Windows 桌面及執行依賴。'
                    if self.tray_hidden: self.show_from_tray()
                    self.root.title('Mini Market — 系統匣不可用')
                elif command=='show': self.startup_pending=False; self.show_from_tray()
                elif command=='hide': self.hide_to_tray()
                elif command=='refresh': self.refresh()
                elif command=='alerts': self.show_from_tray(); self.alert_manager()
                elif command=='settings': self.show_from_tray(); self.desktop_settings()
                elif command=='quit': self.close(); return
        except queue.Empty: pass
        if not self.closing: self.desktop_job=self.root.after(150,self.desktop_poll)
    def desktop_settings(self):
        old=getattr(self,'desktop_window',None)
        if old is not None and old.winfo_exists(): old.lift(); return old
        w=tk.Toplevel(self.root); self.desktop_window=w; w.title('Mini Market Windows 常駐設定'); w.configure(bg=BG); w.transient(self.root); w.minsize(410,290)
        values={k:tk.BooleanVar(value=v) for k,v in self.cfg['desktop'].items()}
        startup_value=None; error=''
        if self.desktop:
            try: startup_value=win.get_startup()
            except (OSError,ValueError) as e: error=str(e)
        auto=tk.BooleanVar(value=startup_value is not None)
        for k,label in [('minimize_to_tray','按最小化時縮至系統匣'),('close_to_tray','按視窗 X 時縮至系統匣（非結束）')]:
            b=ttk.Checkbutton(w,text=label,variable=values[k]); b.pack(anchor='w',padx=12,pady=5)
            if not self.desktop: b.state(['disabled'])
        b=ttk.Checkbutton(w,text='登入 Windows 時自動啟動',variable=auto); b.pack(anchor='w',padx=12,pady=5)
        if not self.desktop or error: b.state(['disabled'])
        b=ttk.Checkbutton(w,text='登入自動啟動時直接縮至系統匣',variable=values['startup_hidden']); b.pack(anchor='w',padx=12,pady=5)
        if not self.desktop: b.state(['disabled'])
        note=error or self.desktop_notice or ('系統匣已就緒' if self.tray_ready else '系統匣尚未就緒' if self.desktop else '僅 Windows 正式執行時支援系統匣與登入啟動')
        self.label(w,note,fg=MUTED,wraplength=380,justify='left').pack(anchor='w',padx=12,pady=5)
        self.label(w,'登入啟動項目由 Windows 管理；若已移動程式，請重新套用。\n系統匣右鍵選「結束」才會停止行情及通知。',fg=MUTED,wraplength=380,justify='left').pack(anchor='w',padx=12,pady=6)
        def apply():
            if self.desktop and not error:
                try:
                    # Re-register an enabled path on explicit Apply, not on every launch.
                    if auto.get() or startup_value is not None: win.set_startup(auto.get())
                except (OSError,ValueError) as e: messagebox.showerror('登入啟動設定失敗',str(e),parent=w); return
            self.cfg['desktop']={k:v.get() for k,v in values.items()}; self.save(); w.destroy()
        f=tk.Frame(w,bg=BG); f.pack(fill='x',padx=10,pady=8)
        self.button(f,'套用並儲存',apply).pack(side='right'); self.button(f,'結束 Mini Market',self.close).pack(side='left'); return w
    def geometry_changed(self,event):
        if event.widget==self.root and not self.tray_hidden and not self.rendering and self.root.state()=='normal':
            self.remember_geometry()
    def remember_geometry(self):
        g=self.root.geometry(); mode=self.cfg['mode']
        if mode=='ticker': self.cfg['ticker_geometry']=g
        else:
            self.cfg['geometry']=g; self.cfg['window_geometries'][mode]=g
    def save(self):
        # Any explicit settings write also commits the current live opacity.
        if self.alpha_save_job is not None:
            self.root.after_cancel(self.alpha_save_job); self.alpha_save_job=None
        try: save_config(self.cfg); self.save_error=False
        except (OSError,ValueError) as exc:
            LOG.error('Settings save failed: %s',type(exc).__name__)
            if not self.save_error:
                self.save_error=True
                messagebox.showwarning('設定儲存失敗','無法寫入本機設定，請檢查磁碟空間及資料夾權限。',parent=self.root)
    def close(self):
        if self.closing: return
        self.closing=True; self.stop_rotation(); self.stop_ticker(); self.cancel_row_drag(); self.cancel_row_hover()
        for job in (self.timer,getattr(self,'drain_job',None),self.desktop_job,self.update_job,self.startup_update_job):
            if job is not None: self.root.after_cancel(job)
        def close_searches(w):
            for child in w.winfo_children():
                if isinstance(child,SearchWindow): child.close()
                else: close_searches(child)
        close_searches(self.root)
        if not self.tray_hidden and self.root.state()=='normal': self.remember_geometry()
        self.save()
        if self.tray: self.tray.stop()
        self.root.destroy()
    def label(self,parent,text='',**kw):
        return tk.Label(parent,text=text,bg=kw.pop('bg',BG),fg=kw.pop('fg',FG),font=kw.pop('font',('Microsoft JhengHei UI',9)),**kw)
    def button(self,parent,text,command):
        return tk.Button(parent,text=text,command=command,relief='flat',bd=0,bg=PANEL,fg=FG,activebackground='#3c424d',activeforeground=FG,font=('Microsoft JhengHei UI',9),padx=5,pady=1,takefocus=False)
    def set_opacity(self,value):
        """Apply immediately; persist after a short idle period, not on every pixel."""
        if self.closing: return
        try: alpha=float(value)
        except (TypeError,ValueError): return
        if not math.isfinite(alpha): return
        alpha=round(max(.5,min(1.,alpha)),2)
        if self.alpha_label is not None and self.alpha_label.winfo_exists():
            self.alpha_label.configure(text=f'{round(alpha*100)}%')
        if alpha==self.cfg['alpha']: return
        self.root.attributes('-alpha',alpha); self.cfg['alpha']=alpha
        if self.alpha_save_job is not None: self.root.after_cancel(self.alpha_save_job)
        self.alpha_save_job=self.root.after(350,self.flush_opacity)
    def flush_opacity(self,event=None):
        if self.alpha_save_job is not None:
            self.root.after_cancel(self.alpha_save_job); self.alpha_save_job=None
            self.save()
    def opacity_press(self,event=None):
        self.alpha_dragging=True
    def opacity_release(self,event=None):
        self.alpha_dragging=False
        self.flush_opacity()
        if self.cfg['rotation']['enabled']: self.reset_rotation()
    def opacity_control(self,parent,compact=False,narrow=False):
        """A persistent control outside the quote rows, including ticker mode."""
        frame=tk.Frame(parent,bg=BG)
        if not narrow: self.label(frame,'透明' if compact else '透明度',fg=MUTED,font=('Microsoft JhengHei UI',8)).pack(side='left')
        self.alpha_scale=ttk.Scale(frame,from_=.5,to=1.,length=48 if narrow else 60 if compact else 94,orient='horizontal',value=self.cfg['alpha'],command=self.set_opacity,takefocus=True)
        self.alpha_scale.pack(side='left',padx=(3,1))
        self.alpha_label=self.label(frame,f"{round(self.cfg['alpha']*100)}%",fg=MUTED,width=4,anchor='e',font=('Microsoft JhengHei UI',8)); self.alpha_label.pack(side='left')
        self.alpha_scale.bind('<ButtonPress-1>',self.opacity_press,add='+')
        self.alpha_scale.bind('<ButtonRelease-1>',self.opacity_release,add='+')
        def adjust(event,step):
            self.alpha_scale.set(max(.5,min(1.,self.cfg['alpha']+step))); return 'break'
        for key,step in [('<Left>',-.05),('<Down>',-.05),('<Right>',.05),('<Up>',.05)]:
            self.alpha_scale.bind(key,lambda e,v=step:adjust(e,v))
        self.alpha_scale.bind('<Home>',lambda e:adjust(e,-1))
        self.alpha_scale.bind('<End>',lambda e:adjust(e,1))
        return frame
    def render(self,resize=True):
        if self.tray_hidden: return
        r=self.root; mode=self.cfg['mode']; self.rendering=True; self.ticker_dragging=False; self.alpha_dragging=False; self.stop_ticker(); self.ticker_canvas=None; self.cancel_row_drag(); self.cancel_row_hover(); self.row_canvas=None; self.row_widgets=[]; self.row_hover=None
        if bool(r.overrideredirect()) != (mode=='ticker'):
            r.withdraw(); r.overrideredirect(mode=='ticker'); r.deiconify()
        r.attributes('-topmost',self.cfg['top']); r.attributes('-alpha',self.cfg['alpha'])
        for w in r.winfo_children():
            if not isinstance(w,tk.Toplevel): w.destroy()
        if mode=='ticker':
            self.render_ticker(resize); r.update_idletasks(); self.rendering=False; self.remember_geometry(); return
        if mode=='tiny': size=(350,88); minimum=(320,80)
        elif mode=='full': size=(850,390); minimum=(350,220)
        else: size=(520,300); minimum=(320,140)
        r.minsize(*minimum)
        if resize: r.geometry(self.cfg['window_geometries'].get(mode,f'{size[0]}x{size[1]}'))
        elif self.cfg['window_geometries'].get(mode): r.geometry(self.cfg['window_geometries'][mode])
        bar=tk.Frame(r,bg=BG); bar.pack(fill='x',padx=5,pady=(3,2))
        pagebtn=self.button(bar,self.page_caption()+' ▾',lambda:self.page_menu(pagebtn)); pagebtn.pack(side='left')
        for txt,fn in ([('縮至匣',self.hide_to_tray)] if self.desktop else [])+[('設定',self.settings),('＋',self.search),('模式',self.cycle_mode),('置頂✓' if self.cfg['top'] else '置頂',self.toggle_top),('↻',self.refresh)]: self.button(bar,txt,fn).pack(side='right',padx=1)
        if mode!='tiny': self.render_tabs(r)
        footer=tk.Frame(r,bg=BG); footer.pack(side='bottom',fill='x',padx=5,pady=(1,2))
        self.opacity_control(footer).pack(side='right')
        self.status=self.label(footer,'',fg=MUTED,font=('Microsoft JhengHei UI',8),anchor='w'); self.status.pack(side='left',fill='x',expand=True)
        self.body=tk.Frame(r,bg=BG); self.body.pack(fill='both',expand=True,padx=5)
        self.draw(); r.update_idletasks(); self.rendering=False; self.remember_geometry()
    def page_caption(self):
        name=active_page(self.cfg)['name']; return ('↻ ' if self.cfg['rotation']['enabled'] else '')+(name if len(name)<=7 else name[:6]+'…')
    def render_tabs(self,parent):
        bar=tk.Frame(parent,bg=BG); bar.pack(fill='x',padx=5,pady=(0,3))
        self.button(bar,'＋',self.prompt_new_page).pack(side='right',padx=(3,0))
        c=tk.Canvas(bar,bg=BG,height=25,highlightthickness=0); c.pack(side='left',fill='x',expand=True)
        f=tk.Frame(c,bg=BG); c.create_window((0,0),window=f,anchor='nw'); selected=None
        for p in self.cfg['pages']:
            b=self.button(f,p['name'],lambda pid=p['id']:self.switch_page(pid)); b.pack(side='left',padx=(0,2))
            if p['id']==self.cfg['active_page']: b.configure(bg='#486989',fg='white'); selected=b
        f.update_idletasks(); width=f.winfo_reqwidth(); c.configure(scrollregion=(0,0,width,25))
        if selected and width: c.xview_moveto(max(0,(selected.winfo_x()-40)/width))
        c.bind('<MouseWheel>',lambda e:c.xview_scroll(-1 if e.delta>0 else 1,'units'))
        for b in f.winfo_children(): b.bind('<MouseWheel>',lambda e:c.xview_scroll(-1 if e.delta>0 else 1,'units'))
    def populate_page_menu(self,m):
        for p in self.cfg['pages']:
            m.add_command(label=('✓ ' if p['id']==self.cfg['active_page'] else '    ')+p['name']+f" ({len(p['items'])})",command=lambda pid=p['id']:self.switch_page(pid))
        m.add_separator(); m.add_command(label='停止分頁輪播 (Ctrl+R)' if self.cfg['rotation']['enabled'] else '啟用分頁輪播 (Ctrl+R)',command=self.toggle_rotation); m.add_command(label='分頁輪播設定…',command=self.rotation_settings); m.add_separator(); m.add_command(label='新增分頁…',command=self.prompt_new_page); m.add_command(label='重新命名目前分頁…',command=self.prompt_rename_page)
        m.add_command(label='目前分頁向左移',command=lambda:self.move_page(-1)); m.add_command(label='目前分頁向右移',command=lambda:self.move_page(1))
        m.add_command(label='刪除目前分頁…',command=self.prompt_delete_page,state='normal' if len(self.cfg['pages'])>1 else 'disabled')
    def page_menu(self,button):
        old=getattr(self,'page_popup',None)
        if old is not None and old.winfo_exists(): old.destroy()
        m=tk.Menu(button,tearoff=False); self.page_popup=m; self.populate_page_menu(m)
        try: m.tk_popup(button.winfo_rootx(),button.winfo_rooty()+button.winfo_height())
        finally: m.grab_release()
    def validate_name(self,name,exclude=None):
        name=name.strip()
        if not name or len(name)>24: raise ValueError('分頁名稱需為 1–24 字')
        if any(p['id']!=exclude and p['name'].casefold()==name.casefold() for p in self.cfg['pages']): raise ValueError('分頁名稱已存在')
        return name
    def create_page(self,name):
        if len(self.cfg['pages'])>=MAX_PAGES: raise ValueError(f'最多 {MAX_PAGES} 個分頁')
        name=self.validate_name(name); pid=uuid.uuid4().hex
        self.cfg['pages'].append({'id':pid,'name':name,'items':[]}); self.switch_page(pid); return pid
    def prompt_new_page(self):
        name=simpledialog.askstring('新增分頁','輸入分頁名稱',parent=self.root)
        if name is not None:
            try: self.create_page(name)
            except ValueError as e: messagebox.showerror('分頁',str(e),parent=self.root)
    def rename_page(self,pid,name):
        page=next(p for p in self.cfg['pages'] if p['id']==pid); page['name']=self.validate_name(name,pid); self.save(); self.render(False)
    def prompt_rename_page(self):
        p=active_page(self.cfg); name=simpledialog.askstring('重新命名','輸入分頁名稱',initialvalue=p['name'],parent=self.root)
        if name is not None:
            try: self.rename_page(p['id'],name)
            except ValueError as e: messagebox.showerror('分頁',str(e),parent=self.root)
    def move_page(self,step):
        pages=self.cfg['pages']; i=pages.index(active_page(self.cfg)); j=i+step
        if 0<=j<len(pages): pages[i],pages[j]=pages[j],pages[i]; self.save(); self.render(False)
    def delete_page(self,pid):
        pages=self.cfg['pages']
        if len(pages)==1: raise ValueError('至少保留一個分頁')
        i=next(i for i,p in enumerate(pages) if p['id']==pid)
        if pid==self.cfg['active_page']:
            target=pages[i-1 if i else 1]['id']; self.switch_page(target)
        pages.pop(i); self.cfg['rotation']=normalize_rotation(self.cfg['rotation'],pages); self.save(); self.render(False); self.reset_rotation()
    def prompt_delete_page(self):
        p=active_page(self.cfg)
        if messagebox.askyesno('刪除分頁',f"刪除「{p['name']}」及其自選清單？其他分頁不受影響。",parent=self.root): self.delete_page(p['id'])
    def switch_page(self,pid):
        if pid==self.cfg['active_page']: self.reset_rotation(); return
        p=next((p for p in self.cfg['pages'] if p['id']==pid),None)
        if p is None: return
        sync_page(self.cfg); self.cfg['active_page']=pid; self.cfg['items']=p['items']; self.cfg['index']=0; self.ticker_offset=0; self.generation+=1; self.last='—'; self.save(); self.render(False); self.refresh(); self.reset_rotation()
    def step_page(self,step):
        pages=self.cfg['pages']; i=pages.index(active_page(self.cfg)); self.switch_page(pages[(i+step)%len(pages)]['id']); return 'break'
    def stop_rotation(self):
        if self.rotation_job is not None:
            self.root.after_cancel(self.rotation_job); self.rotation_job=None
    def reset_rotation(self):
        self.stop_rotation(); self.rotation_due=time.monotonic()+self.cfg['rotation']['interval']
        if self.cfg['rotation']['enabled'] and not self.closing and not self.tray_hidden:
            self.rotation_job=self.root.after(250,self.rotation_tick)
    def rotation_blocked(self):
        # Do not destroy widgets or change selection during an interaction.
        if self.row_drag is not None or self.ticker_dragging or self.alpha_dragging or self.rendering: return True
        if self.root.grab_current() is not None: return True
        def open_popup(w):
            for child in w.winfo_children():
                if isinstance(child,(tk.Toplevel,tk.Menu)):
                    if child.winfo_ismapped(): return True
                elif open_popup(child): return True
            return False
        if open_popup(self.root): return True
        if self.cfg['rotation']['pause_hover'] and self.root.winfo_ismapped():
            x,y=self.root.winfo_pointerxy(); w=self.root.winfo_containing(x,y)
            if w is not None and w.winfo_toplevel()==self.root: return True
        return False
    def rotation_tick(self):
        # A single Tk after callback, independent from quote polling and ticker animation.
        self.rotation_job=None
        if self.closing or self.tray_hidden or not self.cfg['rotation']['enabled']: return
        now=time.monotonic(); interval=self.cfg['rotation']['interval']; target=next_rotation_page(self.cfg)
        if target is None or self.rotation_blocked(): self.rotation_due=now+interval
        elif now>=self.rotation_due and not self.busy:
            self.switch_page(target); return  # switch_page resets the timer
        self.rotation_job=self.root.after(250,self.rotation_tick)
    def toggle_rotation(self):
        self.cfg['rotation']['enabled']=not self.cfg['rotation']['enabled']
        self.save(); self.render(False); self.reset_rotation(); return 'break'
    def rotation_settings(self):
        old=getattr(self,'rotation_window',None)
        if old is not None and old.winfo_exists(): old.lift(); return old
        w=tk.Toplevel(self.root); self.rotation_window=w; w.title('分頁自動輪播'); w.configure(bg=BG); w.transient(self.root); w.attributes('-topmost',self.cfg['top']); w.minsize(345,300)
        r=self.cfg['rotation']; enabled=tk.BooleanVar(value=r['enabled']); interval=tk.StringVar(value=str(r['interval'])); all_pages=tk.BooleanVar(value=r['all_pages']); hover=tk.BooleanVar(value=r['pause_hover']); skip=tk.BooleanVar(value=r['skip_empty'])
        self.label(w,'分頁自動輪播',font=('Microsoft JhengHei UI',12,'bold'),anchor='w').pack(fill='x',padx=12,pady=(10,5))
        ttk.Checkbutton(w,text='啟用自動輪播',variable=enabled).pack(anchor='w',padx=12,pady=4)
        line=tk.Frame(w,bg=BG); line.pack(fill='x',padx=12,pady=4); self.label(line,'輪播間隔（5–60 秒）').pack(side='left'); ttk.Spinbox(line,from_=5,to=60,textvariable=interval,width=6).pack(side='right')
        ttk.Checkbutton(w,text='所有分頁（包含新建立的分頁）',variable=all_pages).pack(anchor='w',padx=12,pady=4)
        frame=ttk.LabelFrame(w,text='指定參與分頁（依分頁列順序）'); frame.pack(fill='both',expand=True,padx=12,pady=5)
        choices={}; checks=[]
        for p in self.cfg['pages']:
            v=tk.BooleanVar(value=r['all_pages'] or p['id'] in r['page_ids']); choices[p['id']]=v
            check=ttk.Checkbutton(frame,text=f"{p['name']}  ({len(p['items'])} 檔)",variable=v); check.pack(anchor='w',padx=8,pady=1); checks.append(check)
        def state(*args):
            for check in checks: check.configure(state='disabled' if all_pages.get() else 'normal')
        all_pages.trace_add('write',state); state()
        ttk.Checkbutton(w,text='滑鼠移入主視窗時暫停輪播',variable=hover).pack(anchor='w',padx=12,pady=3)
        ttk.Checkbutton(w,text='跳過空分頁',variable=skip).pack(anchor='w',padx=12,pady=3)
        self.label(w,'至少兩個符合條件的分頁才會輪播。\n操作選單、拖曳或開啟子視窗時暫停；行情查詢完成才切換。',fg=MUTED,justify='left',wraplength=380,anchor='w').pack(fill='x',padx=12,pady=6)
        bar=tk.Frame(w,bg=BG); bar.pack(fill='x',padx=12,pady=(2,10))
        def apply():
            try:
                seconds=int(interval.get())
                if not 5<=seconds<=60: raise ValueError()
            except ValueError: messagebox.showerror('輪播設定','間隔須為 5–60 秒的整數',parent=w); return
            self.cfg['rotation']=normalize_rotation(dict(enabled=enabled.get(),interval=seconds,all_pages=all_pages.get(),page_ids=[pid for pid,v in choices.items() if v.get()],pause_hover=hover.get(),skip_empty=skip.get()),self.cfg['pages'])
            self.save(); w.destroy(); self.render(False); self.reset_rotation()
        self.button(bar,'取消',w.destroy).pack(side='left'); self.button(bar,'套用並儲存',apply).pack(side='right'); return w
    def has_page_errors(self):
        return any(tuple(i[:2]) in self.errors for i in self.cfg['items'])
    def toggle_top(self):
        self.cfg['top']=not self.cfg['top']; self.render(False); self.save()
    def cycle_mode(self):
        modes=['mini','tiny','full','ticker']; self.set_mode(modes[(modes.index(self.cfg['mode'])+1)%len(modes)])
    def set_mode(self,mode):
        if mode==self.cfg['mode']: return
        self.remember_geometry(); self.cfg['mode']=mode; self.render(); self.save(); self.reset_rotation()
    def next_item(self):
        if self.cfg['items']: self.cfg['index']=(int(self.cfg['index'])+1)%len(self.cfg['items']); self.draw()
    def cancel_row_hover(self):
        if self.row_hover_job is not None:
            self.root.after_cancel(self.row_hover_job); self.row_hover_job=None
    def cancel_row_drag(self):
        self.row_drag=None
    def set_row_hover(self,index):
        self.row_hover=index
        for i,row in enumerate(self.row_widgets):
            hovered=i==index; selected=self.row_drag is not None and i==self.row_drag['source']
            bg='#384859' if selected else ('#323842' if hovered else row['bg'])
            for w in row['widgets']:
                if w.winfo_exists(): w.configure(bg=bg)
            row['delete'].configure(text='×' if hovered and self.row_drag is None else '',cursor='hand2' if hovered and self.row_drag is None else '')
    def schedule_row_hover(self,event=None):
        self.cancel_row_hover(); self.row_hover_job=self.root.after_idle(self.update_row_hover)
    def update_row_hover(self):
        self.row_hover_job=None
        if self.closing or self.row_drag is not None: return
        try: w=self.root.winfo_containing(*self.root.winfo_pointerxy())
        except tk.TclError: return
        self.set_row_hover(next((i for i,row in enumerate(self.row_widgets) if w in row['widgets']),None))
    def remove_item(self,item,page_id=None):
        if page_id is not None and page_id!=self.cfg['active_page']: return False
        items=self.cfg['items']; index=next((i for i,x in enumerate(items) if item_identity(x)==item_identity(item)),None)
        if index is None: return False
        current=items[int(self.cfg['index'])%len(items)]
        items.pop(index); self.cfg['index']=items.index(current) if current in items else min(index,max(0,len(items)-1))
        self.generation+=1; self.ticker_offset=0; self.save(); self.draw(); self.refresh(); return True
    def move_item(self,source,target):
        items=self.cfg['items']
        if not (0<=source<len(items) and 0<=target<len(items)) or source==target: return False
        current=items[int(self.cfg['index'])%len(items)]
        items.insert(target,items.pop(source)); self.cfg['index']=items.index(current)
        self.ticker_offset=0; self.save(); self.draw(); return True
    def row_drag_start(self,event,index):
        if self.row_drag is not None: return 'break'
        self.cancel_row_hover(); self.row_drag={'source':index,'target':index,'page':self.cfg['active_page']}
        self.set_row_hover(index); return 'break'
    def row_drag_motion(self,event):
        drag=self.row_drag; canvas=self.row_canvas
        if drag is None or canvas is None: return 'break'
        y=event.y_root; top=canvas.winfo_rooty(); bottom=top+canvas.winfo_height()
        if y<top+12: canvas.yview_scroll(-1,'units')
        elif y>bottom-12: canvas.yview_scroll(1,'units')
        canvas.update_idletasks()
        # Compare pointer to the displayed row centres, not stale list indices.
        ordered=sorted(range(len(self.row_widgets)),key=lambda i:self.row_widgets[i]['widgets'][0].winfo_rooty())
        target=min(range(len(ordered)),key=lambda j:abs(y-(self.row_widgets[ordered[j]]['widgets'][0].winfo_rooty()+self.row_widgets[ordered[j]]['widgets'][0].winfo_height()/2)))
        if target!=drag['target']:
            drag['target']=target; order=list(range(len(self.row_widgets))); order.insert(target,order.pop(drag['source']))
            for pos,i in enumerate(order,1):
                for w in self.row_widgets[i]['widgets']: w.grid_configure(row=pos)
        return 'break'
    def row_drag_end(self,event):
        drag=self.row_drag
        if drag is None: return 'break'
        self.row_drag_motion(event); self.row_drag=None
        if drag['page']==self.cfg['active_page'] and self.move_item(drag['source'],drag['target']): return 'break'
        self.draw(); return 'break'
    def row_wheel(self,event):
        if self.row_canvas is not None:
            delta=getattr(event,'delta',0); direction=-1 if delta>0 or getattr(event,'num',0)==4 else 1
            self.row_canvas.yview_scroll(direction,'units')
        return 'break'
    def draw(self):
        if self.tray_hidden: return
        if self.cfg['mode']=='ticker':
            self.draw_ticker(); return
        # Polling can finish while the user is dragging. Keep handles alive until release.
        if self.row_drag is not None: return
        self.cancel_row_hover()
        if self.row_canvas is not None and self.row_canvas.winfo_exists() and self.row_scroll_page==self.cfg['active_page']:
            self.row_scroll=self.row_canvas.yview()[0]
        elif self.row_scroll_page!=self.cfg['active_page']: self.row_scroll=0.
        self.row_scroll_page=self.cfg['active_page']; self.row_canvas=None; self.row_widgets=[]; self.row_hover=None
        for w in self.body.winfo_children(): w.destroy()
        mode=self.cfg['mode']; items=self.cfg['items']; tiny=mode=='tiny'; full=mode=='full'
        if not items:
            self.label(self.body,'此分頁尚無商品，按 ＋ 搜尋加入',fg=MUTED).pack(fill='x'); self.status.configure(text='空分頁'); return
        if tiny: items=[items[int(self.cfg['index'])%len(items)]]
        if not tiny:
            canvas=tk.Canvas(self.body,bg=BG,highlightthickness=0,yscrollincrement=18); self.row_canvas=canvas
            hscroll=ttk.Scrollbar(self.body,orient='horizontal',command=canvas.xview)
            scroll=ttk.Scrollbar(self.body,orient='vertical',command=canvas.yview); scroll.pack(side='right',fill='y'); canvas.pack(side='left',fill='both',expand=True); canvas.configure(yscrollcommand=scroll.set,xscrollcommand=hscroll.set)
            area=tk.Frame(canvas,bg=BG); win=canvas.create_window((0,0),window=area,anchor='nw')
            def fit(event=None):
                width=max(1,canvas.winfo_width()); needed=area.winfo_reqwidth()
                canvas.itemconfigure(win,width=max(width,needed)); canvas.configure(scrollregion=canvas.bbox('all'))
                if needed>width and not hscroll.winfo_ismapped(): hscroll.pack(side='bottom',fill='x',before=canvas)
                elif needed<=width and hscroll.winfo_ismapped(): hscroll.pack_forget(); canvas.xview_moveto(0)
            area.bind('<Configure>',fit); canvas.bind('<Configure>',fit)
            columns=self.cfg['columns'][mode][:]; combined=full and 'time' in columns and 'source' in columns
            if combined: columns.remove('source')
            headers=['','商品']+['時間 / 來源' if combined and k=='time' else COLUMN_LABELS[k] for k in columns]+['']
            for col,h in enumerate(headers):
                area.grid_columnconfigure(col,weight=1 if col==1 else 0)
                self.label(area,h,fg=MUTED,anchor='w' if col==1 else 'e',font=('Microsoft JhengHei UI',max(8,self.cfg['font_size']-1))).grid(row=0,column=col,sticky='ew',padx=1,pady=2)
            for w in (canvas,area):
                for event in ('<MouseWheel>','<Button-4>','<Button-5>'): w.bind(event,self.row_wheel)
        else: area=self.body; area.grid_columnconfigure(0,weight=1); columns=self.cfg['columns'][mode]; combined=False
        for n,item in enumerate(items,1):
            k=tuple(item[:2]); q=self.quotes.get(k); err=self.errors.get(k); rowbg=BG if n%2 else PANEL
            pct=q.get('pct') if q else None; c=FG if self.cfg['mono'] or pct is None or pct==0 else (RED if pct>0 else GREEN)
            name=item[2]
            if err: name+=' *' if q else ' !'
            if any(a['status']=='armed' and item_identity(a['item'])==item_identity(item) for a in self.cfg['alerts']): name+=' ◇'
            ts=quote_time(q.get('ts'),full=full) if q else '—'
            qd=q or {}
            fields={'code':item[1],'price':fmt(qd.get('price')),'pct':fmt(pct,True,True),'change':fmt(qd.get('change'),True),'range':fmt(qd.get('high'))+'\n'+fmt(qd.get('low')),'spark':None,'time':ts.replace(' ','\n') if not tiny and not full else ts,'source':qd.get('source','等待資料')+(' / '+err if err else '')}
            if combined: fields['time']=ts+'\n'+fields['source']
            values=[name]+[fields[k] for k in columns]
            fs=self.cfg['font_size']; padding=self.cfg['row_padding']
            widgets=[]
            if not tiny:
                handle=self.label(area,'⋮⋮',bg=rowbg,fg=MUTED,cursor='fleur',width=2,padx=0); handle.grid(row=n,column=0,sticky='nsew'); widgets.append(handle)
                handle.bind('<ButtonPress-1>',lambda e,i=n-1:self.row_drag_start(e,i)); handle.bind('<B1-Motion>',self.row_drag_motion); handle.bind('<ButtonRelease-1>',self.row_drag_end)
            for col,v in enumerate(values):
                if v is None:
                    l=tk.Canvas(area,bg=rowbg,width=self.cfg['spark_width']+(22 if full else 0),height=max(29,fs*3),highlightthickness=0,bd=0)
                    paint_sparkline(l,q,self.cfg['mono']); l.grid(row=n,column=col+1,sticky='nsew',padx=2,pady=max(2,padding))
                    l.bind('<Button-1>',lambda e,i=item:self.details(i)); l.bind('<Button-3>',lambda e,i=item:self.stock_menu(e,i)); widgets.append(l); continue
                field=columns[col-1] if col else 'name'
                l=self.label(area,v,bg=rowbg,fg=c if field in ('price','pct','change') else MUTED if field in ('time','source') else FG,anchor='w' if col==0 else 'e',font=('Microsoft JhengHei UI',max(8,fs-1) if field in ('time','source') else fs),padx=1,wraplength=150 if field=='name' and not tiny else 180 if field=='source' or (combined and field=='time') else 0)
                l.grid(row=n,column=col+(0 if tiny else 1),sticky='nsew',pady=padding)
                l.bind('<Button-1>',lambda e,i=item:self.details(i)); l.bind('<Button-3>',lambda e,i=item:self.stock_menu(e,i)); widgets.append(l)
            if not tiny:
                delete=self.label(area,'',bg=rowbg,fg=FG,width=2,padx=0,font=('Microsoft JhengHei UI',12)); delete.grid(row=n,column=len(headers)-1,sticky='nsew'); widgets.append(delete)
                delete.bind('<Button-1>',lambda e,i=item,pid=self.cfg['active_page'],idx=n-1:self.remove_item(i,pid) if self.row_hover==idx and self.row_drag is None else None)
                self.row_widgets.append({'widgets':widgets,'delete':delete,'bg':rowbg})
                for w in widgets:
                    w.bind('<Enter>',self.schedule_row_hover); w.bind('<Leave>',self.schedule_row_hover)
                    for event in ('<MouseWheel>','<Button-4>','<Button-5>'): w.bind(event,self.row_wheel)
        if tiny: self.button(area,'›',self.next_item).grid(row=1,column=len(columns)+1,padx=2)
        else:
            canvas.update_idletasks(); fit(); canvas.yview_moveto(self.row_scroll); self.schedule_row_hover()
        ok=sum(tuple(x[:2]) in self.quotes and tuple(x[:2]) not in self.errors for x in self.cfg['items'])
        self.status.configure(text=('更新中…' if self.busy else f'{ok}/{len(self.cfg["items"])}  查詢 {getattr(self,"last", "—")}') + ('  ! 有未取得/舊資料' if self.has_page_errors() else ''))
    def stop_ticker(self):
        if self.ticker_job is not None:
            self.root.after_cancel(self.ticker_job); self.ticker_job=None
    def render_ticker(self,resize):
        r=self.root
        # A normal desktop widget, with a visible menu and drag handle.
        width=min(self.cfg['ticker_width'],max(320,r.winfo_screenwidth()))
        height=max(28,round(30*r.tk.call('tk','scaling')/1.333333))
        r.minsize(320,height)
        g=self.cfg['ticker_geometry']; pos=re.search(r'([+-]\d+[+-]\d+)$',g)
        r.geometry(f'{width}x{height}'+(pos.group(1) if pos else ''))
        bar=tk.Frame(r,bg=BG,highlightthickness=1,highlightbackground='#414751'); bar.pack(fill='both',expand=True)
        handle=self.label(bar,'⋮⋮',fg=MUTED,cursor='fleur',padx=4); handle.pack(side='left',fill='y')
        handle.bind('<ButtonPress-1>',self.ticker_drag_start); handle.bind('<B1-Motion>',self.ticker_drag); handle.bind('<ButtonRelease-1>',self.ticker_drag_end)
        menu=self.button(bar,'≡',lambda:self.ticker_menu(menu.winfo_rootx(),menu.winfo_rooty()+menu.winfo_height())); menu.pack(side='right',fill='y')
        pagebtn=self.button(bar,self.page_caption()+' ▾',lambda:self.page_menu(pagebtn)); pagebtn.pack(side='left',fill='y')
        narrow=width<=420
        self.opacity_control(bar,compact=True,narrow=narrow).pack(side='right',padx=(1,3),fill='y')
        self.status=self.label(bar,'',fg=MUTED,font=('Microsoft JhengHei UI',8),padx=5)
        if not narrow: self.status.pack(side='right',fill='y')
        self.ticker_canvas=tk.Canvas(bar,bg=BG,highlightthickness=0,bd=0,takefocus=True); self.ticker_canvas.pack(side='left',fill='both',expand=True)
        self.ticker_canvas.bind('<Configure>',lambda e:self.draw_ticker())
        self.ticker_canvas.bind('<Button-1>',self.ticker_click)
        for w in (bar,handle,menu,self.status,self.ticker_canvas): w.bind('<Button-3>',lambda e:self.ticker_menu(e.x_root,e.y_root))
        self.draw_ticker(); self.ticker_tick_time=time.monotonic(); self.ticker_job=r.after(33,self.ticker_tick)
    def ticker_drag_start(self,e):
        self.ticker_dragging=True; self.drag_origin=(e.x_root,e.y_root,self.root.winfo_x(),self.root.winfo_y())
    def ticker_drag(self,e):
        x,y,wx,wy=self.drag_origin
        self.root.geometry(f'+{wx+e.x_root-x}+{wy+e.y_root-y}'); self.remember_geometry()
    def ticker_drag_end(self,e):
        self.ticker_dragging=False; self.reset_rotation()
    def ticker_menu(self,x,y):
        old=getattr(self,'ticker_popup',None)
        if old is not None and old.winfo_exists(): old.destroy()
        m=tk.Menu(self.root,tearoff=False); self.ticker_popup=m
        m.add_command(label='繼續捲動' if self.ticker_paused else '暫停捲動',command=self.toggle_ticker_pause)
        m.add_command(label='停止分頁輪播' if self.cfg['rotation']['enabled'] else '啟用分頁輪播',command=self.toggle_rotation); m.add_command(label='分頁輪播設定…',command=self.rotation_settings)
        m.add_command(label='立即更新 (F5)',command=self.refresh)
        m.add_command(label='取消置頂' if self.cfg['top'] else '視窗置頂',command=self.toggle_top)
        m.add_separator()
        for label,mode in [('迷你模式','mini'),('單檔模式','tiny'),('詳細模式','full')]: m.add_command(label=label,command=lambda v=mode:self.set_mode(v))
        pages=tk.Menu(m,tearoff=False); self.populate_page_menu(pages); m.add_cascade(label='自選分頁',menu=pages)
        m.add_separator(); m.add_command(label='新增股票 / 搜尋 (Ctrl+F)',command=self.search); m.add_command(label='到價通知',command=self.alert_manager); m.add_command(label='顯示欄位',command=self.display_settings); m.add_command(label='設定',command=self.settings); m.add_command(label='備份 / 維護 / 版本',command=self.maintenance_settings)
        if self.desktop:
            m.add_command(label='Windows 常駐設定',command=self.desktop_settings); m.add_command(label='最小化至系統匣',command=self.hide_to_tray)
        m.add_command(label='結束',command=self.close)
        try: m.tk_popup(x,y)
        finally: m.grab_release()
    def toggle_ticker_pause(self):
        self.ticker_paused=not self.ticker_paused; self.ticker_tick_time=time.monotonic(); self.ticker_status()
    def ticker_status(self):
        if self.cfg['mode']!='ticker' or self.ticker_canvas is None: return
        # Fixed status is query time, never represented as exchange trade time.
        status=('暫停 ' if self.ticker_paused else '')+('更新…' if self.busy else '查 '+getattr(self,'last','—'))
        self.status.configure(text=status+(' !' if self.has_page_errors() else ''))
    def draw_ticker(self):
        from tkinter import font as tkfont
        c=self.ticker_canvas
        if c is None or not c.winfo_exists(): return
        c.delete('all'); f=tkfont.Font(root=self.root,family='Microsoft JhengHei UI',size=9)
        if not self.cfg['items']:
            self.ticker_period=0; c.create_text(6,max(1,c.winfo_height())/2,text='空分頁 · 右鍵新增股票',fill=MUTED,font=f,anchor='w'); self.ticker_status(); return
        # Measure text rather than using fixed character widths (CJK/Latin).
        layout=[]; x=0
        for index,item in enumerate(self.cfg['items']):
            k=tuple(item[:2]); q=self.quotes.get(k); err=self.errors.get(k); pct=q.get('pct') if q else None
            color=FG if self.cfg['mono'] or pct is None or pct==0 else (RED if pct>0 else GREEN)
            suffix=(' *' if q else ' !') if err else ''
            if q and q['source'].startswith('Yahoo'): suffix+=' ~'
            if q and q['source'].endswith('*'): suffix+=' *'
            name=item[2]+suffix+(' ◇' if any(a['status']=='armed' and item_identity(a['item'])==item_identity(item) for a in self.cfg['alerts']) else '')+'  '; fields={'code':item[1],'price':fmt(q['price']) if q else '—','pct':fmt(pct,True,True),'change':fmt(q.get('change'),True) if q else '—','time':quote_time(q.get('ts')) if q else '—'}; value='  '.join(fields[k] for k in self.cfg['columns']['ticker'])
            layout.append((index,x,name,value,color)); x+=f.measure(name)+f.measure(value)+30
        self.ticker_period=max(1,x); self.ticker_offset%=self.ticker_period
        # Draw enough whole cycles to fill the viewport even with only one symbol.
        repeats=math.ceil(max(1,c.winfo_width())/self.ticker_period)+2
        cy=max(1,c.winfo_height())/2
        for rep in range(repeats):
            base=rep*self.ticker_period-self.ticker_offset
            for index,x,name,value,color in layout:
                tag=f'quote_{index}'; px=base+x+6
                c.create_text(px,cy,text=name,fill=FG,font=f,anchor='w',tags=('strip',tag))
                px+=f.measure(name)
                c.create_text(px,cy,text=value,fill=color,font=f,anchor='w',tags=('strip',tag))
                px+=f.measure(value)+12
                c.create_line(px,cy-7,px,cy+7,fill='#414751',tags=('strip',))
        self.ticker_font=f; self.ticker_status()
    def ticker_tick(self):
        self.ticker_job=None
        if self.closing or self.tray_hidden or self.cfg['mode']!='ticker' or self.ticker_canvas is None: return
        now=time.monotonic(); dt=min(.2,max(0,now-self.ticker_tick_time)); self.ticker_tick_time=now
        if not self.ticker_paused and self.ticker_period:
            delta=self.cfg['ticker_speed']*dt; offset=self.ticker_offset+delta
            self.ticker_offset=offset%self.ticker_period
            self.ticker_canvas.move('strip',(-delta if offset<self.ticker_period else self.ticker_period-delta),0)
        self.ticker_job=self.root.after(33,self.ticker_tick)
    def ticker_click(self,e):
        c=self.ticker_canvas
        if c is None: return
        for tag in c.gettags('current'):
            if tag.startswith('quote_'):
                i=int(tag[6:]); self.details(self.cfg['items'][i]); return
    def details(self,item):
        k=tuple(item[:2]); q=self.quotes.get(k); err=self.errors.get(k,''); text=f'{item[0]} {item[1]}\n'
        if q: text+=f"價格：{fmt(q['price'])}\n漲跌：{fmt(q['change'],True)} ({fmt(q['pct'],True,True)})\n行情時間（台灣）：{stamp(q['ts'])}\n來源：{q['source']}\n{q['detail']}\n"
        if q:
            text+=f"最高 / 最低：{fmt(q.get('high'))} / {fmt(q.get('low'))}\n分時：{q.get('series_status','無分時資料')}（{len(q.get('series') or [])} 點）\n"
            if q.get('series'): text+='分時最後 K 線（台灣）：'+stamp(q['series'][-1][0])+'\n'
        if err: text+='查詢狀態：'+err+'\n（保留舊值，不代表即時）'
        messagebox.showinfo(item[2],text,parent=self.root)
    def refresh(self):
        if self.closing: return
        if self.timer: self.root.after_cancel(self.timer); self.timer=None
        if self.busy: self.pending=True; return
        items=self.poll_items(); key=self.key; gen=self.generation
        if not items: self.draw(); self.timer=self.root.after(self.cfg['interval']*1000,self.refresh); return
        self.busy=True; self.draw()
        def worker():
            def one(i):
                try: return tuple(i[:2]),fetch(i,key),None
                except Exception as e:
                    msg=str(e) if isinstance(e,ValueError) else ('HTTP '+str(e.code) if hasattr(e,'code') else '連線或解析失敗')
                    return tuple(i[:2]),None,msg[:70]
            try:
                with ThreadPoolExecutor(max_workers=4) as pool:
                    rows=list(pool.map(one,items))
            except Exception as e:
                LOG.error('Quote batch failed: %s',type(e).__name__)
                rows=[(tuple(i[:2]),None,'背景查詢失敗') for i in items]
            self.messages.put((gen,rows))
        threading.Thread(target=worker,daemon=True).start()
    def drain(self):
        if getattr(self,'drain_job',None) is not None: self.root.after_cancel(self.drain_job); self.drain_job=None
        try:
            while True:
                gen,rows=self.messages.get_nowait(); self.busy=False
                if gen==self.generation:
                    accepted=[]
                    for k,q,e in rows:
                        old=self.quotes.get(k)
                        if q and old and old.get('ts') and (not q.get('ts') or q['ts']<old['ts']):
                            self.errors[k]='來源報價較舊'; continue
                        if q: self.quotes[k]=q; self.errors.pop(k,None); accepted.append((k,q,e))
                        else: self.errors[k]=e
                    self.failed_batches=0 if accepted else min(self.failed_batches+1,5)
                    self.evaluate_alerts(accepted); self.update_alert_list(); self.last=datetime.now(TZ).strftime('%H:%M:%S'); self.draw()
                if self.pending or gen!=self.generation: self.pending=False; self.refresh()
                else: self.timer=self.root.after(max(self.cfg['interval'],min(300,self.cfg['interval']*2**self.failed_batches))*1000,self.refresh)
        except queue.Empty: pass
        if not self.closing: self.drain_job=self.root.after(150,self.drain)
    def add_item(self,item,q=None,page_id=None):
        sync_page(self.cfg); pid=page_id or self.cfg['active_page']; page=next((p for p in self.cfg['pages'] if p['id']==pid),None)
        if page is None: raise ValueError('目標分頁已不存在，請重新選擇')
        items=page['items']
        if any(item_identity(x)==item_identity(item) for x in items): raise ValueError('此商品已在自選清單（目標分頁）')
        if len(items)>=30: raise ValueError('每分頁最多 30 檔')
        page['items']=parse_items('\n'.join('|'.join(i) for i in items+[item]))
        if q: self.quotes[tuple(item[:2])]=q; self.errors.pop(tuple(item[:2]),None)
        if pid==self.cfg['active_page']:
            self.cfg['items']=page['items']; self.generation+=1; self.save(); self.draw(); self.refresh()
        else: self.save()
    def poll_items(self):
        # Active page plus armed alerts (even on another page). Exact aliases share a request.
        items=[x[:] for x in self.cfg['items']]; seen={item_identity(x) for x in items}
        for a in self.cfg['alerts']:
            item=a['item']; ident=item_identity(item)
            if a['status']=='armed' and ident not in seen: items.append(item[:]); seen.add(ident)
        return items
    def add_alert(self,item,direction,target,now=None):
        target=number(target)
        if direction not in ('above','below') or target is None or target<=0: raise ValueError('請輸入大於 0 的有效價格')
        if len(self.cfg['alerts'])>=MAX_ALERTS: raise ValueError('最多 30 筆通知，請先刪除不需要的規則')
        a=dict(id=uuid.uuid4().hex,item=item[:],direction=direction,target=target,created=time.time() if now is None else now,status='armed',fired_at=None,fired_price=None,fired_quote=None,fired_source='')
        self.cfg['alerts'].append(a); self.save(); self.draw(); self.refresh(); return a
    def evaluate_alerts(self,rows,now=None):
        now=time.time() if now is None else now
        quotes={item_identity(k):q for k,q,e in rows if q and not e}; fired=[]
        for a in self.cfg['alerts']:
            q=quotes.get(item_identity(a['item']))
            if alert_matches(a,q,now):
                a.update(status='fired',fired_at=now,fired_price=q['price'],fired_quote=q['ts'],fired_source=q['source']); fired.append(a)
        if fired:
            self.save(); self.notify_alerts(fired); self.update_alert_list()
        return fired
    def notify_alerts(self,alerts):
        # Non-modal in-app notification; no OS notification service or background daemon.
        if self.cfg['alert_sound']: self.root.bell()
        w=tk.Toplevel(self.root); w.title('Mini Market 到價通知'); w.configure(bg=BG); w.attributes('-topmost',self.cfg['top'])
        # A transient of a withdrawn root may be invisible on Windows.
        if not self.tray_hidden: w.transient(self.root)
        self.label(w,'到價通知',font=('Microsoft JhengHei UI',12,'bold')).pack(padx=15,pady=8)
        for a in alerts:
            direction='≥' if a['direction']=='above' else '≤'
            self.label(w,f"{a['item'][2]} ({a['item'][1]})  {direction} {fmt(a['target'])}\n報價 {fmt(a['fired_price'])}  |  {stamp(a['fired_quote'])}\n{a['fired_source']}",justify='left',anchor='w',wraplength=420).pack(fill='x',padx=15,pady=5)
        self.button(w,'關閉',w.destroy).pack(pady=8)
    def stock_menu(self,event,item):
        m=tk.Menu(self.root,tearoff=False); m.add_command(label='新增到價通知…',command=lambda:self.alert_manager(item)); m.add_command(label='詳細行情',command=lambda:self.details(item)); m.add_command(label='顯示欄位…',command=self.display_settings)
        try: m.tk_popup(event.x_root,event.y_root)
        finally: m.grab_release(); m.destroy()
    def update_alert_list(self):
        tree=getattr(self,'alert_tree',None)
        if tree is None or not tree.winfo_exists(): return
        selection=tree.selection(); tree.delete(*tree.get_children())
        for a in self.cfg['alerts']:
            state={'armed':'監控中','paused':'暫停','fired':'已觸發'}[a['status']]
            if a['status']=='armed' and any(item_identity(k)==item_identity(a['item']) for k in self.errors): state='行情異常'
            tree.insert('','end',iid=a['id'],values=(a['item'][2]+' '+a['item'][1],('≥ ' if a['direction']=='above' else '≤ ')+fmt(a['target']),state,fmt(a['fired_price']),stamp(a['fired_quote']) if a['fired_quote'] else '—'))
        if selection and tree.exists(selection[0]): tree.selection_set(selection[0])
    def alert_manager(self,item=None):
        old=getattr(self,'alert_window',None)
        if old is not None and old.winfo_exists(): old.destroy()
        w=tk.Toplevel(self.root); self.alert_window=w; w.title('到價通知'); w.geometry('640x410'); w.minsize(470,330); w.configure(bg=BG); w.transient(self.root); w.attributes('-topmost',self.cfg['top'])
        choices={item_identity(i):i for p in self.cfg['pages'] for i in p['items']}
        if item: choices[item_identity(item)]=item
        options=list(choices.values()); labels=[f'{i[2]} ({i[0]}:{i[1]})' for i in options]
        self.label(w,'一次性條件：新報價達到指定價格後通知；包含其他分頁。',fg=MUTED,anchor='w').pack(fill='x',padx=10,pady=8)
        form=tk.Frame(w,bg=BG); form.pack(fill='x',padx=10)
        combo=ttk.Combobox(form,values=labels,state='readonly',width=25); combo.pack(side='left',fill='x',expand=True)
        if options: combo.current(next((i for i,v in enumerate(options) if item and item_identity(v)==item_identity(item)),0))
        condition=ttk.Combobox(form,values=['大於等於 ≥','小於等於 ≤'],state='readonly',width=12); condition.current(0); condition.pack(side='left',padx=4)
        target=tk.StringVar(); ttk.Entry(form,textvariable=target,width=10).pack(side='left')
        def add():
            try:
                if combo.current()<0: raise ValueError('請先加入自選商品')
                self.add_alert(options[combo.current()],('above','below')[condition.current()],target.get()); target.set(''); self.update_alert_list()
            except ValueError as e: messagebox.showerror('到價通知',str(e),parent=w)
        self.button(form,'新增',add).pack(side='left',padx=4)
        frame=tk.Frame(w,bg=BG); frame.pack(fill='both',expand=True,padx=10,pady=8)
        cols=('item','target','state','price','ts'); tree=ttk.Treeview(frame,columns=cols,show='headings',selectmode='browse'); self.alert_tree=tree
        for col,label,width in zip(cols,['商品','條件','狀態','觸發價','行情時間'],[155,85,70,80,130]): tree.heading(col,text=label); tree.column(col,width=width,minwidth=55)
        scroll=ttk.Scrollbar(frame,command=tree.yview); scroll.pack(side='right',fill='y'); tree.configure(yscrollcommand=scroll.set); tree.pack(fill='both',expand=True)
        bar=tk.Frame(w,bg=BG); bar.pack(fill='x',padx=10)
        def action(kind):
            if not tree.selection(): return
            a=next((a for a in self.cfg['alerts'] if a['id']==tree.selection()[0]),None)
            if not a: return
            if kind=='delete': self.cfg['alerts'].remove(a)
            elif kind=='pause':
                if a['status']=='armed': a['status']='paused'
                else: return
            else: a.update(status='armed',created=time.time(),fired_at=None,fired_price=None,fired_quote=None,fired_source='')
            self.save(); self.update_alert_list(); self.draw(); self.refresh()
        for title,kind in [('暫停','pause'),('重新啟用','arm'),('刪除規則','delete')]: self.button(bar,title,lambda k=kind:action(k)).pack(side='left',padx=3)
        sound=tk.BooleanVar(value=self.cfg['alert_sound'])
        def set_sound(): self.cfg['alert_sound']=sound.get(); self.save()
        ttk.Checkbutton(bar,text='提示音',variable=sound,command=set_sound).pack(side='right')
        self.label(w,'App 必須開啟；只接受建立規則後且 30 分鐘內的報價。移除股票不會移除通知規則。',fg=MUTED,wraplength=580,justify='left').pack(padx=10,pady=9)
        self.update_alert_list(); return w
    def display_settings(self):
        old=getattr(self,'display_window',None)
        if old is not None and old.winfo_exists(): old.lift(); return old
        w=tk.Toplevel(self.root); self.display_window=w; w.title('自訂顯示欄位'); w.geometry('470x430'); w.configure(bg=BG); w.transient(self.root); w.attributes('-topmost',self.cfg['top'])
        self.label(w,'各模式獨立設定（商品名稱固定顯示）',anchor='w').pack(fill='x',padx=10,pady=10)
        grid=tk.Frame(w,bg=BG); grid.pack(fill='x',padx=10); modes=['mini','full','tiny','ticker']; variables={}
        for j,m in enumerate(modes,1): self.label(grid,dict(mini='迷你',full='詳細',tiny='單檔',ticker='跑馬燈')[m]).grid(row=0,column=j,padx=8)
        for i,k in enumerate(COLUMN_ORDER,1):
            self.label(grid,COLUMN_LABELS[k],anchor='w').grid(row=i,column=0,sticky='w',pady=2)
            for j,m in enumerate(modes,1):
                if k not in allowed_columns(m): self.label(grid,'—',fg=MUTED).grid(row=i,column=j); continue
                v=tk.BooleanVar(value=k in self.cfg['columns'][m]); variables[m,k]=v; ttk.Checkbutton(grid,variable=v).grid(row=i,column=j)
        sizes={}
        for k,label,lo,hi in [('font_size','清單字體大小 (8–14 pt)',8,14),('row_padding','列上下留白 (0–8 px)',0,8),('spark_width','迷你走勢寬度 (48–120 px)',48,120)]:
            f=tk.Frame(w,bg=BG); f.pack(fill='x',padx=10,pady=3); self.label(f,label).pack(side='left'); v=tk.StringVar(value=str(self.cfg[k])); sizes[k]=(v,lo,hi); ttk.Spinbox(f,from_=lo,to=hi,textvariable=v,width=7).pack(side='right')
        bar=tk.Frame(w,bg=BG); bar.pack(fill='x',padx=10,pady=9)
        def reset():
            for (m,k),v in variables.items(): v.set(k in DEFAULT_COLUMNS[m])
            for k,(v,_,_) in sizes.items(): v.set(str(DEFAULT[k]))
        def apply():
            try:
                vals={k:int(v.get()) for k,(v,_,_) in sizes.items()}
                if any(not lo<=vals[k]<=hi for k,(_,lo,hi) in sizes.items()): raise ValueError('數值超出範圍')
            except ValueError as e: messagebox.showerror('欄位設定',str(e),parent=w); return
            self.cfg.update(vals); self.cfg['columns']={m:[k for k in allowed_columns(m) if variables[m,k].get()] for m in modes}; self.save(); w.destroy(); self.render(False)
        self.button(bar,'恢復預設',reset).pack(side='left'); self.button(bar,'套用並儲存',apply).pack(side='right'); return w
    def search(self):
        old=getattr(self,'search_window',None)
        if old is not None and old.winfo_exists(): old.lift(); old.focus_set(); return old
        w=SearchWindow(self); self.search_window=w; return w
    def maintenance_settings(self):
        old=getattr(self,'maintenance_window',None)
        if old is not None and old.winfo_exists(): old.lift(); return old
        w=tk.Toplevel(self.root); self.maintenance_window=w; w.title('Mini Market '+maint.VERSION+' — 維護'); w.configure(bg=BG); w.transient(self.root); w.minsize(440,290)
        self.label(w,'設定備份與版本管理',font=('Microsoft JhengHei UI',12,'bold')).pack(pady=10)
        self.label(w,'備份包含自選清單、分頁、顯示與通知設定；不含 API Key 或 Windows 登入啟動登錄。',fg=MUTED,wraplength=400,justify='left').pack(padx=12,pady=5)
        def export():
            name=filedialog.asksaveasfilename(parent=w,initialfile='MiniMarket-settings.json',defaultextension='.json',filetypes=[('JSON','*.json')])
            if not name: return
            try:
                if Path(name).resolve() in (CONFIG.resolve(),CONFIG.with_suffix('.json.bak').resolve()): raise ValueError('請選擇不同的備份檔位置')
                sync_page(self.cfg); maint.atomic_json(name,normalize_config(self.cfg)); messagebox.showinfo('備份','設定已匯出。',parent=w)
            except (OSError,ValueError) as e: messagebox.showerror('匯出失敗',str(e),parent=w)
        def restore():
            name=filedialog.askopenfilename(parent=w,filetypes=[('JSON','*.json *.bak'),('All files','*')])
            if not name: return
            try: cfg=validated_config(maint.read_json(name))
            except (OSError,ValueError,TypeError) as e: messagebox.showerror('匯入失敗',str(e),parent=w); return
            if any(isinstance(child,tk.Toplevel) and child is not w and child.winfo_ismapped() for child in self.root.winfo_children()):
                messagebox.showwarning('匯入設定','請先關閉其他編輯或通知視窗。',parent=w); return
            if not messagebox.askyesno('確認匯入','將取代目前全部自選清單、通知及顯示設定。舊備份內已啟用的通知可能重新觸發。繼續？',parent=w): return
            # Keep current in-memory state even if it was not saved before import.
            try:
                sync_page(self.cfg); maint.atomic_json(CONFIG.with_suffix('.json.preimport'),normalize_config(self.cfg)); save_config(cfg)
            except (OSError,ValueError) as e: messagebox.showerror('匯入失敗',str(e),parent=w); return
            self.cfg=cfg; self.generation+=1; self.quotes={}; self.errors={}; self.ticker_paused=False; self.render(); self.reset_rotation(); self.refresh(); self.update_alert_list(); w.destroy()
        bar=tk.Frame(w,bg=BG); bar.pack(pady=6)
        self.button(bar,'匯出設定',export).pack(side='left',padx=5); self.button(bar,'匯入設定',restore).pack(side='left',padx=5)
        self.label(w,'GitHub Repository（owner/repository）',anchor='w').pack(fill='x',padx=12,pady=(8,2))
        repo=tk.StringVar(value=self.cfg['update_repo']); ttk.Entry(w,textvariable=repo).pack(fill='x',padx=12)
        auto=tk.BooleanVar(value=self.cfg['update_on_start'])
        def save_update_preferences():
            try: name=maint.repo_name(repo.get())
            except ValueError as e: status.configure(text=str(e)); return False
            self.cfg['update_repo']=name; self.cfg['update_on_start']=bool(auto.get()); self.save()
            status.configure(text='更新來源已儲存。'); return not self.save_error
        ttk.Checkbutton(w,text='啟動時自動檢查更新（安裝前仍需確認）',variable=auto).pack(anchor='w',padx=12,pady=4)
        status=self.label(w,'Windows EXE 支援下載、校驗及重新啟動；原始碼模式僅提供 Release 連結。',fg=MUTED,wraplength=400); status.pack(padx=12,pady=8)
        def check():
            if save_update_preferences(): self.check_for_update(self.cfg['update_repo'],parent=w,status=status,button=btn)
        actions=tk.Frame(w,bg=BG); actions.pack(pady=4)
        self.button(actions,'儲存更新設定',save_update_preferences).pack(side='left',padx=4)
        btn=self.button(actions,'檢查更新',check); btn.pack(side='left',padx=4)
        self.label(w,'本機版本 '+maint.VERSION+' | Ctrl+B 開啟維護',fg=MUTED).pack(pady=6)
        return w
    def startup_update(self):
        self.startup_update_job=None
        if self.cfg['update_on_start'] and self.cfg['update_repo']:
            self.check_for_update(self.cfg['update_repo'],quiet=True)
    def check_for_update(self,repo,parent=None,status=None,button=None,quiet=False):
        """All Tk interaction runs on the main thread; network/download on a worker."""
        if self.startup_update_job is not None:
            self.root.after_cancel(self.startup_update_job); self.startup_update_job=None
        def exists(widget):
            return widget is not None and widget.winfo_exists()
        def owner():
            return parent if exists(parent) else self.root
        def report(text):
            if exists(status): status.configure(text=text)
        if self.closing: return
        if self.update_busy:
            report('已有更新工作執行中。'); return
        self.update_busy=True
        if exists(button): button.configure(state='disabled')
        report('查詢 GitHub Release 中…')
        results=queue.Queue()
        def run(action, release_lookup=False):
            def worker():
                try: results.put((action(),None))
                except Exception as e: results.put((None,maint.release_error(e) if release_lookup else type(e).__name__))
            threading.Thread(target=worker,daemon=True).start()
        def finish(text):
            self.update_busy=False; self.update_job=None; report(text)
            if exists(button): button.configure(state='normal')
        def receive(callback):
            self.update_job=None
            if self.closing: return
            try: value,error=results.get_nowait()
            except queue.Empty:
                self.update_job=self.root.after(150,lambda:receive(callback)); return
            callback(value,error)
        def failed(text):
            finish(text)
            if not quiet or exists(parent): messagebox.showerror('版本更新',text,parent=owner())
        def downloaded(value,error):
            if error: failed('下載或校驗失敗（'+error+'），原程式未變更。'); return
            stage,expected=value
            # Do not destroy an active editing/modal window or lose unsaved preferences.
            others=any(isinstance(w,tk.Toplevel) and w is not parent and w.winfo_ismapped() for w in self.root.winfo_children())
            if others or self.root.grab_current() is not None:
                finish('請關閉其他編輯或通知視窗後重新檢查更新。'); return
            self.save()
            if self.save_error: failed('設定儲存失敗，取消更新。'); return
            try: updater.start_helper(stage,Path(sys.executable).resolve(),expected)
            except Exception as e: failed('無法啟動更新工具（'+type(e).__name__+'），原程式未變更。'); return
            finish('更新已交由獨立工具處理。'); self.close()
        def checked(info,error):
            if error:
                failed('查詢失敗：'+error); return
            tag=info['tag']
            if not info['newer']: finish('未發現較新正式版本：'+tag); return
            if self.tray_hidden: self.show_from_tray()
            if not updater.executable_supported() or set(info['assets'])!={updater.EXE,updater.SUM}:
                missing=sorted({updater.EXE,updater.SUM}-set(info['assets']))
                reason=('缺少或不符合規格的附件：'+ '、'.join(missing)) if missing else '目前是原始碼模式或不支援的 EXE。'
                finish('有新版 '+tag+'；'+reason)
                if messagebox.askyesno('版本更新',f'{repo} 有新版 {tag}。\n{reason}\n開啟 GitHub Release？',parent=owner()): webbrowser.open(info['url'])
                return
            if not messagebox.askyesno('版本更新',f'更新來源：{repo}\n目前：{maint.VERSION} → {tag}\n確認信任此 Repository 後，下載並驗證 EXE，完成後自動關閉及重新啟動 App？\n更新期間暫停監控，請先儲存其他編輯內容。',parent=owner()):
                finish('已取消更新：'+tag); return
            report('正在下載與驗證新版 EXE…')
            run(lambda:updater.prepare(info,Path(sys.executable)))
            receive(downloaded)
        run(lambda:updater.release_info(repo,data_request), release_lookup=True); receive(checked)

    def settings(self):
        old=getattr(self,'settings_window',None)
        if old is not None and old.winfo_exists(): old.lift(); return old
        target=active_page(self.cfg); target_id=target['id']; baseline=[i[:] for i in target['items']]
        w=tk.Toplevel(self.root); self.settings_window=w; w.title('Mini Market 設定'); w.geometry('550x650'); w.configure(bg=BG); w.transient(self.root)
        self.label(w,'自選清單：'+target['name']+'（市場|代號|名稱）',anchor='w').pack(fill='x',padx=10,pady=(10,2))
        self.label(w,'TW|2330|台積電   US|NVDA|輝達   FUT|TXF1!|台指期',fg=MUTED,anchor='w').pack(fill='x',padx=10)
        searchbar=tk.Frame(w,bg=BG); searchbar.pack(fill='x',padx=10,pady=2)
        def staged_add(item,q=None):
            raw=t.get('1.0','end').strip(); combined=(raw+'\n' if raw else '')+'|'.join(item); parse_items(combined)
            t.delete('1.0','end'); t.insert('1.0',combined)
        self.button(searchbar,'＋ 搜尋代號或名稱',lambda:SearchWindow(self,staged_add,w)).pack(side='left'); self.button(searchbar,'顯示欄位',self.display_settings).pack(side='right'); self.button(searchbar,'到價通知',self.alert_manager).pack(side='right',padx=3); self.button(searchbar,'輪播',self.rotation_settings).pack(side='right'); self.button(w,'Windows 常駐設定',self.desktop_settings).pack(anchor='e',padx=10,pady=3); self.button(w,'備份 / 維護 / 版本',lambda:(w.destroy(),self.maintenance_settings())).pack(anchor='e',padx=10,pady=3)
        t=tk.Text(w,height=13,bg=PANEL,fg=FG,insertbackground=FG,font=('Microsoft JhengHei UI',10)); t.pack(fill='both',expand=True,padx=10,pady=5); t.insert('1.0','\n'.join('|'.join(i) for i in self.cfg['items']))
        v=tk.StringVar(value=str(self.cfg['interval'])); mono=tk.BooleanVar(value=self.cfg['mono']); key=tk.StringVar(value=self.key)
        def line(label):
            f=tk.Frame(w,bg=BG); f.pack(fill='x',padx=10,pady=3); self.label(f,label).pack(side='left'); return f
        f=line('查詢間隔（15–600 秒）'); ttk.Entry(f,textvariable=v,width=8).pack(side='right')
        self.label(w,'透明度請直接使用主視窗滑桿（即時生效、自動儲存）。',fg=MUTED,anchor='w').pack(fill='x',padx=10,pady=3)
        tw=tk.StringVar(value=str(self.cfg['ticker_width'])); ts=tk.StringVar(value=str(self.cfg['ticker_speed']))
        f=line('跑馬燈寬度（320–2400 px）'); ttk.Entry(f,textvariable=tw,width=8).pack(side='right')
        f=line('跑馬燈速度（15–180 px/秒）'); ttk.Entry(f,textvariable=ts,width=8).pack(side='right')
        f=line('單色顯示'); ttk.Checkbutton(f,variable=mono).pack(side='right')
        f=line('Fugle API Key（僅本次執行）'); ttk.Entry(f,textvariable=key,show='*',width=27).pack(side='right')
        self.label(w,'Fugle 需有行情權限；Yahoo 可能延遲或拒絕請求。',fg=MUTED,anchor='w').pack(fill='x',padx=10,pady=3)
        def apply():
            try:
                items=parse_items(t.get('1.0','end'),allow_empty=True); page=next((p for p in self.cfg['pages'] if p['id']==target_id),None); assert page is not None,'分頁已刪除，請重新開啟設定'; assert page['items']==baseline,'分頁清單已變更，請重新開啟設定'; interval=int(v.get()); assert 15<=interval<=600,'更新間隔須為 15–600 秒'
                width=int(tw.get()); speed=int(ts.get()); assert 320<=width<=2400,'跑馬燈寬度須為 320–2400 px'; assert 15<=speed<=180,'跑馬燈速度須為 15–180 px/秒'
            except Exception as e: messagebox.showerror('設定錯誤',str(e),parent=w); return
            page['items']=items
            if target_id==self.cfg['active_page']: self.cfg['items']=items; self.cfg['index']=0
            self.cfg.update(interval=interval,mono=mono.get(),ticker_width=width,ticker_speed=speed); self.key=key.get().strip(); self.generation+=1; self.quotes={}; self.errors={}; self.save(); w.destroy(); self.render(False); self.refresh()
        self.button(w,'儲存並更新',apply).pack(pady=8); return w

class SearchWindow(tk.Toplevel):
    def __init__(self,app,on_add=None,parent=None):
        super().__init__(parent or app.root); self.app=app; self.on_add=on_add or app.add_item; self.target_id=app.cfg['active_page']; self.target_ids=[]; self.parent=parent; self.rows=[]; self.selected=None; self.preview=None; self.jobs=queue.Queue(); self.search_id=0; self.quote_id=0; self.alive=True
        self.title('搜尋股票'); self.configure(bg=BG); self.geometry('460x550'); self.minsize(390,520); self.transient(parent or app.root); self.attributes('-topmost',app.cfg['top']); self.protocol('WM_DELETE_WINDOW',self.close)
        self.query=tk.StringVar(); f=tk.Frame(self,bg=BG); f.pack(fill='x',padx=10,pady=(10,4))
        self.entry=tk.Entry(f,textvariable=self.query,bg=PANEL,fg=FG,insertbackground=FG,relief='flat',font=('Microsoft JhengHei UI',11)); self.entry.pack(side='left',fill='x',expand=True,ipady=6); self.entry.bind('<Return>',lambda e:self.do_search())
        app.button(f,'搜尋',self.do_search).pack(side='left',padx=4); app.button(f,'↻',self.reload_quote).pack(side='left')
        app.label(self,'輸入代號或名稱，例如 6202、盛群、NVDA、台指期',fg=MUTED,anchor='w',font=('Microsoft JhengHei UI',9)).pack(fill='x',padx=10)
        f=tk.Frame(self,bg=BG); f.pack(fill='both',expand=True,padx=10,pady=5)
        self.listbox=tk.Listbox(f,bg=PANEL,fg=FG,selectbackground='#486989',selectforeground='white',highlightthickness=0,relief='flat',exportselection=False,height=5,font=('Microsoft JhengHei UI',10)); self.listbox.pack(side='left',fill='both',expand=True); sb=ttk.Scrollbar(f,command=self.listbox.yview); sb.pack(side='right',fill='y'); self.listbox.configure(yscrollcommand=sb.set); self.listbox.bind('<<ListboxSelect>>',self.select_row)
        self.status=app.label(self,'請輸入商品代號或名稱',fg=MUTED,anchor='w',wraplength=410,justify='left'); self.status.pack(fill='x',padx=10)
        card=tk.Frame(self,bg=PANEL,highlightthickness=1,highlightbackground='#414751'); card.pack(fill='x',padx=10,pady=7)
        top=tk.Frame(card,bg=PANEL); top.pack(fill='x',padx=10,pady=9)
        left=tk.Frame(top,bg=PANEL); left.pack(side='left',fill='x',expand=True)
        self.name=app.label(left,'選擇商品',bg=PANEL,font=('Microsoft JhengHei UI',12,'bold'),anchor='w',wraplength=240,justify='left'); self.name.pack(fill='x')
        self.symbol=app.label(left,'—',bg=PANEL,fg=MUTED,anchor='w'); self.symbol.pack(fill='x')
        right=tk.Frame(top,bg=PANEL); right.pack(side='right')
        self.price=app.label(right,'—',bg=PANEL,font=('Microsoft JhengHei UI',16,'bold'),anchor='e'); self.price.pack(fill='x'); self.change=app.label(right,'—',bg=PANEL,anchor='e'); self.change.pack(fill='x')
        grid=tk.Frame(card,bg='#414751'); grid.pack(fill='x'); self.cells={}
        for i,(k,title) in enumerate([('previous','昨收'),('high','最高'),('low','最低'),('volume','成交量'),('value','成交值'),('ts','行情時間')]):
            cell=tk.Frame(grid,bg=PANEL); cell.grid(row=i//3,column=i%3,sticky='nsew',padx=(0,1),pady=(1,0)); grid.grid_columnconfigure(i%3,weight=1,uniform='stat')
            app.label(cell,title,bg=PANEL,fg=MUTED,font=('Microsoft JhengHei UI',8)).pack(pady=(6,0)); v=app.label(cell,'—',bg=PANEL,font=('Microsoft JhengHei UI',10,'bold')); v.pack(pady=(1,6)); self.cells[k]=v
        self.spark=tk.Canvas(card,bg=PANEL,width=280,height=44,highlightthickness=0,bd=0); self.spark.pack(pady=(5,0))
        self.spark_status=app.label(card,'分時：—',bg=PANEL,fg=MUTED,font=('Microsoft JhengHei UI',8)); self.spark_status.pack()
        paint_sparkline(self.spark,None)
        self.source=app.label(card,'行情來源：—',bg=PANEL,fg=MUTED,anchor='w',wraplength=410,justify='left'); self.source.pack(fill='x',padx=8,pady=6)
        bottom=tk.Frame(self,bg=BG); bottom.pack(fill='x',padx=10,pady=(0,10)); self.add=app.button(bottom,'＋ 加入自選清單',self.add_selected); self.add.configure(state='disabled',bg='#8fb5df',fg='#172332',padx=12,pady=5); self.add.pack(side='right'); app.button(bottom,'關閉',self.close).pack(side='left')
        if not self.parent:
            self.add.configure(text='＋ 加到分頁')
            self.target_box=ttk.Combobox(bottom,state='readonly',width=13,postcommand=self.update_targets); self.target_box.pack(side='right',padx=5); self.target_box.bind('<<ComboboxSelected>>',self.target_changed); self.update_targets()
        self.entry.focus_set(); self.poll_id=self.after(70,self.poll); self.bind('<Destroy>',self.on_destroy,add='+')
    def update_targets(self):
        pages=self.app.cfg['pages']; self.target_ids=[p['id'] for p in pages]; self.target_box.configure(values=[p['name'] for p in pages])
        if self.target_id not in self.target_ids: self.target_id=self.app.cfg['active_page']
        self.target_box.current(self.target_ids.index(self.target_id))
    def target_changed(self,event=None):
        index=self.target_box.current()
        if index>=0: self.target_id=self.target_ids[index]
        if self.selected: self.add.configure(state='normal')
    def on_destroy(self,event):
        if event.widget==self and self.alive: self.alive=False; self.after_cancel(self.poll_id)
    def close(self):
        self.alive=False; self.after_cancel(self.poll_id); self.destroy()
    def do_search(self):
        query=self.query.get().strip()
        if not query: self.status.configure(text='請輸入代號或名稱'); return
        self.search_id+=1; sid=self.search_id; self.quote_id+=1; self.rows=[]; self.selected=None; self.preview=None; self.listbox.delete(0,'end'); self.paint(None); self.status.configure(text='搜尋中…'); self.add.configure(state='disabled')
        def worker():
            try: rows,warnings=search_symbols(query); self.jobs.put(('search',sid,rows,warnings))
            except Exception: self.jobs.put(('search',sid,[],['搜尋服務異常']))
        threading.Thread(target=worker,daemon=True).start()
    def select_row(self,event=None):
        sel=self.listbox.curselection()
        if not sel or sel[0]>=len(self.rows): return
        self.selected=self.rows[sel[0]]; self.reload_quote()
    def reload_quote(self):
        if not self.selected:
            if self.query.get().strip(): self.do_search()
            return
        self.quote_id+=1; qid=self.quote_id; item=self.selected[:]; key=self.app.key; self.preview=None; self.paint(None); self.source.configure(text='查詢行情中…'); self.add.configure(state='normal')
        def worker():
            try: self.jobs.put(('quote',qid,fetch(item,key),None))
            except Exception as e: self.jobs.put(('quote',qid,None,str(e) if isinstance(e,ValueError) else '連線或解析失敗'))
        threading.Thread(target=worker,daemon=True).start()
    def paint(self,q):
        item=self.selected; self.name.configure(text=item[2] if item else '選擇商品'); self.symbol.configure(text=(item[1]+' · '+{'TW':'台股','US':'美股 / 指數','FUT':'期貨'}[item[0]]) if item else '—'); q=q or {}; pct=q.get('pct'); color=FG if pct is None or pct==0 or self.app.cfg['mono'] else RED if pct>0 else GREEN
        self.price.configure(text=fmt(q.get('price')),fg=FG); self.change.configure(text=fmt(q.get('change'),True)+' ('+fmt(pct,True,True)+')' if q else '—',fg=color)
        for k,v in self.cells.items():
            n=q.get(k); text=stamp(n)[:11] if k=='ts' and n else fmt(n)
            if k=='value' and n is not None: text=f'{n/1e8:.2f} 億' if n>=1e8 else f'{n:,.0f}'
            v.configure(text=text)
        paint_sparkline(self.spark,q,self.app.cfg['mono']); self.spark_status.configure(text='分時：'+q.get('series_status','無分時資料'))
        self.source.configure(text=('行情來源：'+q['source']+' · '+str(q.get('currency',''))+(' / 成交量依 Fugle' if q['source'].startswith('Fugle') else ' / 成交量依來源') if q else '行情來源：—'))
    def poll(self):
        try:
            while True:
                kind,seq,data,extra=self.jobs.get_nowait()
                if kind=='search' and seq==self.search_id:
                    self.rows=data; self.listbox.delete(0,'end')
                    for item in data: self.listbox.insert('end',f'{item[1]}  {item[2]}  [{item[0]}]')
                    self.status.configure(text=(f'找到 {len(data)} 項' if data else '無符合結果')+(' ｜ '+'；'.join(extra) if extra else ''))
                    if data: self.listbox.selection_set(0); self.select_row()
                elif kind=='quote' and seq==self.quote_id:
                    self.preview=data; self.paint(data)
                    if extra: self.source.configure(text='行情未取得：'+extra[:100]+'（仍可加入已識別商品）')
        except queue.Empty: pass
        if self.alive: self.poll_id=self.after(70,self.poll)
    def add_selected(self):
        if not self.selected: return
        try:
            if self.parent: self.on_add(self.selected[:],self.preview)
            else: self.on_add(self.selected[:],self.preview,self.target_id)
        except ValueError as e: self.status.configure(text=str(e)); return
        self.status.configure(text=('已加入設定清單，請儲存設定：' if self.parent else '已加入 '+next(p['name'] for p in self.app.cfg['pages'] if p['id']==self.target_id)+'：')+self.selected[2]); self.add.configure(state='disabled')

def main():
    if '--apply-update' in sys.argv[1:]:
        return updater.helper_main(sys.argv[2:])
    if updater.executable_supported(): updater.cleanup_stages(Path(sys.executable))
    try:
        CONFIG.parent.mkdir(parents=True,exist_ok=True)
        handler=RotatingFileHandler(CONFIG.parent/'minimarket.log',maxBytes=256*1024,backupCount=2,encoding='utf-8'); handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s')); LOG.addHandler(handler); LOG.setLevel(logging.INFO)
    except OSError: pass
    instance=None; desktop=sys.platform=='win32'; startup='--startup' in sys.argv[1:]
    if desktop:
        try:
            instance=win.SingleInstance()
            if not instance.primary:
                if not startup: instance.activate()
                instance.close(); return
        except OSError as exc:
            if instance: instance.close()
            root=tk.Tk(); root.withdraw(); messagebox.showerror('Mini Market',f'無法確認單一執行個體：{exc}',parent=root); root.destroy(); return
    try:
        root=tk.Tk()
        def callback_error(kind,value,tb):
            LOG.error('GUI callback failed: %s',kind.__name__)
        root.report_callback_exception=callback_error
        App(root,desktop=desktop,instance=instance,startup=startup); root.mainloop()
    finally:
        if instance: instance.close()

if __name__=='__main__': sys.exit(main())
