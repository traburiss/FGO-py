import json,os,sys,unittest
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fgoOlga

class OlgaTest(unittest.TestCase):
    def testAffinity(self):
        self.assertEqual(fgoOlga.classAffinity('saber','lancer'),2)
        self.assertEqual(fgoOlga.classAffinity('rider','caster'),2)
        self.assertEqual(fgoOlga.classAffinity('moonCancer','avenger'),2)
        self.assertEqual(fgoOlga.classAffinity('unBeastOlgaMarie','foreigner'),1.5)

    def testMatchUOlgaBySkills(self):
        atlas=fgoOlga.findServant({'name':'奥尔加玛丽·阿尼姆斯菲亚','skillTitles':['空前绝后EX等级10','惊天动地B等级10','天衣无缝EX等级10']})
        self.assertIsNotNone(atlas)
        self.assertEqual(atlas['collectionNo'],444)

    def testSameNameDifferentClass(self):
        data=fgoOlga.loadData()
        class_cn={'lancer':'枪兵','caster':'魔术师','saber':'剑士','rider':'骑兵','archer':'弓兵','ruler':'裁定者'}
        for target in('302400','500300','100900','402400','202000','402600'):
            atlas=next(s for s in data['servants']if str(s.get('id'))==target)
            scan={'name':atlas['name'],'className':class_cn.get(atlas['className'],atlas['className']),'skillTitles':[x['name']+'等级10'for x in atlas['skills'][:3]]}
            matched=fgoOlga.findServant(scan)
            self.assertEqual(str(matched['id']),target)

    def testReadinessFilter(self):
        self.assertFalse(fgoOlga.isServantUsable({'level':40,'maxLevel':40,'skills':[10,10,10]}))
        self.assertFalse(fgoOlga.isServantUsable({'level':80,'maxLevel':80,'skills':[1,1,1]}))
        self.assertFalse(fgoOlga.isServantUsable({'level':90,'maxLevel':90,'skills':[10,10,3]}))
        self.assertFalse(fgoOlga.isServantUsable({'level':90,'maxLevel':90,'skills':[4,4,4]}))
        self.assertTrue(fgoOlga.isServantUsable({'level':110,'maxLevel':112,'skills':[10,10,10]}))
        self.assertTrue(fgoOlga.isServantUsable({'level':80,'maxLevel':80,'skills':[6,7,6]}))
        self.assertTrue(fgoOlga.isServantUsable({'level':90,'maxLevel':90,'skills':[4,5,6]}))

    def testReadinessPriority(self):
        strong={'level':100,'maxLevel':100,'skills':[10,10,10],'npLevel':5}
        weak={'level':80,'maxLevel':80,'skills':[5,5,5],'npLevel':1}
        self.assertGreater(fgoOlga.servantReadiness(strong),fgoOlga.servantReadiness(weak))
        common={'className':'berserker','npTarget':'st','npCard':'buster','atk':12000,'tags':set()}
        strong={**common,**strong,'skillAverage':10}
        weak={**common,**weak,'skillAverage':5}
        easy=dict(fgoOlga.FIRE_WAVES[0],difficulty=1)
        hard=dict(easy,difficulty=5)
        easyGain=fgoOlga.servantWaveScore(strong,easy)-fgoOlga.servantWaveScore(weak,easy)
        hardGain=fgoOlga.servantWaveScore(strong,hard)-fgoOlga.servantWaveScore(weak,hard)
        self.assertGreater(hardGain,easyGain)

    def testFirePlan(self):
        data=json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'fgoGameData.json'),encoding='utf-8'))
        box={'servants':[],'craftEssences':[]}
        for s in data['servants'][:40]:
            box['servants'].append({'name':s['name'],'level':90,'maxLevel':90,'npLevel':1,'skills':[10,10,10],'skillTitles':[x['name']+'等级10' for x in s['skills'][:3]]})
        for c in data['craftEssences'][:40]:
            box['craftEssences'].append({'name':c['name'],'cost':c['cost'],'effect':c['effect'],'maxLimitBreak':False,'level':1,'maxLevel':c['lvMax']})
        plan=fgoOlga.planFire(box,111)
        self.assertEqual(len(plan['waves']),10)
        names=[];ces=[]
        for w in plan['waves']:
            self.assertEqual(len(w['team']),3)
            self.assertLessEqual(w['cost'],111)
            for t in w['team']:
                names.append(t['name']);ces.append(t['ce']['name'])
        self.assertEqual(len(set(names)),30)
        self.assertEqual(len(set(ces)),30)
        self.assertIn('第10面',fgoOlga.formatPlan(plan))

if __name__=='__main__':unittest.main()
