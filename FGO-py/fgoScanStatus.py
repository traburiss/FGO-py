import threading,time
from fgoLogging import getLogger
logger=getLogger('ScanStatus')

_lock=threading.Lock()
_current=None
_last=None
KIND_NAMES={'servants':'从者','ces':'礼装'}

def _fmt(seconds):
    seconds=max(0,int(seconds))
    return f'{seconds//3600:02}:{seconds%3600//60:02}:{seconds%60:02}'

def _cache_summary():
    try:
        from fgoBox import loadBox
        box=loadBox()
        return f'本地缓存: 从者 {len(box.get("servants",[]))} / 礼装 {len(box.get("craftEssences",[]))}'
    except Exception as e:
        return f'本地缓存: 读取失败 ({e})'

def begin(kind,total=None):
    global _current
    with _lock:
        _current={'kind':kind,'started':time.time(),'seen':0,'total':total,'page':None,'name':None,'stopping':False}

def update(seen,total=None,page=None,name=None):
    with _lock:
        if _current is None:return
        _current['seen']=seen
        if total is not None:_current['total']=total
        if page is not None:_current['page']=page
        if name is not None:_current['name']=name

def page(page):
    with _lock:
        if _current is not None:_current['page']=page

def markStopping():
    with _lock:
        if _current is not None:_current['stopping']=True

def end(ok=False,stopped=False,message=None,seen=None,total=None):
    global _current,_last
    with _lock:
        cur=_current or{}
        if seen is not None:cur['seen']=seen
        if total is not None:cur['total']=total
        _last={
            'kind':cur.get('kind'),'ok':bool(ok),'stopped':bool(stopped),'message':message,
            'seen':cur.get('seen',0),'total':cur.get('total'),'started':cur.get('started'),
            'finished':time.time(),
        }
        _current=None

def fail(message):
    end(ok=False,message=str(message))

def formatScanStatus():
    with _lock:cur,last=_current,_last
    lines=['编成数据扫描']
    if cur is not None:
        stopping=bool(cur.get('stopping'))
        lines.append('状态: 扫描中'+('（正在停止）'if stopping else''))
        lines.append('类型: '+KIND_NAMES.get(cur.get('kind'),str(cur.get('kind'))))
        total=cur.get('total')
        lines.append(f'进度: {cur.get("seen",0)} / {total if total is not None else "?"}')
        if cur.get('page')is not None:lines.append(f'当前页: {cur.get("page")}')
        if cur.get('name'):lines.append(f'当前对象: {cur.get("name")}')
        lines.append(f'已运行: {_fmt(time.time()-cur.get("started",time.time()))}')
    elif last is not None:
        ok=last.get('ok');stopped=last.get('stopped')
        state='已完成'if ok and not stopped else('已停止'if stopped else('失败'if last.get('message')else'未完成'))
        lines.append(f'状态: {state}')
        kind=last.get('kind')
        if kind:lines.append('类型: '+KIND_NAMES.get(kind,str(kind)))
        total=last.get('total')
        lines.append(f'结果: {last.get("seen",0)} / {total if total is not None else "?"}')
        started=last.get('started')
        if started:lines.append(f'用时: {_fmt(last.get("finished",time.time())-started)}')
        if last.get('message') and not ok:lines.append(f'信息: {last.get("message")}')
        if last.get('finished'):lines.append('结束时间: '+time.strftime('%Y-%m-%d %H:%M:%S',time.localtime(last['finished'])))
    else:
        lines.append('状态: 未开始')
    lines.append(_cache_summary())
    return'\n'.join(lines)
