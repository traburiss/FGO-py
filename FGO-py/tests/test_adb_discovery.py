import os,sys,unittest
from unittest import mock
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fgoAndroid

LSOF_OUTPUT='''p101
cMuMuPlayerPro
f12
n*:16928
n127.0.0.1:5037
p102
cSomeOtherProcess
f7
n*:8888
'''

NETSTAT_OUTPUT='''  TCP    127.0.0.1:16384        0.0.0.0:0              LISTENING       2001
  TCP    127.0.0.1:16416        0.0.0.0:0              LISTENING       2002
  TCP    127.0.0.1:5037         0.0.0.0:0              LISTENING       2003
'''

class DiscoveryTest(unittest.TestCase):
    def testParseLsofListen(self):
        self.assertEqual(fgoAndroid.parseLsofListen(LSOF_OUTPUT),{16928,5037})

    def testParseNetstatListen(self):
        self.assertEqual(fgoAndroid.parseNetstatListen(NETSTAT_OUTPUT,{'2001'}),{16384})

    def testMumuEndpointsEnv(self):
        with mock.patch.dict(os.environ,{'FGO_MUMU_ADB':'16928,10.0.0.2:17000'}):
            self.assertEqual(fgoAndroid.mumuEndpoints(),['127.0.0.1:16928','10.0.0.2:17000'])

    def testMumuEndpointsFromProcess(self):
        with mock.patch.object(fgoAndroid,'_listeningPortsOf',return_value={16928}), \
             mock.patch.object(fgoAndroid,'_localIps',return_value=['127.0.0.1','10.0.0.2']), \
             mock.patch.dict(os.environ,{},clear=False):
            os.environ.pop('FGO_MUMU_ADB',None)
            self.assertEqual(fgoAndroid.mumuEndpoints(),['10.0.0.2:16928','127.0.0.1:16928'])

    def testDiscoverMuMuCaches(self):
        class FakeAdb:
            def __init__(self):self.connected=set()
            def devices(self,state=None):
                return[(i,'device')for i in self.connected]
            def cmd(self,cmds,device=False,**kwargs):
                serial=cmds.split()[-1]
                self.connected.add(serial)
                return f'connected to {serial}'
        fake=FakeAdb()
        fgoAndroid._mumuCache.clear()
        with mock.patch.object(fgoAndroid,'ADB',FakeAdb), \
             mock.patch.object(fgoAndroid,'mumuEndpoints',return_value=['127.0.0.1:16928'])as endpoints:
            self.assertEqual(fgoAndroid.discoverMuMu(),['127.0.0.1:16928'])
            self.assertEqual(fgoAndroid.discoverMuMu(),['127.0.0.1:16928'])
            endpoints.assert_called_once()

    def testEnumDevicesDoesNotScan(self):
        class FakeAdb:
            def devices(self,state=None):return[('emulator-5554','device')]
        with mock.patch.object(fgoAndroid,'ADB',FakeAdb), \
             mock.patch.object(fgoAndroid,'discoverMuMu')as discover:
            self.assertEqual(fgoAndroid.Android.enumDevices(),['emulator-5554'])
            discover.assert_not_called()

    def testDiscoverMuMuCachesEmptyResult(self):
        class FakeAdb:
            def devices(self,state=None):return[]
            def cmd(self,cmds,device=False,**kwargs):return''
        fgoAndroid._mumuCache.clear()
        with mock.patch.object(fgoAndroid,'ADB',FakeAdb), \
             mock.patch.object(fgoAndroid,'mumuEndpoints',return_value=[])as endpoints:
            self.assertEqual(fgoAndroid.discoverMuMu(),[])
            self.assertEqual(fgoAndroid.discoverMuMu(),[])
            endpoints.assert_called_once()

    def testEnumDevicesToleratesAdbFailure(self):
        class FakeAdb:
            def devices(self,state=None):raise RuntimeError('adb server died')
        with mock.patch.object(fgoAndroid,'ADB',FakeAdb), \
             mock.patch.object(fgoAndroid,'discoverMuMu')as discover:
            self.assertEqual(fgoAndroid.Android.enumDevices(),[])
            discover.assert_not_called()

if __name__=='__main__':unittest.main()
