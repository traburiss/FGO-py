import json,threading,time
from fgoLogging import getLogger
from fgoNotify import telegramCall
from fgoStatus import formatStatus
from fgoScanStatus import formatScanStatus
logger=getLogger('TelegramBot')
_started=set()
_lock=threading.Lock()

def _telegramParams(config):
    return[param for param in config.get('notifyParam')or[]if isinstance(param,dict)and(param.get('provider')or'telegram').lower()=='telegram'and param.get('command')and param.get('token')]

def _chatId(param):
    return param.get('chat_id')or param.get('chatId')or param.get('user_id')

def commandOf(text):
    parts=text.strip().split()
    if not parts:return''
    return parts[0].split('@')[0].lower()

def replyFor(text):
    match commandOf(text):
        case'/status'|'/s':return formatStatus()
        case'/scan'|'/box':return formatScanStatus()
        case'/help'|'/start':return'FGO-py 可用命令:\n/status 查询任务/扫描状态\n/scan 查询编成数据扫描状态\n/help 显示本帮助'
    return None

class Bot(threading.Thread):
    def __init__(self,config,param,chats):
        super().__init__(name='TelegramBot',daemon=True)
        self.config=config
        self.param=param
        self.chats={str(i)for i in chats if i is not None}
        self.offset=None
    def send(self,chat_id,text):
        try:
            resp=telegramCall(self.config,self.param,'sendMessage',post=True,timeout=self.param.get('timeout',10),data={'chat_id':chat_id,'text':text,'disable_web_page_preview':True})
            if not resp.ok:logger.warning(f'Telegram reply failed: HTTP {resp.status_code}: {resp.text[:200]}')
        except Exception as e:logger.warning(f'Telegram reply failed: {e}')
    def process(self,updates):
        for update in updates:
            if self.offset is None or update['update_id']>=self.offset:self.offset=update['update_id']+1
            message=update.get('message')or{}
            chat=str((message.get('chat')or{}).get('id'))
            if chat not in self.chats:continue
            text=message.get('text')or''
            if reply:=replyFor(text):self.send(chat,reply)
    def run(self):
        try:
            resp=telegramCall(self.config,self.param,'getUpdates',timeout=10,params={'timeout':0})
            if resp.ok:
                updates=resp.json().get('result',[])
                if updates:self.offset=max(u['update_id']for u in updates)+1
        except Exception as e:logger.warning(f'Telegram bot start failed: {e}')
        try:
            resp=telegramCall(self.config,self.param,'setMyCommands',post=True,timeout=10,data={'commands':json.dumps([{'command':'status','description':'查询任务/扫描状态'},{'command':'scan','description':'查询编成数据扫描状态'},{'command':'help','description':'显示帮助'},{'command':'start','description':'显示帮助'}])})
            if not resp.ok:logger.warning(f'Telegram setMyCommands failed: HTTP {resp.status_code}: {resp.text[:200]}')
        except Exception as e:logger.warning(f'Telegram setMyCommands failed: {e}')
        backoff=5
        while True:
            try:
                params={'timeout':25,'allowed_updates':json.dumps(['message'])}
                if self.offset is not None:params['offset']=self.offset
                resp=telegramCall(self.config,self.param,'getUpdates',timeout=40,params=params)
                if resp.status_code==401:
                    logger.warning('Telegram bot stopped: invalid token')
                    return
                if resp.status_code==409:
                    logger.warning('Telegram bot conflict: another getUpdates consumer is running')
                    time.sleep(30)
                    continue
                if not resp.ok:
                    logger.warning(f'Telegram bot getUpdates failed: HTTP {resp.status_code}: {resp.text[:200]}')
                    time.sleep(backoff)
                    backoff=min(backoff*2,30)
                    continue
                self.process(resp.json().get('result',[]))
                backoff=5
            except Exception as e:
                logger.warning(f'Telegram bot polling failed: {e}')
                time.sleep(backoff)
                backoff=min(backoff*2,30)

def start(config):
    seen=set()
    for param in _telegramParams(config):
        token=str(param.get('token'))
        with _lock:
            if token in _started:continue
            _started.add(token)
        chats=[_chatId(p)for p in _telegramParams(config)if str(p.get('token'))==token]
        bot=Bot(config,param,chats)
        bot.start()
        logger.info('Telegram bot started')
