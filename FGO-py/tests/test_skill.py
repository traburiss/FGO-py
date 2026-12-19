import os,sys,unittest
from unittest import mock
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy
import fgoKernel
import fgoDetect

class FakeDetect:
    def __init__(self,none=False,failed=False,target=0,turn=False,confirm=False):
        self.none=none
        self.failed=failed
        self.target=target
        self.turn=turn
        self.confirm=confirm
    def isSkillNone(self):return self.none
    def isSkillConfirm(self):return self.confirm
    def isSkillCastFailed(self):return self.failed
    def getSkillTargetCount(self):return self.target
    def isTurnBegin(self):return self.turn

def sequence(*frames):
    it=iter(frames)
    return lambda *args,**kwargs:next(it)

class SkillTest(unittest.TestCase):
    def testWaitSkillResultTargetAppearsLate(self):
        presses=[]
        with mock.patch.object(fgoKernel,'Detect',sequence(
                FakeDetect(turn=True),        # still idle right after the key press
                FakeDetect(turn=False),       # animation / target selection starting
                FakeDetect(target=2),         # target selection appears later than the old 0.7s window
        )),mock.patch.object(fgoKernel.fgoDevice,'device',mock.Mock(press=lambda k:presses.append(k))):
            self.assertEqual(fgoKernel.waitSkillResult(),('target',2))
        self.assertEqual(presses,['\x08'])

    def testWaitSkillResultDisabled(self):
        with mock.patch.object(fgoKernel,'Detect',sequence(FakeDetect(none=True))), \
             mock.patch.object(fgoKernel.fgoDevice,'device',mock.Mock()):
            self.assertEqual(fgoKernel.waitSkillResult(),('none',0))

    def testWaitSkillResultFailed(self):
        with mock.patch.object(fgoKernel,'Detect',sequence(FakeDetect(failed=True))), \
             mock.patch.object(fgoKernel.fgoDevice,'device',mock.Mock()):
            self.assertEqual(fgoKernel.waitSkillResult(),('failed',0))

    def testWaitSkillResultConfirmDialog(self):
        touches=[]
        with mock.patch.object(fgoKernel,'Detect',sequence(
                FakeDetect(none=True,confirm=True),   # "Confirm Skill Use" dialog
                FakeDetect(target=1),                 # after confirming, target selection appears
        )),mock.patch.object(fgoKernel.fgoDevice,'device',mock.Mock(touch=lambda p:touches.append(p))):
            self.assertEqual(fgoKernel.waitSkillResult(),('target',1))
        self.assertEqual(touches,[(840,422)])

    def testClassicCastFailedKeepsCountDownStructure(self):
        turn=fgoKernel.ClassicTurn()
        press=mock.Mock()
        with mock.patch.object(fgoKernel,'waitSkillResult',return_value=('failed',0)), \
             mock.patch.object(fgoKernel.fgoDevice,'device',mock.Mock(press=press)):
            turn.castServantSkill(0,1)
        self.assertEqual(turn.countDown[0][0][1],1)
        # the old bug wrote self.countDown[pos][skill]=1, corrupting this structure
        self.assertEqual(turn.countDown,[[[0,1,0],[0,0,0],[0,0,0]],[0,0,0]])
        press.assert_any_call('J')

class DetectTest(unittest.TestCase):
    def testSkillTargetCountWithoutTransitions(self):
        # A confirm dialog frame may show the cross but no target highlight bands; should return 0, not raise.
        d=object.__new__(fgoDetect.XDetectBase)
        d.im=numpy.zeros((720,1280,3),numpy.uint8)
        d.tmpl=type('T',(),{'CROSS':(numpy.zeros((10,10,3),numpy.uint8),numpy.ones((10,10),numpy.uint8))})
        self.assertEqual(d.getSkillTargetCount(),0)

if __name__=='__main__':unittest.main()
