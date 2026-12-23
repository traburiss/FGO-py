import os,re,shutil,socket,subprocess,sys,threading,time,cv2,numpy
from airtest.core.android.adb import ADB
from airtest.core.android.android import Android as Airtest
from airtest.core.android.constant import CAP_METHOD
from fgoConst import KEYMAP
from fgoLogging import getLogger
logger=getLogger('Android')

if adb:=shutil.which('adb'):
    logger.warning(f'Using Adb in PATH: {adb}')
    ADB.builtin_adb_path=staticmethod(lambda:adb)
try:logger.info(f'Using Adb: {ADB.get_adb_path()}')
except Exception as e:logger.warning(f'Failed to locate Adb: {e}')

_mumuPattern=re.compile(r'mumu',re.I)
_mumuCache={}

def _localIps():
    ips=['127.0.0.1']
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM)as s:
            s.connect(('10.255.255.255',1))
            ip=s.getsockname()[0]
        if ip and ip not in ips:ips.append(ip)
    except OSError:pass
    return ips

def parseLsofListen(output,pattern=_mumuPattern):
    ports=set()
    command=None
    for line in output.splitlines():
        if line.startswith('c'):command=line[1:]
        elif line.startswith('n') and command and pattern.search(command):
            if m:=re.search(r':(\d+)$',line[1:]):ports.add(int(m.group(1)))
    return ports

def parseNetstatListen(output,pids):
    ports=set()
    for line in output.splitlines():
        parts=line.split()
        if len(parts)>=5 and parts[0].upper()=='TCP' and parts[3].upper()=='LISTENING' and parts[4]in pids:
            if m:=re.search(r':(\d+)$',parts[1]):ports.add(int(m.group(1)))
    return ports

def _listeningPortsOf(processPattern=_mumuPattern):
    ports=set()
    try:
        if sys.platform=='win32':
            output=subprocess.run(['tasklist','/FO','CSV','/NH'],capture_output=True,timeout=5).stdout.decode('gbk','ignore')
            import csv,io
            pids={row[1]for row in csv.reader(io.StringIO(output))if len(row)>1 and processPattern.search(row[0])}
            if not pids:return ports
            output=subprocess.run(['netstat','-ano','-p','tcp'],capture_output=True,timeout=5).stdout.decode('gbk','ignore')
            return parseNetstatListen(output,pids)
        if shutil.which('lsof'):
            output=subprocess.run(['lsof','-nP','-iTCP','-sTCP:LISTEN','-F','pcn','+c','0'],capture_output=True,text=True,timeout=5).stdout
            return parseLsofListen(output,processPattern)
    except Exception as e:logger.debug(f'Enumerate listening ports of emulator failed: {e}')
    return ports

def mumuEndpoints():
    if env:=os.environ.get('FGO_MUMU_ADB',''):
        return[i if ':'in i else f'127.0.0.1:{i}'for i in env.split(',')if i]
    return sorted({f'{host}:{port}'for host in _localIps()for port in _listeningPortsOf()})

def discoverMuMu(ttl=30,refresh=False):
    # Connect every reachable MuMu adb endpoint known to (or found by) us and return those online.
    # Results (including an empty one) are cached since enumDevices is called on every GUI dialog / CLI completion.
    now=time.time()
    if not refresh and _mumuCache.get('done')and now-_mumuCache.get('time',0)<ttl:return list(_mumuCache['value'])
    adb=ADB()
    endpoints=mumuEndpoints()
    serials=[]
    if endpoints:
        from concurrent.futures import ThreadPoolExecutor
        def connect(serial):
            try:return serial,adb.cmd('connect '+serial,device=False,timeout=2)
            except Exception as e:
                logger.debug(f'MuMu connect {serial} failed: {e}')
                return serial,None
        with ThreadPoolExecutor(max_workers=min(8,len(endpoints)))as pool:
            for serial,result in pool.map(connect,endpoints):
                if result:logger.info(f'MuMu connect {serial}: {result.strip()}')
    for _ in range(5 if endpoints else 0):
        try:serials=[i for i,_ in adb.devices('device')if i in endpoints]
        except Exception as e:logger.debug(f'MuMu device refresh failed: {e}')
        if serials:break
        time.sleep(.3)
    _mumuCache.update(time=time.time(),value=tuple(serials),done=True)
    return serials

