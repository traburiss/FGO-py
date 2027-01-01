import json,re,unicodedata,difflib,os
from functools import lru_cache
import pulp
from fgoLogging import getLogger
logger=getLogger('Olga')

# class affinity (attacker class -> defender class)
# values taken from the standard FGO class chart; Beast uses the Sodom/Draco column.
CLASS_ATK={'saber':1.0,'archer':.95,'lancer':1.05,'rider':1.0,'caster':.9,'assassin':.9,'berserker':1.1,'shielder':1.0,'ruler':1.1,'alterEgo':1.0,'avenger':1.1,'moonCancer':1.0,'foreigner':1.0,'pretender':1.0,'beast':1.0,'unBeastOlgaMarie':1.0}
AFFINITY={
 'saber':{'saber':1,'archer':.5,'lancer':2,'rider':1,'caster':1,'assassin':1,'berserker':2,'shielder':1,'ruler':.5,'alterEgo':1,'avenger':1,'moonCancer':1,'foreigner':1,'pretender':1,'beast':.5},
 'archer':{'saber':2,'archer':1,'lancer':.5,'rider':1,'caster':1,'assassin':1,'berserker':2,'shielder':1,'ruler':.5,'alterEgo':1,'avenger':1,'moonCancer':1,'foreigner':1,'pretender':1,'beast':.5},
 'lancer':{'saber':.5,'archer':2,'lancer':1,'rider':1,'caster':1,'assassin':1,'berserker':2,'shielder':1,'ruler':.5,'alterEgo':1,'avenger':1,'moonCancer':1,'foreigner':1,'pretender':1,'beast':.5},
 'rider':{'saber':1,'archer':1,'lancer':1,'rider':1,'caster':2,'assassin':.5,'berserker':2,'shielder':1,'ruler':.5,'alterEgo':1,'avenger':1,'moonCancer':1,'foreigner':1,'pretender':1,'beast':.5},
 'caster':{'saber':1,'archer':1,'lancer':1,'rider':.5,'caster':1,'assassin':2,'berserker':2,'shielder':1,'ruler':.5,'alterEgo':1,'avenger':1,'moonCancer':1,'foreigner':1,'pretender':1,'beast':.5},
 'assassin':{'saber':1,'archer':1,'lancer':1,'rider':2,'caster':.5,'assassin':1,'berserker':2,'shielder':1,'ruler':.5,'alterEgo':1,'avenger':1,'moonCancer':1,'foreigner':1,'pretender':1,'beast':.5},
 'berserker':{'saber':1.5,'archer':1.5,'lancer':1.5,'rider':1.5,'caster':1.5,'assassin':1.5,'berserker':1.5,'shielder':1,'ruler':1.5,'alterEgo':1.5,'avenger':1.5,'moonCancer':1.5,'foreigner':.5,'pretender':1.5,'beast':.5},
 'shielder':{k:1 for k in ('saber','archer','lancer','rider','caster','assassin','berserker','shielder','ruler','alterEgo','avenger','moonCancer','foreigner','pretender','beast')},
 'ruler':{'saber':1,'archer':1,'lancer':1,'rider':1,'caster':1,'assassin':1,'berserker':2,'shielder':1,'ruler':1,'alterEgo':1,'avenger':.5,'moonCancer':2,'foreigner':1,'pretender':1,'beast':2},
 'alterEgo':{'saber':.5,'archer':.5,'lancer':.5,'rider':1.5,'caster':1.5,'assassin':1.5,'berserker':2,'shielder':1,'ruler':1,'alterEgo':1,'avenger':1,'moonCancer':1,'foreigner':2,'pretender':.5,'beast':2},
 'avenger':{'saber':1,'archer':1,'lancer':1,'rider':1,'caster':1,'assassin':1,'berserker':2,'shielder':1,'ruler':2,'alterEgo':1,'avenger':1,'moonCancer':.5,'foreigner':1,'pretender':1,'beast':2},
 'moonCancer':{'saber':1,'archer':1,'lancer':1,'rider':1,'caster':1,'assassin':1,'berserker':2,'shielder':1,'ruler':.5,'alterEgo':1,'avenger':2,'moonCancer':1,'foreigner':1,'pretender':1,'beast':2},
 'foreigner':{'saber':1,'archer':1,'lancer':1,'rider':1,'caster':1,'assassin':1,'berserker':2,'shielder':1,'ruler':1,'alterEgo':.5,'avenger':1,'moonCancer':1,'foreigner':2,'pretender':2,'beast':2},
 'pretender':{'saber':1.5,'archer':1.5,'lancer':1.5,'rider':.5,'caster':.5,'assassin':.5,'berserker':2,'shielder':1,'ruler':1,'alterEgo':2,'avenger':1,'moonCancer':1,'foreigner':.5,'pretender':1,'beast':2},
 'beast':{'saber':1.5,'archer':1.5,'lancer':1.5,'rider':1.5,'caster':1.5,'assassin':1.5,'berserker':2,'shielder':1,'ruler':.5,'alterEgo':.5,'avenger':.5,'moonCancer':.5,'foreigner':.5,'pretender':.5,'beast':1},
 'unBeastOlgaMarie':{'saber':1,'archer':1,'lancer':1,'rider':1,'caster':1,'assassin':1,'berserker':1,'shielder':1,'ruler':1,'alterEgo':1,'avenger':1,'moonCancer':1.5,'foreigner':1.5,'pretender':1,'beast':1},
}

