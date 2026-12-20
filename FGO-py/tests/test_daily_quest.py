import os,sys,unittest
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fgoMetadata

class DailyQuestTest(unittest.TestCase):
    def testLegacyEntryIsTreasureVaultBasic(self):
        self.assertEqual(fgoMetadata.dailyQuestTarget((0,0,0)),(14,0))
        self.assertEqual(fgoMetadata.questLabel((0,0,0)),'打开宝物库之门 初级')

    def testLabels(self):
        self.assertEqual(fgoMetadata.questLabel((0,0,0,4)),'搜集种火<剑·骑篇> 极级')
        self.assertEqual(fgoMetadata.questLabel((0,0,7,0)),'剑之修炼场 初级')
        self.assertEqual(fgoMetadata.questLabel((0,0,14,4)),'打开宝物库之门 极级')
        self.assertIsNone(fgoMetadata.questLabel((1,0,0,0)))

    def testTitlesMatch(self):
        self.assertTrue(fgoMetadata.dailyQuestMatches((0,0,0,4),'每日替换搜集种火<剑·骑篇>极级'))
        self.assertFalse(fgoMetadata.dailyQuestMatches((0,0,0,4),'每日替换搜集种火<剑·骑篇>超级'))
        self.assertFalse(fgoMetadata.dailyQuestMatches((0,0,0,4),'每日替换弓之修炼场 极级'))
        self.assertTrue(fgoMetadata.dailyQuestMatches((0,0,0,0),'每日替换搜集种火〈剑·骑篇〉 初级'))
        self.assertTrue(fgoMetadata.dailyQuestMatches((0,0,6,2),'每日替换搜集种火<？？？篇> 上级'))
        self.assertFalse(fgoMetadata.dailyQuestMatches((0,0,6,2),'每日替换搜集种火<剑·骑篇> 上级'))
        self.assertTrue(fgoMetadata.dailyQuestMatches((0,0,8,4),'每日替换弓之修炼场 极级'))
        self.assertTrue(fgoMetadata.dailyQuestMatches((0,0,14,3),'打开宝物库之门 超级'))

    def testAvailability(self):
        # 0=Monday..6=Sunday (JST)
        self.assertTrue(fgoMetadata.dailyQuestAvailable((0,0,0,0),4))   # 剑·骑 ember on Friday
        self.assertFalse(fgoMetadata.dailyQuestAvailable((0,0,0,0),2))  # not on Wednesday
        self.assertTrue(fgoMetadata.dailyQuestAvailable((0,0,0,0),5))   # all embers on Saturday
        self.assertTrue(fgoMetadata.dailyQuestAvailable((0,0,7,0),3))   # 剑 training on Thursday
        self.assertTrue(fgoMetadata.dailyQuestAvailable((0,0,14,0),0))  # treasure vault every day

    def testQuestTableContainsDailyQuests(self):
        daily=[q for q in fgoMetadata.quest if fgoMetadata.dailyQuestTarget(q)]
        self.assertEqual(len(daily),76)  # legacy (0,0,0) + 15 groups x 5 difficulties

if __name__=='__main__':unittest.main()
