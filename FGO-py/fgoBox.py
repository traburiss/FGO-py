import json,os,time
CLASS_NAMES=('身披角色者','伪装者','月之癌','降临者','裁定者','复仇者','狂战士','暗匿者','魔术师','盾兵','剑士','弓兵','枪兵','骑兵','越兽','兽','AlterEgo','他人格','刺客')

def normalizeClassName(text):
    text=text or''
    for name in CLASS_NAMES:
        if name in text:return name
    return text.strip()

BOX_PATH='fgoBox.json'
DEFAULT={'version':1,'updated':0,'servants':[],'craftEssences':[]}

def loadBox(path=BOX_PATH):
    try:
        with open(path,encoding='utf-8')as f:data=json.load(f)
        if not isinstance(data,dict):raise ValueError('box data is not an object')
    except FileNotFoundError:
        return json.loads(json.dumps(DEFAULT))
    except Exception:
        raise
    for key,default in DEFAULT.items():
        if key not in data:data[key]=json.loads(json.dumps(default))
    data.setdefault('servants',[])
    data.setdefault('craftEssences',[])
    return data

def saveBox(box,path=BOX_PATH):
    box['updated']=time.time()
    tmp=path+'.tmp'
    with open(tmp,'w',encoding='utf-8')as f:json.dump(box,f,ensure_ascii=False,indent=2)
    os.replace(tmp,path)

def upsertServant(box,servant):
    name=servant.get('name')or''
    cls=normalizeClassName(servant.get('className')or'')
    sid=servant.get('servantId')
    if cls:servant['className']=cls
    for old in box['servants']:
        if sid is not None and old.get('servantId')==sid:
            old.update({k:v for k,v in servant.items()if v is not None})
            return old
        if sid is None and old.get('servantId')is None and old.get('name')==name and normalizeClassName(old.get('className')or'')==cls:
            old.update({k:v for k,v in servant.items()if v is not None})
            return old
    box['servants'].append(servant)
    return servant

def upsertCE(box,ce):
    name=ce.get('name')or''
    card_key=ce.get('cardKey')
    for old in box['craftEssences']:
        if card_key is not None:
            if old.get('cardKey')==card_key:
                old.update({k:v for k,v in ce.items()if v is not None})
                return old
        elif old.get('cardKey')is None and old.get('name')==name:
            old.update({k:v for k,v in ce.items()if v is not None})
            return old
    box['craftEssences'].append(ce)
    return ce