FIRE_WAVES=[
 {'wave':1,'enemies':[('caster',177175),('avenger',212390),('caster',174003)],'traits':[],'requires':['debuff_clear'],'weight':1.0,'difficulty':2,'note':'需要弱体解除（灼伤）；优先光炮'},
 {'wave':2,'enemies':[('assassin',160042),('berserker',239625),('assassin',163729)],'traits':['earth','demonic'],'requires':[],'weight':1.0,'difficulty':2,'note':'地特攻/魔性特攻有效；建议光炮'},
 {'wave':3,'enemies':[('archer',563305)],'traits':['divine','male'],'requires':[],'weight':1.1,'difficulty':3,'note':'单体宝具；神性/男性特攻有效；建议枪兵'},
 {'wave':4,'enemies':[('saber',305574),('saber',258069)],'traits':[],'requires':[],'weight':1.0,'difficulty':2,'note':'两只 Saber，建议同一回合击破；建议光炮'},
 {'wave':5,'enemies':[('berserker',676273)],'traits':[],'requires':['buff_remove'],'weight':1.1,'difficulty':3,'note':'需要强化解除'},
 {'wave':6,'enemies':[('rider',705024)],'traits':[],'requires':[],'weight':1.0,'difficulty':2,'card':'buster','note':'Buster 单体宝具有效'},
 {'wave':7,'enemies':[('lancer',846787)],'traits':['dragon','supergiant'],'requires':[],'weight':1.2,'difficulty':4,'note':'单体 Saber；龙/超巨大特攻有效'},
 {'wave':8,'enemies':[('caster',564300)],'traits':[],'requires':[],'weight':1.0,'difficulty':2,'note':'单体；骑阶有利'},
 {'wave':9,'enemies':[('foreigner',564003)],'traits':[],'requires':[],'weight':1.2,'difficulty':4,'note':'单体；Foreigner，AlterEgo/越兽有利'},
 {'wave':10,'enemies':[('beast',177576),('beast',213816),('beast',264552),('beast',329784)],'targets':1,'traits':['beast'],'requires':[],'weight':1.8,'difficulty':5,'note':'4 条血槽的 Beast；建议强力单体宝具队伍'},
]

