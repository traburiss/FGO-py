import os,sys,tempfile,unittest
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fgoBox

class BoxCacheTest(unittest.TestCase):
    def testCENameCollision(self):
        box=fgoBox.loadBox(os.path.join(tempfile.gettempdir(),'missing-fgoBox-test.json'))
        fgoBox.upsertCE(box,{'name':'女神的闪耀','cardKey':'a','effect':'A'})
        fgoBox.upsertCE(box,{'name':'女神的闪耀','cardKey':'b','effect':'B'})
        self.assertEqual(len(box['craftEssences']),2)
        fgoBox.upsertCE(box,{'name':'女神的闪耀','cardKey':'a','effect':'A2'})
        self.assertEqual(len(box['craftEssences']),2)
        self.assertEqual(box['craftEssences'][0]['effect'],'A2')

    def testDefaultAndRoundTrip(self):
        with tempfile.TemporaryDirectory()as d:
            path=os.path.join(d,'fgoBox.json')
            box=fgoBox.loadBox(path)
            self.assertEqual(box['servants'],[])
            self.assertEqual(box['craftEssences'],[])
            fgoBox.upsertServant(box,{'name':'A','level':90})
            fgoBox.upsertServant(box,{'name':'B','level':80})
            fgoBox.upsertServant(box,{'name':'A','npLevel':3})
            fgoBox.upsertCE(box,{'name':'CE','cost':12})
            self.assertEqual(len(box['servants']),2)
            fgoBox.saveBox(box,path)
            loaded=fgoBox.loadBox(path)
            self.assertEqual(len(loaded['servants']),2)
            self.assertEqual(loaded['servants'][0]['npLevel'],3)
            self.assertEqual(loaded['craftEssences'][0]['cost'],12)

if __name__=='__main__':unittest.main()
