import os,sys,unittest
from unittest import mock
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fgoNotify

class FakeResponse:
    def __init__(self,ok=True,status_code=200,text='ok'):self.ok=ok;self.status_code=status_code;self.text=text

class NotifyTest(unittest.TestCase):
    def makeConfig(self,**kwargs):
        cfg={'notifyEnable':True,'notifyProxy':'','notifyParam':[{'provider':'telegram','token':'TOKEN','chat_id':'CHAT','proxy':'http://127.0.0.1:7890'}]}
        cfg.update(kwargs)
        return cfg

    def testTelegramNotify(self):
        calls=[]
        fake=mock.Mock()
        def post(url,**kw):
            calls.append((url,kw))
            return FakeResponse()
        fake.post.side_effect=post
        cfg=self.makeConfig()
        result={'type':'Main','battle':2,'defeated':0,'turnPerBattle':3.5,'timePerBattle':12.0,'time':24.0,'material':{'EvilBone':3}}
        with mock.patch.object(fgoNotify,'requests',fake):
            self.assertEqual(fgoNotify.notify(cfg,'Done',result,'emulator-5554'),[True])
        url,kw=calls[0]
        self.assertEqual(url,'https://api.telegram.org/botTOKEN/sendMessage')
        self.assertEqual(kw['data']['chat_id'],'CHAT')
        self.assertIn('FGO-py ✅ 完成',kw['data']['text'])
        self.assertIn('结果: Done',kw['data']['text'])
        self.assertIn('凶骨x3',kw['data']['text'])
        self.assertEqual(kw['proxies'],{'http':'http://127.0.0.1:7890','https':'http://127.0.0.1:7890'})

    def testGlobalProxyAndCustomDomain(self):
        calls=[]
        fake=mock.Mock()
        fake.post.side_effect=lambda url,**kw:(calls.append((url,kw))or FakeResponse())
        cfg=self.makeConfig(notifyProxy='socks5://127.0.0.1:1080',notifyParam=[{'provider':'telegram','token':'T','chat_id':'C','api_domain':'https://example.test/'}])
        with mock.patch.object(fgoNotify,'requests',fake):
            self.assertEqual(fgoNotify.notify(cfg,'Script Stopped: Ap Empty'),[True])
        url,kw=calls[0]
        self.assertEqual(url,'https://example.test/botT/sendMessage')
        self.assertIn('FGO-py ⚠️ 中止',kw['data']['text'])
        self.assertEqual(kw['proxies'],{'http':'socks5://127.0.0.1:1080','https':'socks5://127.0.0.1:1080'})

    def testDisabled(self):
        fake=mock.Mock()
        with mock.patch.object(fgoNotify,'requests',fake):
            self.assertEqual(fgoNotify.notify(self.makeConfig(notifyEnable=False),'Done'),[])
        fake.post.assert_not_called()

    def testTestCommandForcesSendingEvenWhenDisabled(self):
        calls=[]
        fake=mock.Mock()
        fake.post.side_effect=lambda url,**kw:(calls.append((url,kw))or FakeResponse())
        with mock.patch.object(fgoNotify,'requests',fake):
            self.assertEqual(fgoNotify.notify(self.makeConfig(notifyEnable=False),'Test',force=True,title='FGO-py 测试通知'),[True])
        self.assertIn('FGO-py 测试通知',calls[0][1]['data']['text'])

    def testHttpErrorDoesNotRaise(self):
        fake=mock.Mock()
        fake.post.return_value=FakeResponse(ok=False,status_code=401,text='Unauthorized')
        with mock.patch.object(fgoNotify,'requests',fake):
            self.assertEqual(fgoNotify.notify(self.makeConfig(),'Done'),[False])

    def testChatNotFoundHint(self):
        fake=mock.Mock()
        fake.post.return_value=FakeResponse(ok=False,status_code=400,text='{"ok":false,"description":"Bad Request: chat not found"}')
        with mock.patch.object(fgoNotify,'requests',fake):
            self.assertEqual(fgoNotify.notify(self.makeConfig(),'Done'),[False])

    def testListChats(self):
        class Resp:
            ok=True
            def json(self):
                return{'ok':True,'result':[{'message':{'chat':{'id':123,'type':'private','first_name':'A'}}},{'message':{'chat':{'id':123,'type':'private'}}}]}
        fake=mock.Mock()
        fake.get.return_value=Resp()
        with mock.patch.object(fgoNotify,'requests',fake):
            chats=fgoNotify.listChats(self.makeConfig())
        self.assertEqual(len(chats),1)
        self.assertEqual(chats[0]['id'],123)
        self.assertEqual(fake.get.call_args[0][0],'https://api.telegram.org/botTOKEN/getUpdates')

    def testNewMaterialNames(self):
        self.assertEqual(fgoNotify.materialName('GemSaber'),'剑之辉石')
        self.assertEqual(fgoNotify.materialName('MagicGemArcher'),'弓之魔石')
        self.assertEqual(fgoNotify.materialName('SecretGemAssassin'),'杀之秘石')
        self.assertEqual(fgoNotify.materialName('PieceBerserker'),'狂阶银棋')
        self.assertEqual(fgoNotify.materialName('MonumentLancer'),'枪阶金像')
        self.assertEqual(fgoNotify.materialName('ExpSaber1'),'睿智的种火(剑)')
        self.assertEqual(fgoNotify.materialName('Exp5'),'睿智的猛火')
        self.assertEqual(fgoNotify.materialName('UnknownMaterial'),'UnknownMaterial')

if __name__=='__main__':unittest.main()
