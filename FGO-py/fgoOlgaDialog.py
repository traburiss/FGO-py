import threading
from PySide6.QtCore import Qt,Signal
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QSpinBox,QComboBox,QPlainTextEdit,QMessageBox,QApplication
from fgoBox import loadBox
import fgoOlga
from fgoBoxDialog import BoxScanDialog

class OlgaDialog(QDialog):
    doneSignal=Signal(object,str)
    def __init__(self,parent,config):
        super().__init__(parent)
        self.config=config
        self.busy=False
        self.setWindowTitle('所长战编队')
        self.setModal(True)
        self.resize(1000,760)
        layout=QVBoxLayout(self)
        info=QLabel('选择所长战后点击「开始计算」。当前只支持火所长（其他关卡待接入）。\n数据从 fgoBox.json 读取；没有数据时先点「扫描编成数据」。')
        info.setWordWrap(True)
        layout.addWidget(info)
        row=QHBoxLayout()
        row.addWidget(QLabel('所长战:'))
        self.boss=QComboBox()
        self.boss.addItems(['火所长','水所长（未实现）','土所长（未实现）','风所长（未实现）'])
        row.addWidget(self.boss)
        row.addSpacing(20)
        row.addWidget(QLabel('队伍 COST 上限:'))
        self.cost=QSpinBox()
        self.cost.setRange(0,300)
        self.cost.setValue(int(config.get('olgaCost',111)))
        self.cost.valueChanged.connect(lambda v:self.config.__setitem__('olgaCost',v))
        row.addWidget(self.cost)
        row.addStretch(1)
        row.addWidget(QLabel('box:'))
        self.boxLabel=QLabel('')
        row.addWidget(self.boxLabel)
        layout.addLayout(row)
        buttons=QHBoxLayout()
        self.btnScan=QPushButton('扫描编成数据')
        self.btnCalc=QPushButton('开始计算')
        self.btnCopy=QPushButton('复制方案')
        self.btnClose=QPushButton('关闭')
        buttons.addWidget(self.btnScan)
        buttons.addWidget(self.btnCalc)
        buttons.addWidget(self.btnCopy)
        buttons.addStretch(1)
        buttons.addWidget(self.btnClose)
        layout.addLayout(buttons)
        self.status=QLabel('就绪')
        layout.addWidget(self.status)
        self.planText=QPlainTextEdit()
        self.planText.setReadOnly(True)
        layout.addWidget(self.planText,1)
        self.doneSignal.connect(self.onDone)
        self.btnScan.clicked.connect(self.scanData)
        self.btnCalc.clicked.connect(self.calculate)
        self.btnCopy.clicked.connect(self.copyPlan)
        self.btnClose.clicked.connect(self.accept)
        self.updateBox()
    def updateBox(self):
        try:
            box=loadBox()
            self.boxLabel.setText(f'{len(box["servants"])} 从者 / {len(box["craftEssences"])} 礼装')
        except Exception as e:
            self.boxLabel.setText('读取失败')
            self.status.setText(f'读取 fgoBox.json 失败：{e}')
    def scanData(self):
        if self.busy:return
        BoxScanDialog(self,self.config).exec()
        self.updateBox()
    def calculate(self):
        if self.busy:return
        if not self.boss.currentText().startswith('火所长'):
            return QMessageBox.information(self,'FGO-py','目前只实现了火所长，水/土/风后续接入。')
        try:
            box=loadBox()
        except Exception as e:
            return QMessageBox.warning(self,'FGO-py',f'读取 fgoBox.json 失败：{e}')
        if len(box.get('servants',[]))<30:return QMessageBox.warning(self,'FGO-py',f'可用从者不足 30（当前 {len(box.get("servants",[]))}），请先扫描。')
        if len(box.get('craftEssences',[]))<30:return QMessageBox.warning(self,'FGO-py',f'可用礼装不足 30（当前 {len(box.get("craftEssences",[]))}），请先扫描。')
        self.busy=True
        self.btnScan.setEnabled(False)
        self.btnCalc.setEnabled(False)
        self.btnClose.setEnabled(False)
        self.status.setText('计算中...（整数规划）')
        def worker():
            try:
                plan=fgoOlga.planFire(box,int(self.cost.value()))
            except Exception as e:
                self.doneSignal.emit(None,str(e))
            else:
                self.doneSignal.emit(plan,'')
        threading.Thread(target=worker,daemon=True).start()
    def onDone(self,plan,msg):
        self.busy=False
        self.btnScan.setEnabled(True)
        self.btnCalc.setEnabled(True)
        self.btnClose.setEnabled(True)
        self.updateBox()
        if plan is None:
            self.status.setText('计算失败')
            QMessageBox.warning(self,'FGO-py',msg)
        else:
            self.planText.setPlainText(fgoOlga.formatPlan(plan))
            self.status.setText('计算完成；结果为 v3 规则/角色/练度加权规划，按难度优先分配，不是战斗模拟')
    def copyPlan(self):
        text=self.planText.toPlainText()
        if text:
            QApplication.clipboard().setText(text)
            self.status.setText('已复制方案')
    def closeEvent(self,event):
        if self.busy:
            QMessageBox.information(self,'FGO-py','计算进行中，请稍候')
            event.ignore()
        else:event.accept()
