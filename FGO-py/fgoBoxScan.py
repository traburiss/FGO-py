import json,re,time,hashlib
import cv2,numpy as np
import fgoDevice
from fgoDetect import OCR
from fgoBox import loadBox,saveBox,upsertServant,upsertCE,normalizeClassName
import fgoScanStatus
from fgoLogging import getLogger
logger=getLogger('BoxScan')

COLS=((65,205),(200,340),(335,475),(470,610),(605,745),(740,880),(875,1020))
ROWS=((185,220),(327,362),(469,504),(611,646))
TAP_X=(135,270,405,540,675,810,945)
TAP_Y=(258,400,542,684)
SKILL_BAD_CHARS='[]&'
SKILL_BAD_WORDS=('自身','付与','己方','敌方','回合','状态','提升','增加','减少','威力','充能','宝具值','攻击','防御','暴击')

def _clean(text):return''.join(text.split())

class BoxScanner:
    def __init__(self,box=None,path='fgoBox.json',progress=None,stop=None):
        self.device=fgoDevice.device
        self.box=box if box is not None else loadBox(path)
        self.path=path
        self.progress=progress or (lambda msg:None)
        self.stop=stop
    def screenshot(self):return self.device.screenshot()
    def _stopped(self):return self.stop is not None and self.stop.is_set()
    def _key_string(self,key):return hashlib.sha1(repr(key).encode()).hexdigest()
    def _ocr(self,img,rect=None,scale=1.0):
        if rect is not None:img=img[rect[1]:rect[3],rect[0]:rect[2]]
        if scale!=1.0:img=cv2.resize(img,None,fx=scale,fy=scale,interpolation=cv2.INTER_CUBIC)
        result=[]
        for r in OCR.ZHS.detect_and_ocr(img):
            text=_clean(r.text)
            if not text:continue
            try:
                boxes=np.asarray(r.box,dtype=float)/scale
                x=float(boxes[:,0].min())+(rect[0]if rect else 0)
                y=float(boxes[:,1].min())+(rect[1]if rect else 0)
            except Exception:
                x=y=0.0
            result.append((text,x,y,r.score))
        return result
    def _text(self,img,rect=None,scale=1.0):return'|'.join(i[0]for i in self._ocr(img,rect,scale))
    def _read_count(self,img,label):
        for text,x,y,score in self._ocr(img,(0,80,650,150),2.0):
            m=re.search(r'(\d+)\s*/\s*1000',text)
            if m:return int(m.group(1))
        return None
    def is_servant_list(self,img):
        text=self._text(img,(0,0,700,160))
        return'请选择想要强化的从者'in text or('持有从者'in text and'等级顺序'in text)
    def is_ce_list(self,img):
        text=self._text(img,(0,0,750,160))
        return'持有概念礼装'in text
    def is_servant_detail(self,img):
        text=self._text(img,(500,80,1200,180))
        return'能力'in text and('资料'in text or'战斗形象'in text)
    def is_ce_detail(self,img):
        text=self._text(img,(500,80,1200,180))
        return'详细信息'in text
    def _read_level(self,img,x1,x2,y1,y2):
        for dy in(0,-6,6):
            for scale in(4.0,3.0):
                for text,x,y,score in self._ocr(img,(x1,max(0,y1+dy),x2,y2+dy),scale):
                    m=re.search(r'(\d{1,3})\s*/\s*(\d{1,3})',text)
                    if m:
                        level,maxlevel=int(m.group(1)),int(m.group(2))
                    else:
                        # OCR sometimes drops the slash, e.g. 等级9040 -> 9/40
                        digits=re.findall(r'\d+',text)
                        if not digits:continue
                        number=digits[-1]
                        split=None
                        for i in range(1,len(number)):
                            a,b=int(number[:i]),int(number[i:])
                            if b in(20,40,60,80,100,120)and a<=b:
                                split=(a,b);break
                        if split is None:continue
                        level,maxlevel=split
                    if level>maxlevel and maxlevel>0:
                        digits=str(level)
                        if len(digits)>len(str(maxlevel)):
                            level=int(digits[-len(str(maxlevel)):])
                    return level,maxlevel
        return None,None
    def _parse_level(self,text):
        m=re.search(r'(\d{1,3})\s*/\s*(\d{1,3})',text)
        if m:return int(m.group(1)),int(m.group(2))
        digits=re.findall(r'\d+',text)
        if not digits:return None
        number=digits[-1]
        for i in range(1,len(number)):
            a,b=int(number[:i]),int(number[i:])
            if b in(20,40,60,80,100,120)and a<=b:return a,b
        return None
    def _read_level_y(self,img,x1,x2,y1,y2):
        for dy in(0,-6,6):
            for scale in(4.0,3.0):
                for text,x,y,score in self._ocr(img,(x1,max(0,y1+dy),x2,y2+dy),scale):
                    lvl=self._parse_level(text)
                    if lvl is None:continue
                    return lvl[0],lvl[1],y
        return None
    def _read_cards(self,img):
        # 不假设列表刚好对齐到固定行：按列读取实际位置，滚动到任意位置也能扫描
        cards={}
        def add(col,y,level,maxlevel):
            y=round(y)
            for k in cards:
                if k[0]==col and abs(k[1]-y)<25:return
            cards[(col,y)]=(col,y,level,maxlevel)
        for col,(x1,x2)in enumerate(COLS):
            for text,x,y,score in self._ocr(img,(x1,160,x2,720),2.0):
                lvl=self._parse_level(text)
                if lvl is not None:add(col,y,lvl[0],lvl[1])
        # 顶部/边缘卡片在长条 OCR 里偶尔会把 X/5 拆开，补一次固定格子的裁剪识别
        for row,(y1,y2)in enumerate(ROWS):
            for col,(x1,x2)in enumerate(COLS):
                res=self._read_level_y(img,x1,x2,y1,y2)
                if res is not None:add(col,res[2],res[0],res[1])
        # 同一行的 OCR y 会有几像素误差，先按 y 聚成行，再按列从左到右排序
        rows=[]
        for card in sorted(cards.values(),key=lambda v:v[1]):
            if rows and abs(card[1]-rows[-1][0][1])<30:rows[-1].append(card)
            else:rows.append([card])
        return[c for row in rows for c in sorted(row,key=lambda v:v[0])]
    def _card_key(self,img,x,y,kind):
        # y 是等级标签顶部；裁头像上半部（不包含贴边的下半部，底部卡片也能稳定识别）
        crop=img[max(0,y+5):min(img.shape[0],y+65),max(0,x-55):min(img.shape[1],x+55)]
        if crop.size==0:return None
        gray=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
        small=cv2.resize(gray,(16,16),interpolation=cv2.INTER_AREA)
        return (kind,tuple((small>small.mean()).flatten().tolist()))
    def _name_from_top(self,img):
        best=None
        for text,x,y,score in self._ocr(img,(600,0,1280,50),1.0):
            if text in('关闭','越兽')or'关闭'in text:continue
            if len(text)>=2 and(score>0.4):
                if best is None or(len(text),score)>(len(best[0]),best[1]):best=(text,score)
        return best[0]if best else None
    def _wait_detail(self,img,kind):
        for _ in range(8):
            if self._stopped():return None
            if(kind=='servant'and self.is_servant_detail(img))or(kind=='ce'and self.is_ce_detail(img)):return img
            time.sleep(.2)
            img=self.screenshot()
        return None
    def _open_detail(self,x,y,kind):
        self.device.longTouch((x,y),duration=2.0)
        time.sleep(.35)
        img=self._wait_detail(self.screenshot(),kind)
        if img is None:
            logger.warning(f'Detail not opened at x={x} y={y}; top={self._text(self.screenshot(),(0,0,700,160))[:80]}')
            self._recover_list(kind)
        return img
    def _recover_list(self,kind):
        try:
            for _ in range(2):
                img=self.screenshot()
                if(kind=='servant'and self.is_servant_list(img))or(kind=='ce'and self.is_ce_list(img)):return
                self.device.I.keyevent('BACK')
                time.sleep(.6)
        except Exception as e:
            logger.warning(f'Recover list failed: {e}')
    def _close_detail(self):
        self.device.touch((40,40))
        time.sleep(.45)
    def _skill_title(self,text):
        if len(text)<3 or'等级'not in text:return None
        if any(ch in text for ch in SKILL_BAD_CHARS):return None
        if any(word in text for word in SKILL_BAD_WORDS):return None
        m=re.search(r'等级\s*(\d+)',text)
        return int(m.group(1))if m else None
    def _npLevelFromOcr(self,entries,img):
        npLevel=None
        for text,x,y,score in entries:
            if'宝具等级'in text:
                for t2,x2,y2,s2 in entries:
                    m=re.fullmatch(r'([1-5])\s*/\s*5',t2)
                    if m and abs(y2-y)<40:npLevel=int(m.group(1))
                if npLevel is None:
                    # 有些截图里数值很小或被识别成别的字符，单独裁出标签右侧再试一次
                    try:
                        crop=img[max(0,int(y)-35):min(img.shape[0],int(y)+75),max(0,int(x)-20):min(img.shape[1],int(x)+450)]
                        for t2,x2,y2,s2 in self._ocr(crop,None,2.0):
                            m=re.search(r'([1-5])\s*[/／]\s*[1-5]',t2)or re.search(r'([1-5])\s*[/／]?\s*5',t2)
                            if m:npLevel=int(m.group(1));break
                    except Exception as e:
                        logger.debug(f'NP level fallback failed: {e}')
        return npLevel
    def _read_skills(self,img):
        skills=[]
        titles=[]
        npLevel=None
        for step in range(20):
            if self._stopped():break
            entries=self._ocr(img,(500,130,1200,720),1.0)
            got=self._npLevelFromOcr(entries,img)
            if got is not None:npLevel=got
            for text,x,y,score in entries:
                level=self._skill_title(text)
                if level is not None and x>700:
                    titles.append((y,level,text))
            if npLevel is not None and len(skills)>=3:break
            fresh=[i for i in titles if i[2]not in skills]
            for y,level,text in sorted(fresh,key=lambda i:i[0]):
                if text not in skills:skills.append(text)
            if len(skills)>=3:break
            self.device.drag((1000,620),(1000,420),duration=.6)
            time.sleep(.35)
            img=self.screenshot()
        if npLevel is None and len(skills)>=3 and not self._stopped():
            for _ in range(7):
                if self._stopped():break
                self.device.drag((1000,650),(1000,150),duration=.4)
                time.sleep(.15)
            for step in range(30):
                if self._stopped():break
                img=self.screenshot()
                entries=self._ocr(img,(500,130,1200,720),1.0)
                got=self._npLevelFromOcr(entries,img)
                if got is not None:
                    npLevel=got;break
                self.device.drag((1000,200),(1000,400),duration=.6)
                time.sleep(.35)
        levels=[]
        for text in skills[:3]:
            m=re.search(r'等级\s*(\d+)',text)
            levels.append(int(m.group(1))if m else None)
        return levels,skills[:3],npLevel
    def _read_servant_detail(self,img,level,maxlevel):
        name=self._name_from_top(img)
        class_text=normalizeClassName(self._text(img,(1100,40,1280,90)))
        levels,skill_texts,npLevel=self._read_skills(img)
        if npLevel is None:logger.warning(f'NP level not found for {name}')
        data={'name':name,'className':class_text,'level':level,'maxLevel':maxlevel,'skills':levels,'skillTitles':skill_texts,'npLevel':npLevel}
        try:
            from fgoOlga import findServant
            atlas=findServant(data)
            if atlas:
                data['servantId']=atlas.get('id')
                if not data.get('name'):data['name']=atlas.get('name')
        except Exception as e:
            logger.debug(f'Atlas lookup failed: {e}')
        logger.info(f'Servant {data.get("name")} Lv{level} skills{levels} NP{npLevel} id={data.get("servantId")} class={data.get("className")}')
        return data
    def _read_ce_detail(self,img,level,maxlevel):
        name=self._name_from_top(img)
        # level/max level is in the right pane under "等级"
        for text,x,y,score in self._ocr(img,(680,230,1160,340),3.0):
            m=re.search(r'(\d{1,3})\s*/\s*(\d{1,3})',text)
            if m:level,maxlevel=int(m.group(1)),int(m.group(2));break
        cost=None
        cost_entries=self._ocr(img,(980,300,1210,380),3.0)
        for i,(text,x,y,score)in enumerate(cost_entries):
            if'消耗'in text:
                # generally the number is on the same line, to the right
                for t2,x2,y2,s2 in cost_entries:
                    if abs(y2-y)<25 and x2>x+20 and t2.isdigit():
                        cost=int(t2);break
                if cost is None:
                    for t2,x2,y2,s2 in cost_entries:
                        if t2.isdigit()and 10<=int(t2)<40:cost=int(t2);break
        effect_texts=[]
        for text,x,y,score in self._ocr(img,(700,430,1200,719),2.0):
            if any(k in text for k in('付与','效果','提升','增加','回避','无敌','宝具','攻击力','生命值','最大解放')):
                effect_texts.append(text)
        effect='\n'.join(dict.fromkeys(effect_texts))
        data={'name':name,'level':level,'maxLevel':maxlevel,'cost':cost,'effect':effect,'maxLimitBreak':'最大解放'in effect}
        logger.info(f'CE {name} Lv{level}/{maxlevel} cost{cost}')
        return data
    def _scroll_list_down(self):
        # 列表翻页：使用快速滑动，和 FGO-py 其他列表滚动一致；慢速 drag 在选从者列表上可能不触发滚动
        if self._stopped():return
        time.sleep(.3)
        if self._stopped():return
        self.device.swipe((650,600),(650,100))
        time.sleep(1.0)
    def _scroll_list_top(self):
        # 从内容区域拖动（不要用 x=1000，那里是列表右侧滚动条）
        for _ in range(20):
            if self._stopped():return
            self.device.swipe((650,200),(650,650))
            time.sleep(.12)
        time.sleep(.5)
    def scan_servants(self,expected=None,max_pages=80):
        img=self.screenshot()
        if not self.is_servant_list(img):raise RuntimeError('请在模拟器打开“从者强化”的选择从者界面后开始扫描')
        fgoScanStatus.begin('servants',None)
        self._scroll_list_top()
        img=self.screenshot()
        count=self._read_count(img,'持有从者')or expected
        fgoScanStatus.update(0,count)
        self.progress(f'识别到从者数量 {count}')
        seen_keys=set()
        seen_servants=set()
        no_new=0
        for page in range(max_pages):
            img=self.screenshot()
            cards=self._read_cards(img)
            fgoScanStatus.page(page+1)
            logger.info(f'Page {page+1}: {len(cards)} cards, already {len(seen_servants)}/{count}, first={cards[0] if cards else None}')
            new_this=0
            for col,y,level,maxlevel in cards:
                if self._stopped():break
                if count and len(seen_servants)>=count:break
                tap_y=min(705,y+45)
                key=self._card_key(img,TAP_X[col],y,'servant')
                if key is not None and key in seen_keys:continue
                d=self._open_detail(TAP_X[col],tap_y,'servant')
                if d is None:continue
                data=self._read_servant_detail(d,level,maxlevel)
                self._close_detail()
                if self._stopped():break
                name=data.get('name')
                if not name:continue
                ident=data.get('servantId')or key or ('fallback',name,normalizeClassName(data.get('className')),level,tuple(data.get('skills')or[]),data.get('npLevel'))
                if key is not None:seen_keys.add(key)
                if ident not in seen_servants:
                    seen_servants.add(ident);new_this+=1
                upsertServant(self.box,data)
                fgoScanStatus.update(len(seen_servants),count,name=data.get('name'))
                self.progress(f'从者 {len(seen_servants)} / {count}')
                saveBox(self.box,self.path)
            if self._stopped():break
            if count and len(seen_servants)>=count:break
            no_new=no_new+1 if new_this==0 else 0
            if no_new>=2:break
            self._scroll_list_down()
        stopped=self._stopped()
        complete=bool(count)and len(seen_servants)>=count
        fgoScanStatus.end(ok=complete,stopped=stopped,seen=len(seen_servants),total=count)
        logger.info(f'Servant scan finished: {len(seen_servants)} / {count}')
        return self.box
    def scan_ces(self,expected=None,max_pages=80):
        img=self.screenshot()
        if not self.is_ce_list(img):raise RuntimeError('请在模拟器打开“概念礼装强化&进化”的选择礼装界面后开始扫描')
        fgoScanStatus.begin('ces',None)
        self._scroll_list_top()
        img=self.screenshot()
        count=self._read_count(img,'持有概念礼装')or expected
        fgoScanStatus.update(0,count)
        self.progress(f'识别到礼装数量 {count}')
        seen_keys=set()
        no_new=0
        for page in range(max_pages):
            img=self.screenshot()
            cards=self._read_cards(img)
            fgoScanStatus.page(page+1)
            logger.info(f'Page {page+1}: {len(cards)} cards, already {len(seen_keys)}/{count}, first={cards[0] if cards else None}')
            new_this=0
            for col,y,level,maxlevel in cards:
                if self._stopped():break
                if count and len(seen_keys)>=count:break
                tap_y=min(705,y+45)
                key=self._card_key(img,TAP_X[col],y,'ce')
                if key is not None and key in seen_keys:continue
                d=self._open_detail(TAP_X[col],tap_y,'ce')
                if d is None:continue
                data=self._read_ce_detail(d,level,maxlevel)
                self._close_detail()
                if self._stopped():break
                name=data.get('name')
                if not name:continue
                if key is not None:data['cardKey']=self._key_string(key)
                if key is None:key=('fallback',name,level,data.get('effect')or'')
                if key in seen_keys:continue
                seen_keys.add(key)
                new_this+=1
                upsertCE(self.box,data)
                fgoScanStatus.update(len(seen_keys),count,name=data.get('name'))
                self.progress(f'礼装 {len(seen_keys)} / {count}')
                saveBox(self.box,self.path)
            if self._stopped():break
            if count and len(seen_keys)>=count:break
            no_new=no_new+1 if new_this==0 else 0
            if no_new>=2:break
            self._scroll_list_down()
        stopped=self._stopped()
        complete=bool(count)and len(seen_keys)>=count
        fgoScanStatus.end(ok=complete,stopped=stopped,seen=len(seen_keys),total=count)
        logger.info(f'CE scan finished: {len(seen_keys)} / {count}')
        return self.box

def scan_servants(**kwargs):return BoxScanner(**kwargs).scan_servants()
def scan_craft_essences(**kwargs):return BoxScanner(**kwargs).scan_ces()
