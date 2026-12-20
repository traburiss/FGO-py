import time
from fgoLogging import getLogger
logger=getLogger('Notify')
try:
    import requests
except Exception:
    requests=None

def _formatResult(result):
    if not isinstance(result,dict):return[]
    lines=[]
    match result.get('type'):
        case'Main':
            lines.append(f'战斗: {result.get("battle",0)} 场 (失败 {result.get("defeated",0)})')
            lines.append(f'平均: {result.get("turnPerBattle",0):.1f} 回合 / {result.get("timePerBattle",0):.0f}s')
            lines.append(f'总用时: {result.get("time",0):.0f}s')
            if result.get('material'):lines.append('素材: '+', '.join(f'{k}x{v}'for k,v in result['material'].items()))
        case'Battle':
            lines.append(f'回合: {result.get("turn",0)}, 用时: {result.get("time",0):.0f}s')
            if result.get('material'):lines.append('素材: '+', '.join(f'{k}x{v}'for k,v in result['material'].items()))
        case'SummonHistory':
            lines.append(f'抽卡记录: {result.get("value",0)} 条, 文件: {result.get("file")}')
    return lines

def _telegram(param,title,content,proxy=None):
    if requests is None:raise RuntimeError('requests is not installed')
    token=param.get('token')or''
    chat_id=param.get('chat_id')or param.get('chatId')or param.get('user_id')or''
    if not token or not chat_id:raise ValueError('telegram notify needs token and chat_id')
    api=(param.get('api_domain')or'https://api.telegram.org').rstrip('/')
    proxies={'http':proxy,'https':proxy}if proxy else None
    data={'chat_id':chat_id,'text':f'{title}\n{content}','disable_web_page_preview':True}
    if param.get('silent'):data['disable_notification']=True
    try:
        resp=requests.post(f'{api}/bot{token}/sendMessage',data=data,proxies=proxies,timeout=param.get('timeout',10))
    except Exception as e:
        if proxy and str(proxy).startswith('socks')and'Missing dependencies for SOCKS support'in str(e):
            raise RuntimeError('SOCKS proxy needs PySocks, run: pip install PySocks')from e
        raise
    if not resp.ok:raise RuntimeError(f'HTTP {resp.status_code}: {resp.text[:200]}')
    return True

def send(config,title,content):
    results=[]
    for param in config.get('notifyParam')or[]:
        try:
            if not isinstance(param,dict):raise TypeError('notifyParam entries must be objects')
            provider=(param.get('provider')or'telegram').lower()
            proxy=param.get('proxy')or config.get('notifyProxy')or None
            if provider=='telegram':_telegram(param,title,content,proxy)
            else:raise ValueError(f'unsupported notify provider: {provider}')
            logger.info(f'Notify sent via {provider}')
            results.append(True)
        except Exception as e:
            logger.warning(f'Notify failed: {e}')
            results.append(False)
    return results

def notify(config,status,result=None,device=None,force=False,title=None):
    if not force and not config.get('notifyEnable'):return[]
    if not(config.get('notifyParam')or[]):return[]
    if title is None:title='FGO-py ✅ 完成'if status=='Done'else'FGO-py ⚠️ 中止'
    lines=[f'结果: {status}',f'时间: {time.strftime("%Y-%m-%d %H:%M:%S")}']
    if device:lines.append(f'设备: {device}')
    lines+=_formatResult(result)
    return send(config,title,'\n'.join(lines))