class Android(Airtest):
    def __init__(self,serial=None,**kwargs):
        self.mutex=threading.Lock()
        if serial is None or serial=='None':
            self.name=None
            return
        try:
            super().__init__(serial,**{'cap_method':CAP_METHOD.JAVACAP,'host':os.environ.get('ADB_SERVER_SOCKET','tcp:localhost:5037').split(":")[1:]}|kwargs)
            self.package=next(i for i in re.findall(r'ACTIVITY ([A-Za-z0-9_.]+)/',self.adb.shell('dumpsys activity top'))[::-1]if(lambda x:x[2]-x[0]>959 and x[3]-x[1]>539)(self.get_render_resolution(True,i)))
            self.adjustOffset()
            self.rotation_watcher.reg_callback(lambda _:self.adjustOffset())
        except Exception as e:
            logger.exception(e)
            self.name=None
        else:self.name=self.serialno
    @property
    def available(self):
        if not self.name:return False
        if self.touch_proxy.server_proc.poll()is None:return True # Only compatible with minitouch & maxtouch
        self.name=None
        return False
    @staticmethod
    def enumDevices():
        try:return[i for i,_ in ADB().devices('device')]
        except Exception as e:
            logger.warning(f'List adb devices failed: {e}')
            return[]
    def adjustOffset(self):
        self.render=[round(i)for i in self.get_render_resolution(True,self.package)]
        self.scale,self.border=(720/self.render[3],(round(self.render[2]-self.render[3]*16/9)>>1,0))if self.render[2]*9>self.render[3]*16 else(1280/self.render[2],(0,round(self.render[3]-self.render[2]*9/16)>>1))
        self.key={c:[round(p[i]/self.scale+self.border[i]+self.render[i])for i in range(2)]for c,p in KEYMAP.items()}
    def touch(self,pos):
        with self.mutex:super().touch([round(pos[i]/self.scale+self.border[i]+self.render[i])for i in range(2)])
    def longTouch(self,pos,duration=1.6):
        p=numpy.array(self._touch_point_by_orientation([pos[i]/self.scale+self.border[i]+self.render[i]for i in range(2)]))
        def send(method,pos):self.touch_proxy.handle(' '.join((method,'0',*map(str,self.touch_proxy.transform_xy(*pos)),'50\nc\n')))
        with self.mutex:
            send('d',p)
            time.sleep(duration)
            self.touch_proxy.handle('u 0\nc\n')
            time.sleep(.05)
    def drag(self,begin,end,duration=.8):
        p1,p2=[numpy.array(self._touch_point_by_orientation([i[j]/self.scale+self.border[j]+self.render[j]for j in range(2)]))for i in(begin,end)]
        delta=p2-p1
        def send(method,pos):self.touch_proxy.handle(' '.join((method,'0',*map(str,self.touch_proxy.transform_xy(*pos)),'50\nc\n')))
        with self.mutex:
            send('d',p1)
            time.sleep(.05)
            steps=max(2,int(duration/.02))
            for i in range(1,steps+1):
                send('m',p1+delta*(i/steps))
                time.sleep(duration/steps)
            time.sleep(.15)
            self.touch_proxy.handle('u 0\nc\n')
            time.sleep(.05)
    def swipe(self,begin,end):
        p1,p2=[numpy.array(self._touch_point_by_orientation([i[j]/self.scale+self.border[j]+self.render[j]for j in range(2)]))for i in(begin,end)]
        vd=p2-p1
        lvd=numpy.linalg.norm(vd)
        vd/=.2*self.scale*lvd
        vx=numpy.array([0.,0.])
        def send(method,pos):self.touch_proxy.handle(' '.join((method,'0',*[str(i)for i in self.touch_proxy.transform_xy(*pos)],'50\nc\n')))
        with self.mutex:
            send('d',p1)
            time.sleep(.01)
            for _ in range(2):
                send('m',p1+vx)
                vx+=vd
                time.sleep(.02)
            vd*=5
            while numpy.linalg.norm(vx)<lvd:
                send('m',p1+vx)
                vx+=vd
                time.sleep(.008)
            send('m',p2)
            time.sleep(.35)
            self.touch_proxy.handle('u 0\nc\n')
            time.sleep(.02)
    def press(self,key):
        with self.mutex:super().touch(self.key[key])
    def pinch(self):
        with self.mutex:super().pinch(percent=.2)
    def screenshot(self):return cv2.resize(super().snapshot()[self.render[1]+self.border[1]:self.render[1]+self.render[3]-self.border[1],self.render[0]+self.border[0]:self.render[0]+self.render[2]-self.border[0]],(1280,720),interpolation=cv2.INTER_CUBIC)
    def invoke169(self):
        x,y=(lambda r:(int(r.group(1)),int(r.group(2))))(re.search(r'(\d+)x(\d+)',self.adb.raw_shell('wm size')))
        if x*16<y*9:self.adb.raw_shell('wm size %dx%d'%(x,x*16//9))
        elif y*16<x*9:self.adb.raw_shell('wm size %dx%d'%(y*16//9,y))
        self.adjustOffset()
    def revoke169(self):self.adb.raw_shell('wm size reset')
