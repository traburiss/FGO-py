import time
from fgoLogging import getLogger
logger=getLogger('Notify')
try:
    import requests
except Exception:
    requests=None

MATERIAL_NAMES={
    'ProofOfHero':'英雄之证','EvilBone':'凶骨','DragonFang':'龙之牙','VoidsDust':'虚影之尘','FoolsChain':'愚者之锁',
    'DeadlyPoisonousNeedle':'万死的毒针','MysticSpinalFluid':'魔术髓液','StakeOfWailingNight':'宵泣之铁桩','MysticGunpowder':'振荡火药','SmallBellOfAbsolution':'赦免的小钟',
    'TwilightCeremonialBlade':'黄昏的仪式剑','UnforgettableAshes':'不忘之灰','ObsidianEdge':'黑曜锐刃','VestigeOfMadness':'疯狂的残渣','SeedOfYggdrassil':'世界树之种',
    'GhostLantern':'鬼魂提灯','OctupletCrystals':'八连双晶','SerpentJewel':'蛇之宝玉','PhoenixFeather':'凤凰羽毛','EternalGear':'无间齿轮',
    'ForbiddenPage':'禁断书页','HomunculusBaby':'人工生命体幼体','MeteorHorseshoe':'陨蹄铁','GreatKnightMedal':'大骑士勋章','ShellOfReminiscence':'追忆的贝壳',
    'RefinedMagatama':'枯淡勾玉','EternalIce':'永远结冰','GiantsRing':'巨人的戒指','AuroraSteel':'极光之钢','SoundlessBell':'闲古铃',
    'ArrowheadOfMalice':'祸罪之箭头','CrownOfSilveryLight':'光银之冠','DivineSpiritron':'神脉灵子','BallOfRainbowThread':'虹之线球','ScalesOfFantasy':'梦幻的鳞粉',
    'Sunscale':'太阳皮','EtherPhotonConverger':'以太收光体','FlowerOfTheEnd':'终之花','ClawOfChaos':'混沌之爪','HeartOfTheForeignGod':'蛮神心脏',
    'DragonsReverseScale':'龙之逆鳞','SpiritRoot':'精灵根','WarhorsesYoungHorn':'战马的幼角','TearstoneOfBlood':'血之泪石','BlackBeastGrease':'黑兽脂',
    'LampOfEvilSealing':'封魔之灯','ScarabOfWisdom':'智慧之圣甲虫像','PrimordialLanugo':'起源的胎毛','CursedBeastGallstone':'咒兽胆石','MysteriousDivineWine':'奇奇神酒',
    'ReactorCoreOfDawn':'晓光炉心','TsukumoMirror':'九十九镜','EggOfTruth':'真理之卵','FragmentOfATwinklingStar':'煌星碎片','FruitOfEternity':'悠久果实',
    'FlamingOniLanternPlant':'鬼炎鬼灯','GoldenCauldron':'黄金釜',
    'GemSaber':'剑之辉石','MagicGemSaber':'剑之魔石','SecretGemSaber':'剑之秘石','PieceSaber':'剑阶银棋','MonumentSaber':'剑阶金像',
    'ExpSaber1':'睿智的种火(剑)','ExpSaber2':'睿智的灯火(剑)','ExpSaber3':'睿智的大火(剑)','ExpSaber4':'睿智的业火(剑)','ExpSaber5':'睿智的猛火(剑)',
    'GemArcher':'弓之辉石','MagicGemArcher':'弓之魔石','SecretGemArcher':'弓之秘石','PieceArcher':'弓阶银棋','MonumentArcher':'弓阶金像',
    'ExpArcher1':'睿智的种火(弓)','ExpArcher2':'睿智的灯火(弓)','ExpArcher3':'睿智的大火(弓)','ExpArcher4':'睿智的业火(弓)','ExpArcher5':'睿智的猛火(弓)',
    'GemLancer':'枪之辉石','MagicGemLancer':'枪之魔石','SecretGemLancer':'枪之秘石','PieceLancer':'枪阶银棋','MonumentLancer':'枪阶金像',
    'ExpLancer1':'睿智的种火(枪)','ExpLancer2':'睿智的灯火(枪)','ExpLancer3':'睿智的大火(枪)','ExpLancer4':'睿智的业火(枪)','ExpLancer5':'睿智的猛火(枪)',
    'GemRider':'骑之辉石','MagicGemRider':'骑之魔石','SecretGemRider':'骑之秘石','PieceRider':'骑阶银棋','MonumentRider':'骑阶金像',
    'ExpRider1':'睿智的种火(骑)','ExpRider2':'睿智的灯火(骑)','ExpRider3':'睿智的大火(骑)','ExpRider4':'睿智的业火(骑)','ExpRider5':'睿智的猛火(骑)',
    'GemCaster':'术之辉石','MagicGemCaster':'术之魔石','SecretGemCaster':'术之秘石','PieceCaster':'术阶银棋','MonumentCaster':'术阶金像',
    'ExpCaster1':'睿智的种火(术)','ExpCaster2':'睿智的灯火(术)','ExpCaster3':'睿智的大火(术)','ExpCaster4':'睿智的业火(术)','ExpCaster5':'睿智的猛火(术)',
    'GemAssassin':'杀之辉石','MagicGemAssassin':'杀之魔石','SecretGemAssassin':'杀之秘石','PieceAssassin':'杀阶银棋','MonumentAssassin':'杀阶金像',
    'ExpAssassin1':'睿智的种火(杀)','ExpAssassin2':'睿智的灯火(杀)','ExpAssassin3':'睿智的大火(杀)','ExpAssassin4':'睿智的业火(杀)','ExpAssassin5':'睿智的猛火(杀)',
    'GemBerserker':'狂之辉石','MagicGemBerserker':'狂之魔石','SecretGemBerserker':'狂之秘石','PieceBerserker':'狂阶银棋','MonumentBerserker':'狂阶金像',
    'ExpBerserker1':'睿智的种火(狂)','ExpBerserker2':'睿智的灯火(狂)','ExpBerserker3':'睿智的大火(狂)','ExpBerserker4':'睿智的业火(狂)','ExpBerserker5':'睿智的猛火(狂)',
    'Exp1':'睿智的种火','Exp2':'睿智的灯火','Exp3':'睿智的大火','Exp4':'睿智的业火','Exp5':'睿智的猛火',
}
def materialName(key):return MATERIAL_NAMES.get(key,key)