CLASS_CN={'saber':'剑阶','archer':'弓阶','lancer':'枪阶','rider':'骑阶','caster':'术阶','assassin':'暗匿者','berserker':'狂战士','shielder':'盾兵','ruler':'裁定者','alterEgo':'AlterEgo','avenger':'复仇者','moonCancer':'月之癌','foreigner':'降临者','pretender':'伪装者','beast':'兽','unBeastOlgaMarie':'越兽'}

_DATA=None

def _norm(s):
    s=unicodedata.normalize('NFKC',s or '')
    return re.sub(r'[\s·・\-－—–_/／()（）〔〕\[\]【】。、,.!?！？:：;；]+','',s).lower()

def loadData():
    global _DATA
    if _DATA is None:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'fgoGameData.json'),encoding='utf-8')as f:_DATA=json.load(f)
    return _DATA

def _skill_norm(s):return _norm(re.sub(r'等级\s*\d+','',s or ''))

SCAN_CLASS_MAP={
    '剑士':'saber','弓兵':'archer','枪兵':'lancer','骑兵':'rider','魔术师':'caster','暗匿者':'assassin',
    '狂战士':'berserker','盾兵':'shielder','裁定者':'ruler','复仇者':'avenger','月之癌':'moonCancer',
    '降临者':'foreigner','身披角色者':'pretender','伪装者':'pretender','越兽':'unBeastOlgaMarie','兽':'beast',
    '他人格':'alterEgo','AlterEgo':'alterEgo',
}

def _scan_class(text):
    text=text or''
    for cn,en in SCAN_CLASS_MAP.items():
        if cn in text:return en
    return text

def findServant(scan):
    data=loadData()
    sid=scan.get('servantId')
    if sid is not None:
        for atlas in data['servants']:
            if atlas.get('id')==sid:return atlas
    name=_norm(scan.get('name'))
    scanned=[_skill_norm(x)for x in(scan.get('skillTitles')or[])if x]
    cls=_scan_class(scan.get('className'))
    best=None
    for atlas in data['servants']:
        nratio=difflib.SequenceMatcher(None,name,_norm(atlas['name'])).ratio()if name else 0
        hs=0
        if scanned:
            askills=[_skill_norm(s['name'])for s in atlas.get('skills',[])]
            for x in scanned:
                if any(x and(y and(x==y or x in y or y in x or difflib.SequenceMatcher(None,x,y).ratio()>.8))for y in askills):hs+=1
            hs=hs/len(scanned)
        score=nratio*.9+hs*1.7
        if cls and cls==atlas.get('className'):score+=.35
        if name and nratio>.9:score+=2
        if best is None or score>best[0]:best=(score,atlas)
    if best and best[0]>=.75:
        logger.info(f'Match servant {scan.get("name")} -> {best[1]["name"]} ({best[0]:.2f})')
        return best[1]
    logger.warning(f'Unmatched servant {scan.get("name")}')
    return None

def classAffinity(attacker,defender):
    row=AFFINITY.get(attacker)or AFFINITY.get('shielder')or{}
    if defender in row:return row[defender]
    # map special beast classes to the generic beast column
    if defender in('beastI','beastII','beastIIIL','beastIIIR','beastIV','beastVII','beastEresh','uOlgaMarieFlareCollection'):return row.get('beast',1)
    return 1.0

def _allDetails(atlas):
    texts=[s.get('detail','')for s in atlas.get('skills',[])]
    nps=atlas.get('noblePhantasms')or[]
    if nps:texts.append(nps[0].get('detail',''))
    return '\n'.join(texts)

def _npInfo(atlas):
    nps=atlas.get('noblePhantasms')or[]
    if not nps:return{'target':None,'card':None,'name':None}
    np=nps[0]
    flags=np.get('target')or[]
    if 'attackEnemyAll'in flags:target='aoe'
    elif 'attackEnemyOne'in flags:target='st'
    else:target=None
    inds=np.get('individuality')or[]
    card=None
    for x in inds:
        if x=='cardBuster':card='buster'
        elif x=='cardArts':card='arts'
        elif x=='cardQuick':card='quick'
    return{'target':target,'card':card,'name':np.get('name')}

