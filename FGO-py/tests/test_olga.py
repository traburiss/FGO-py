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

    def testRemovalTagsUseCurrentAbilities(self):
        data=fgoOlga.loadData()
        def tags(sid):return fgoOlga.extractTags(next(s for s in data['servants']if s.get('id')==sid))
        mash=tags(800100)
        self.assertNotIn('buff_remove',mash)
        self.assertNotIn('debuff_clear',mash)
        self.assertIn('buff_remove',tags(603100))
        self.assertIn('buff_remove',tags(401900))
        self.assertIn('debuff_clear',tags(401900))
        self.assertNotIn('buff_remove',tags(1001200))

    def testReadinessFilter(self):
        self.assertFalse(fgoOlga.isServantUsable({'level':40,'maxLevel':40,'skills':[10,10,10]}))
        self.assertTrue(fgoOlga.isServantUsable({'level':80,'maxLevel':80,'skills':[1,1,1]}))
        self.assertTrue(fgoOlga.isServantUsable({'level':90,'maxLevel':90,'skills':[10,10,3]}))
        self.assertTrue(fgoOlga.isServantUsable({'level':90,'maxLevel':90,'skills':[4,4,4]}))
        self.assertTrue(fgoOlga.isServantUsable({'level':110,'maxLevel':112,'skills':[10,10,10]}))
        self.assertTrue(fgoOlga.isServantUsable({'level':80,'maxLevel':80,'skills':[6,7,6]}))
        self.assertTrue(fgoOlga.isServantUsable({'level':90,'maxLevel':90,'skills':[4,5,6]}))
        self.assertTrue(fgoOlga.isServantUsable({'level':80,'maxLevel':80,'skills':[]}))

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

    def testDifficultyPriority(self):
        def servant(name,level,skills):
            return {'name':name,'className':'berserker','level':level,'maxLevel':level,'skills':skills,
                    'skillAverage':sum(skills)/len(skills),'npLevel':1,'cost':0,'atk':10000,
                    'npTarget':'st','npCard':'buster','tags':set()}
        servants=[servant('A',100,[10,10,10]),servant('B',100,[9,10,10]),servant('C',100,[8,9,10]),
                  servant('D',80,[5,5,5]),servant('E',80,[4,4,4]),servant('F',80,[1,1,1])]
        waves=[
            {'wave':1,'enemies':[('saber',1)],'targets':1,'traits':[],'requires':[],'weight':1.0,'difficulty':1,'note':''},
            {'wave':2,'enemies':[('saber',1)],'targets':1,'traits':[],'requires':[],'weight':1.0,'difficulty':5,'note':''},
        ]
        chosen=fgoOlga.assignServants(servants,waves)
        self.assertEqual({s['name']for s in chosen[1]},{'A','B','C'})
        self.assertEqual({s['name']for s in chosen[0]},{'D','E','F'})

    def testTeamCompositionConstraints(self):
        def servant(name,npTarget,level,skills):
            return {'name':name,'className':'berserker','level':level,'maxLevel':level,'skills':skills,
                    'skillAverage':sum(skills)/len(skills),'npLevel':1,'cost':0,'atk':10000,
                    'npTarget':npTarget,'npCard':'buster','tags':set()}
        servants=[
            servant('AOE1','aoe',100,[10,10,10]),servant('AOE2','aoe',90,[8,8,8]),
            servant('ST1','st',95,[9,9,9]),servant('ST2','st',85,[7,7,7]),
            servant('SUP1',None,100,[10,10,10]),servant('SUP2',None,100,[10,10,10]),
        ]
        waves=[
            {'wave':1,'enemies':[('saber',1)],'targets':1,'traits':[],'requires':[],'weight':1.0,'difficulty':1,'note':''},
            {'wave':2,'enemies':[('saber',1)],'targets':1,'traits':[],'requires':[],'weight':1.0,'difficulty':5,'note':''},
        ]
        chosen=fgoOlga.assignServants(servants,waves)
        for team in chosen:
            self.assertGreaterEqual(sum(1 for s in team if s['npTarget']in('aoe','st')),2)
            self.assertGreaterEqual(sum(1 for s in team if s['npTarget']=='st'),1)

    def testCEIdentityGroupsLimitBreakCopies(self):
        box={'craftEssences':[
            {'name':'黎明','effect':'自身以宝具值已达50%的状态开始战斗&宝具威力提升8%','cost':12,'maxLimitBreak':False,'level':1,'cardKey':'a'},
            {'name':'黎明','effect':'自身以宝具值已达60%的状态开始战斗&宝具威力提升10%[最大解放]','cost':12,'maxLimitBreak':True,'level':15,'cardKey':'b'},
            {'name':'女神的闪耀','effect':'斯忒诺(暗匿者)装备,且自身在场时,己方全体的迅指令卡性能提升15%','cost':9,'maxLimitBreak':False,'level':1,'cardKey':'c'},
            {'name':'女神的闪耀','effect':'尤瑞艾莉(弓兵)装备,且自身在场时,己方全体的技指令卡性能提升15%','cost':9,'maxLimitBreak':False,'level':1,'cardKey':'d'},
            {'name':'清扫者','effect':'自身的技指令卡性能提升8%&暴击威力提开','cost':9,'maxLimitBreak':False,'level':1,'cardKey':'e'},
            {'name':'清扫者','effect':'自身的技指令卡性能提升10%&暴击威力提升20%[最大解放]','cost':9,'maxLimitBreak':True,'level':13,'cardKey':'f'},
        ]}
        prepared=fgoOlga.prepareCEs(box)
        self.assertEqual(len(prepared),4)
        dawn=[c for c in prepared if c['name']=='黎明']
        self.assertEqual(len(dawn),1)
        self.assertTrue(dawn[0]['maxLimitBreak'])
        self.assertEqual(sum(1 for c in prepared if c['name']=='女神的闪耀'),2)
        self.assertEqual(sum(1 for c in prepared if c['name']=='清扫者'),1)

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
