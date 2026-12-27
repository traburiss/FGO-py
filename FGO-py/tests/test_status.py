import os,sys,unittest
from unittest import mock
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fgoStatus
import fgoScanStatus
import fgoTelegramBot

class Operation(list):
    def __init__(self,quest=(0,0,0,4),times=2):
        super().__init__([(quest,times)])
        self.currentQuest=quest
        self.currentTimes=times
        self.battleCount=1
        self.battleTotal=3
        self.defeated=0
        self.battleTurn=4
        self.battleTime=20
        self.material={'EvilBone':2}
        self.start=0

class StatusTest(unittest.TestCase):
    def tearDown(self):
        fgoStatus.end('Cleanup')
        fgoScanStatus.end(ok=True)

    def testRunningFormat(self):
        work=Operation()
        fgoStatus.begin(work)
        text=fgoStatus.formatStatus()
        self.assertIn('状态: 运行中',text)
        self.assertIn('任务: 计划作战',text)
        self.assertIn('当前关卡:',text)
        self.assertIn('队列剩余: 1 个关卡',text)
        self.assertIn('战斗: 1/3',text)
        self.assertIn('凶骨x2',text)
        self.assertIn('平均: 4.0 回合 / 20s',text)

    def testIdleAndLastResult(self):
        fgoStatus.begin(Operation())
        fgoStatus.end('Done',{'type':'Main','battle':2,'time':30})
        text=fgoStatus.formatStatus()
        self.assertIn('状态: 空闲',text)
        self.assertIn('上次结果: Done',text)
        self.assertIn('上次战斗: 2 场',text)

    def testBotCommandParsing(self):
        self.assertEqual(fgoTelegramBot.commandOf('/status@FGO_bot'),'/status')
        self.assertEqual(fgoTelegramBot.commandOf(' /s'),'/s')
        with mock.patch.object(fgoTelegramBot,'formatStatus',return_value='STATUS'):
            self.assertEqual(fgoTelegramBot.replyFor('/status'),'STATUS')
            self.assertEqual(fgoTelegramBot.replyFor('/s'),'STATUS')
        self.assertIn('/status',fgoTelegramBot.replyFor('/help'))
        self.assertIsNone(fgoTelegramBot.replyFor('hello'))

    def testScanStatus(self):
        fgoScanStatus.begin('servants',138)
        fgoScanStatus.update(12,138,page=2,name='奥尔加玛丽')
        text=fgoScanStatus.formatScanStatus()
        self.assertIn('状态: 扫描中',text)
        self.assertIn('12 / 138',text)
        self.assertIn('当前对象: 奥尔加玛丽',text)
        self.assertIn('当前页: 2',text)
        fgoScanStatus.end(ok=True,seen=138,total=138)
        self.assertIn('状态: 已完成',fgoScanStatus.formatScanStatus())

    def testBotScanCommand(self):
        with mock.patch.object(fgoTelegramBot,'formatScanStatus',return_value='SCAN'):
            self.assertEqual(fgoTelegramBot.replyFor('/scan'),'SCAN')
            self.assertEqual(fgoTelegramBot.replyFor('/box@FGO_bot'),'SCAN')
        self.assertIn('/scan',fgoTelegramBot.replyFor('/help'))

    def testBotProcessWhitelist(self):
        config={'notifyParam':[{'provider':'telegram','token':'T','chat_id':'1','command':True}]}
        bot=fgoTelegramBot.Bot(config,config['notifyParam'][0],['1'])
        sent=[]
        bot.send=lambda chat,text:sent.append((chat,text))
        with mock.patch.object(fgoTelegramBot,'formatStatus',return_value='STATUS'):
            bot.process([
                {'update_id':10,'message':{'chat':{'id':1},'text':'/status'}},
                {'update_id':11,'message':{'chat':{'id':999},'text':'/status'}},
                {'update_id':12,'message':{'chat':{'id':1},'text':'hello'}},
            ])
        self.assertEqual(sent,[('1','STATUS')])
        self.assertEqual(bot.offset,13)

if __name__=='__main__':unittest.main()