def extractTags(atlas):
    text=_allDetails(atlas)
    tags=set()
    if re.search(r'解除.{0,8}弱化状态|弱化状态.{0,8}解除',text):tags.add('debuff_clear')
    if re.search(r'解除.{0,8}强化状态|强化状态.{0,8}解除',text):tags.add('buff_remove')
    if'宝具值'in text and any(k in text for k in('增加','提升','最大化','充能')):tags.add('np_charge')
    if'宝具威力'in text:tags.add('np_damage_buff')
    if'攻击力提升'in text or'攻击力增加'in text:tags.add('attack_buff')
    if'指令卡性能'in text:tags.add('card_buff')
    if'暴击威力'in text:tags.add('crit_buff')
    if any(k in text for k in('无敌','回避','毅力','防御力')):tags.add('survival')
    if'己方全体'in text:tags.add('support')
    if'特攻'in text:
        for trait,words in(('earth',('地之力',)),('demonic',('魔性',)),('divine',('神性',)),('male',('男性',)),('dragon',('龙',)),('supergiant',('超巨大',)),('beast',('兽',))):
            if any(w in text for w in words):tags.add('anti_'+trait)
    return tags

def buildServant(scan,atlas):
    nps=atlas.get('noblePhantasms')or[]
    np=npInfo=_npInfo(atlas)
    level=scan.get('level')or 1
    atk=atlas.get('atkMax')or 0
    if atlas.get('atkGrowth')and 0<level<=len(atlas['atkGrowth']):atk=atlas['atkGrowth'][level-1]
    skills=scan.get('skills')or[]
    skillavg=sum((x or 0)for x in skills)/len(skills)if skills else 0
    return {
        'name':scan.get('name')or atlas.get('name'),
        'className':atlas.get('className')or'',
        'level':level,'maxLevel':scan.get('maxLevel'),'npLevel':scan.get('npLevel')or 1,
        'skills':skills,'skillAverage':skillavg,'cost':atlas.get('cost')or 0,'atk':atk,
        'npTarget':np.get('target'),'npCard':np.get('card'),'npName':np.get('name'),
        'tags':extractTags(atlas),'scan':scan,'atlas':atlas,
    }

def isServantUsable(svt):
    level=svt.get('level')or 0
    maxlevel=svt.get('maxLevel')or level
    if level<80:return False
    if maxlevel and level<maxlevel-5:return False
    # 技能不设硬门槛，只参与练度优先级；扫描缺失技能也不会阻止计算。
    return True

def servantReadiness(svt):
    level=svt.get('level')or 0
    maxlevel=svt.get('maxLevel')or level
    skills=[x for x in(svt.get('skills')or[])if x is not None]
    npLevel=min(5,max(1,svt.get('npLevel')or 1))
    levelRatio=min(1.0,level/maxlevel)if maxlevel else 0.0
    absoluteLevel=min(1.0,level/100.0)
    skillAvg=sum(skills)/len(skills)/10.0 if skills else 0.0
    skillMin=min(skills)/10.0 if skills else 0.0
    return levelRatio*.15+absoluteLevel*.25+skillAvg*.40+skillMin*.10+(npLevel/5)*.10

def servantStrength(svt):
    atk=svt.get('atk')or 0
    return servantReadiness(svt)*10+min(atk/20000.0,1.5)*.5

