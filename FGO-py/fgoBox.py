import json,os,time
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
    for old in box['servants']:
        if old.get('name')==name:
            old.update({k:v for k,v in servant.items()if v is not None})
            return old
    box['servants'].append(servant)
    return servant

def upsertCE(box,ce):
    name=ce.get('name')or''
    for old in box['craftEssences']:
        if old.get('name')==name:
            old.update({k:v for k,v in ce.items()if v is not None})
            return old
    box['craftEssences'].append(ce)
    return ce