def _formatResult(result):
    if not isinstance(result,dict):return[]
    lines=[]
    match result.get('type'):
        case'Main':
            lines.append(f'战斗: {result.get("battle",0)} 场 (失败 {result.get("defeated",0)})')
            lines.append(f'平均: {result.get("turnPerBattle",0):.1f} 回合 / {result.get("timePerBattle",0):.0f}s')
            lines.append(f'总用时: {result.get("time",0):.0f}s')
            if result.get('material'):lines.append('素材: '+', '.join(f'{materialName(k)}x{v}'for k,v in result['material'].items()))
        case'Battle':
            lines.append(f'回合: {result.get("turn",0)}, 用时: {result.get("time",0):.0f}s')
            if result.get('material'):lines.append('素材: '+', '.join(f'{materialName(k)}x{v}'for k,v in result['material'].items()))
        case'SummonHistory':
            lines.append(f'抽卡记录: {result.get("value",0)} 条, 文件: {result.get("file")}')
    return lines

def telegramCall(config,param,method,post=False,timeout=10,**kwargs):
    if requests is None:raise RuntimeError('requests is not installed')
    token=param.get('token')or''
    if not token:raise ValueError('telegram token missing')
    api=(param.get('api_domain')or'https://api.telegram.org').rstrip('/')
    proxy=param.get('proxy')or config.get('notifyProxy')or None
    proxies={'http':proxy,'https':proxy}if proxy else None
    try:
        return(requests.post if post else requests.get)(f'{api}/bot{token}/{method}',proxies=proxies,timeout=timeout,**kwargs)
    except Exception as e:
        if proxy and str(proxy).startswith('socks')and'Missing dependencies for SOCKS support'in str(e):
            raise RuntimeError('SOCKS proxy needs PySocks, run: pip install PySocks')from e
        raise

def _telegram(config,param,title,content):
    chat_id=param.get('chat_id')or param.get('chatId')or param.get('user_id')or''
    if not chat_id:raise ValueError('telegram notify needs chat_id')
    data={'chat_id':chat_id,'text':f'{title}\n{content}'if title else content,'disable_web_page_preview':True}
    if param.get('silent'):data['disable_notification']=True
    resp=telegramCall(config,param,'sendMessage',post=True,timeout=param.get('timeout',10),data=data)
    if not resp.ok:
        message=f'HTTP {resp.status_code}: {resp.text[:200]}'
        if 'chat not found'in resp.text.lower():message+=' (请先给机器人发一条 /start 消息,再用 notify -l 查看 getUpdates 返回的 message.chat.id)'
        raise RuntimeError(message)
    return True

def listChats(config):
    chats={}
    for param in config.get('notifyParam')or[]:
        try:
            if not isinstance(param,dict):continue
            if (param.get('provider')or'telegram').lower()!='telegram':continue
            token=param.get('token')or''
            if not token:continue
            resp=telegramCall(config,param,'getUpdates',timeout=param.get('timeout',10))
            if not resp.ok:raise RuntimeError(f'HTTP {resp.status_code}: {resp.text[:200]}')
            for update in resp.json().get('result',[]):
                for key in('message','edited_message','channel_post','edited_channel_post','my_chat_member'):
                    chat=(update.get(key)or{}).get('chat')
                    if chat and chat.get('id')not in chats:chats[chat.get('id')]=chat
        except Exception as e:
            logger.warning(f'List chats failed: {e}')
    return list(chats.values())

def send(config,title,content):
    results=[]
    for param in config.get('notifyParam')or[]:
        try:
            if not isinstance(param,dict):raise TypeError('notifyParam entries must be objects')
            provider=(param.get('provider')or'telegram').lower()
            if provider=='telegram':_telegram(config,param,title,content)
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
