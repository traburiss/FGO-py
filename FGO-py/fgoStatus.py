import time,threading
from fgoNotify import materialName
_lock=threading.Lock()
_current=None
_last=None

TASK_NAMES={'Operation':'计划作战','Main':'清空体力','Battle':'战斗'}

def _fmtTime(seconds):
    seconds=max(0,int(seconds))
    return f'{seconds//3600:02}:{seconds%3600//60:02}:{seconds%60:02}'

def begin(obj):
    global _current
    task=getattr(obj,'__name__',None)or type(obj).__name__
    with _lock:_current={'obj':obj,'task':task,'started':time.time()}

def end(status,result=None):
    global _current,_last
    with _lock:
        cur=_current or{}
        _last={'status':status,'result':result,'finished':time.time(),'task':cur.get('task')}
        _current=None

def _scheduleStatus():
    try:
        from fgoSchedule import schedule
        return schedule.status()
    except Exception:
        return{}

def formatStatus():
    with _lock:cur,last=_current,_last
    now=time.time()
    lines=['FGO-py 状态']
    if cur is None:
        lines.append('状态: 空闲')
    else:
        obj=cur.get('obj')
        sched=_scheduleStatus()
        paused=bool(sched.get('paused'))
        lines.append('状态: '+('已暂停'if paused else'运行中'))
        lines.append(f'任务: {TASK_NAMES.get(cur.get("task"),cur.get("task"))} · 已运行 {_fmtTime(now-cur.get("started",now))}')
        if quest:=getattr(obj,'currentQuest',None):
            try:
                from fgoMetadata import questLabel
                label=questLabel(quest)
            except Exception:
                label=None
            text=label or'-'.join(str(i)for i in quest)
            times=getattr(obj,'currentTimes',None)
            if times is not None:text+=(' ×不限'if times==0 else f' ×{times}')
            lines.append(f'当前关卡: {text}')
        if isinstance(obj,list):lines.append(f'队列剩余: {len(obj)} 个关卡')
        if hasattr(obj,'battleCount'):
            total=getattr(obj,'battleTotal',None)
            progress=f'{obj.battleCount}/{total}'if total is not None else f'{obj.battleCount}'
            defeated=getattr(obj,'defeated',0)
            lines.append(f'战斗: {progress}'+(f' (失败 {defeated})'if defeated else''))
            finished=obj.battleCount-defeated
            if finished>0:lines.append(f'平均: {obj.battleTurn/finished:.1f} 回合 / {obj.battleTime/finished:.0f}s')
        elif hasattr(obj,'turn'):
            lines.append(f'战斗回合: {obj.turn}')
            tp=getattr(obj,'turnProc',None)
            if tp is not None and hasattr(tp,'stage')and hasattr(tp,'stageTurn'):lines.append(f'阶段: 第{tp.stage}面 第{tp.stageTurn}回合')
        if material:=getattr(obj,'material',None):
            if isinstance(material,dict)and material:lines.append('素材: '+', '.join(f'{materialName(k)}x{v}'for k,v in material.items()))
    sched=_scheduleStatus()
    if sched:lines.append(f'暂停: {"是"if sched.get("paused")else"否"} · 预约停止: {sched.get("stopLater") or "未设置"}')
    try:
        import fgoDevice
        name=fgoDevice.device.name or'未连接'
        lines.append(f'设备: {name} ({"可用"if fgoDevice.device.available else"不可用"})')
    except Exception:pass
    if last:
        finished=time.strftime('%Y-%m-%d %H:%M:%S',time.localtime(last.get('finished',0)))
        lines.append(f'上次结果: {last.get("status")} ({finished})')
        result=last.get('result')
        if isinstance(result,dict):
            if result.get('type')=='Main':lines.append(f'上次战斗: {result.get("battle",0)} 场 · 用时 {_fmtTime(result.get("time",0))}')
            elif result.get('type')=='Battle':lines.append(f'上次战斗: {result.get("turn",0)} 回合 · 用时 {_fmtTime(result.get("time",0))}')
    try:
        import fgoScanStatus
        lines.append(fgoScanStatus.formatScanStatus())
    except Exception:
        pass
    return'\n'.join(lines)
