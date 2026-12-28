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