def servantWaveFit(svt,wave):
    enemies=wave['enemies'];classes=[c for c,_ in enemies]
    mult=sum(classAffinity(svt['className'],c)for c in classes)/max(1,len(classes))
    mult*=CLASS_ATK.get(svt['className'],1.0)
    target=svt.get('npTarget')
    target_match=1.0 if(target=='aoe'and wave.get('targets',len(classes))>1)or(target=='st'and wave.get('targets',len(classes))==1)else 0.0
    card_match=1.0 if wave.get('card')and svt.get('npCard')==wave['card']else 0.0
    trait_hits=sum(1 for t in wave.get('traits',[])if('anti_'+t)in svt['tags'])
    required_hits=sum(1 for t in wave.get('requires',[])if t in svt['tags'])
    support=sum(1 for t in('np_charge','np_damage_buff','attack_buff','card_buff','crit_buff','support')if t in svt['tags'])
    score=mult*2.0+target_match*1.1+card_match*.5+trait_hits*.8+required_hits*2.4
    return score+support*.08

def servantWaveScore(svt,wave):
    # 强度是主优先级；适性是次级。面越难，强度权重越高。
    difficulty=wave.get('difficulty')or 1
    strength_weight=.4+.4*difficulty
    return servantWaveFit(svt,wave)*wave['weight']+servantStrength(svt)*strength_weight

def roleLabel(svt,wave):
    labels=[]
    if svt.get('npTarget')=='aoe':labels.append('光炮')
    elif svt.get('npTarget')=='st':labels.append('单体')
    else:labels.append('无宝具')
    for t,label in(('debuff_clear','弱化解除'),('buff_remove','强化解除'),('np_charge','充能'),('np_damage_buff','宝具增伤'),('support','辅助')):
        if t in svt['tags']:labels.append(label)
    return'/'.join(labels)

def _ceTags(effect):
    tags=set()
    if'宝具值已达'in effect or'状态开始战斗'in effect:tags.add('starting_np')
    if'宝具威力'in effect:tags.add('np_damage')
    if'力指令卡'in effect:tags.add('buster')
    if'技指令卡'in effect:tags.add('arts')
    if'迅指令卡'in effect:tags.add('quick')
    if'攻击力提升'in effect or'攻击力增加'in effect:tags.add('attack')
    if'暴击威力'in effect:tags.add('crit')
    if'宝具值'in effect and any(k in effect for k in('增加','提升','充能')):tags.add('np_charge')
    if any(k in effect for k in('回避','无敌','毅力','防御力')):tags.add('survival')
    if'己方全体'in effect:tags.add('support')
    return tags

def ceSlotScore(svt,wave,ce):
    tags=_ceTags(ce.get('effect')or'')
    dps=(svt.get('npTarget')=='st'and wave.get('targets',len(wave['enemies']))==1)or(svt.get('npTarget')=='aoe'and wave.get('targets',len(wave['enemies']))>1)
    card=svt.get('npCard')
    cardmatch=1.0 if card and card in tags else 0.0
    if dps:
        score=(1.8 if'starting_np'in tags else 0)+(2.0 if'np_damage'in tags else 0)+(1.0 if'attack'in tags else 0)+cardmatch*1.4+(.4 if'crit'in tags else 0)+(.5 if'np_charge'in tags else 0)+(.3 if'survival'in tags else 0)
        if wave.get('card')and wave['card']in tags:score+=.6
    else:
        score=(1.4 if'np_charge'in tags else 0)+(1.4 if'support'in tags else 0)+(.5 if'survival'in tags else 0)+(.4 if'attack'in tags else 0)+(.3 if'starting_np'in tags else 0)
    return score*wave['weight']

def _ceEffectKey(ce):
    effect=_norm(ce.get('effect')or'')
    effect=re.sub(r'\d+','',effect)
    return re.sub(r'最大[^\]]*$','',effect)

def prepareCEs(box):
    groups=[]
    for ce in box.get('craftEssences',[]):
        name=_norm(ce.get('name')or'')
        if not name:continue
        ceid=ce.get('ceId')
        cost=ce.get('cost')or 0
        effect=_ceEffectKey(ce)
        match=None
        for group in groups:
            if ceid not in(None,''):
                if group.get('ceid')==ceid:match=group;break
            elif group.get('ceid')is None and group['name']==name and group['cost']==cost:
                old=group['effect']
                if old==effect or old.startswith(effect)or effect.startswith(old)or difflib.SequenceMatcher(None,old,effect).ratio()>=.9:
                    match=group;break
        if match is None:
            groups.append({'ceid':ceid,'name':name,'cost':cost,'effect':effect,'best':ce})
            continue
        old=match['best']
        if(bool(ce.get('maxLimitBreak')),ce.get('level')or 0)>(bool(old.get('maxLimitBreak')),old.get('level')or 0):
            match['best']=ce
        if len(effect)>len(match['effect']):match['effect']=effect
    return[group['best']for group in groups]

def assignServants(servants,waves):
    score={(wi,si):servantWaveScore(servants[si],waves[wi])for wi in range(len(waves))for si in range(len(servants))}
    prob=pulp.LpProblem('fire_servants',pulp.LpMaximize)
    x={(wi,si):pulp.LpVariable(f'x_{wi}_{si}',cat='Binary')for wi in range(len(waves))for si in range(len(servants))}
    for wi in range(len(waves)):prob+=pulp.lpSum(x[wi,si]for si in range(len(servants)))==3
    for si in range(len(servants)):prob+=pulp.lpSum(x[wi,si]for wi in range(len(waves)))<=1
    offensive=[si for si in range(len(servants))if servants[si].get('npTarget')in('aoe','st')]
    need_off=min(2,len(offensive)//max(1,len(waves)))
    single=[si for si in range(len(servants))if servants[si].get('npTarget')=='st']
    single_waves=[wi for wi,wave in enumerate(waves)if wave.get('targets',len(wave['enemies']))==1]
    need_single=1 if len(single)>=len(single_waves)else 0
    for wi,wave in enumerate(waves):
        for tag in wave.get('requires',[]):
            eligible=[si for si in range(len(servants))if tag in servants[si]['tags']]
            if eligible:prob+=pulp.lpSum(x[wi,si]for si in eligible)>=1
        if need_off:prob+=pulp.lpSum(x[wi,si]for si in offensive)>=need_off
        if need_single and wi in single_waves:prob+=pulp.lpSum(x[wi,si]for si in single)>=1
    groups={}
    for wi,wave in enumerate(waves):
        groups.setdefault(wave.get('difficulty')or 1,[]).append(wi)
    # 按难度从高到低逐级锁定最优解：第 10 面先选人，然后第 7/9 面，依次到最简单的面。
    for difficulty in sorted(groups,reverse=True):
        expr=pulp.lpSum(score[wi,si]*x[wi,si]for wi in groups[difficulty]for si in range(len(servants)))
        prob.setObjective(expr)
        status=prob.solve(pulp.PULP_CBC_CMD(msg=False))
        if pulp.LpStatus[status]!='Optimal':raise RuntimeError(f'从者整数规划失败（难度 {difficulty}）: {pulp.LpStatus[status]}')
        best=pulp.value(expr)
        logger.info(f'Olga difficulty {difficulty}: {best:.2f}')
        prob+=expr>=best-1e-4
    return[[servants[si]for si in range(len(servants))if pulp.value(x[wi,si])>.5]for wi in range(len(waves))]

def planFire(box,costLimit=111):
    data=loadData()
    servants=[]
    seen_servants=set()
    filtered=0
    for scan in box.get('servants',[]):
        atlas=findServant(scan)
        if not atlas:continue
        sid=atlas.get('id')or atlas.get('collectionNo')
        if sid in seen_servants:
            logger.warning(f'Duplicate servant skipped: {scan.get("name")} -> {atlas.get("name")}')
            continue
        seen_servants.add(sid)
        svt=buildServant(scan,atlas)
        if not isServantUsable(svt):
            filtered+=1
            continue
        servants.append(svt)
    ces=prepareCEs(box)
    if len(servants)<30:raise ValueError(f'可用从者不足 30 个（读到 {len(servants)}，已过滤未达标的 {filtered} 个）')
    if len(ces)<30:raise ValueError(f'可用礼装不足 30 张（读到 {len(ces)}）')
    waves=FIRE_WAVES
    chosen=assignServants(servants,waves)
    # CE assignment
    slots=[]
    for wi,team in enumerate(chosen):
        for svt in team:slots.append((wi,svt))
    prob2=pulp.LpProblem('fire_ce',pulp.LpMaximize)
    y={(k,ci):pulp.LpVariable(f'y_{k}_{ci}',cat='Binary')for k in range(len(slots))for ci in range(len(ces))}
    prob2+=pulp.lpSum(ceSlotScore(slots[k][1],waves[slots[k][0]],ces[ci])*y[k,ci]for k in range(len(slots))for ci in range(len(ces)))
    for k in range(len(slots)):prob2+=pulp.lpSum(y[k,ci]for ci in range(len(ces)))==1
    for ci in range(len(ces)):prob2+=pulp.lpSum(y[k,ci]for k in range(len(slots)))<=1
    for wi in range(len(waves)):
        ks=[k for k in range(len(slots))if slots[k][0]==wi]
        ssum=sum(svt['cost']for svt in chosen[wi])
        prob2+=ssum+pulp.lpSum((ces[ci].get('cost')or 0)*y[k,ci]for k in ks for ci in range(len(ces)))<=costLimit
    status2=prob2.solve(pulp.PULP_CBC_CMD(msg=False))
    if pulp.LpStatus[status2]!='Optimal':raise RuntimeError(f'礼装整数规划失败: {pulp.LpStatus[status2]}（COST 上限 {costLimit}）')
    plan=[]
    for wi,wave in enumerate(waves):
        ks=[k for k in range(len(slots))if slots[k][0]==wi]
        team=[]
        for k in ks:
            svt=slots[k][1]
            ci=max(range(len(ces)),key=lambda ci:pulp.value(y[k,ci]))
            ce=ces[ci]
            team.append({'name':svt['name'],'className':svt['className'],'level':svt['level'],'npLevel':svt['npLevel'],'skills':svt['skills'],'cost':svt['cost'],'role':roleLabel(svt,wave),'ce':ce,'ceCost':ce.get('cost')or 0,'score':servantWaveScore(svt,wave)})
        total=sum(t['cost']+t['ceCost']for t in team)
        notes=[wave.get('note','')]
        for tag,label in(('debuff_clear','弱化解除'),('buff_remove','强化解除')):
            if tag in wave.get('requires',[])and not any(tag in svt['tags']for svt in [slots[k][1]for k in ks]):notes.append(f'⚠ 没有选到{label}')
        plan.append({'wave':wave['wave'],'enemies':wave['enemies'],'team':team,'cost':total,'notes':'；'.join(n for n in notes if n)})
    return{'boss':'fire','costLimit':costLimit,'waves':plan,'filtered':filtered}

def formatPlan(plan):
    lines=[f"火所长 规划（COST上限 {plan['costLimit']}，规则/角色/练度加权 v3，按难度优先分配，非战斗模拟；已过滤未达标从者 {plan.get('filtered',0)} 名）"]
    for w in plan['waves']:
        lines.append(f"\n第{w['wave']}面  队伍COST {w['cost']}")
        lines.append('  '+w['notes'])
        for i,t in enumerate(w['team'],1):
            lines.append(f"  {i}. {t['name']}  {CLASS_CN.get(t['className'],t['className'])} Lv{t['level']} NP{t['npLevel']}  技能{t['skills']}  [{t['role']}]  COST{t['cost']}")
            ce=t['ce']
            lines.append(f"     礼装：{ce.get('name')}  COST{t['ceCost']}{' [最大解放]'if ce.get('maxLimitBreak')else''}")
    return'\n'.join(lines)
