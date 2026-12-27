import threading
from PySide6.QtCore import Qt,Signal
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QSpinBox,QMessageBox
import fgoDevice
from fgoBox import loadBox
import fgoScanStatus

class BoxScanDialog(QDialog):
    progressSignal=Signal(str)
    doneSignal=Signal(bool,str)
    def __init__(self,parent,config):
        super().__init__(parent)
        self.config=config
        self.scanning=False
        self.stopEvent=threading.Event()
        self.setWindowTitle('扫描编成数据')
        self.setModal(True)
        self.setMinimumWidth(460)
        layout=QVBoxLayout(self)
        info=QLabel('扫描从者：请在模拟器中打开「从者强化 → 选择从者」列表，并滑到最上方。\n扫描礼装：请打开「概念礼装强化&进化」列表，并滑到最上方。\n点击下方按钮开始，扫描期间请不要操作游戏。')
        info.setWordWrap(True)
        layout.addWidget(info)
        buttons=QHBoxLayout()
        self.btnServant=QPushButton('扫描从者')
        self.btnCE=QPushButton('扫描礼装')
        self.btnStop=QPushButton('停止')
        self.btnStop.setEnabled(False)
        buttons.addWidget(self.btnServant)
        buttons.addWidget(self.btnCE)
        buttons.addWidget(self.btnStop)
        layout.addLayout(buttons)
        cost_layout=QHBoxLayout()
        cost_layout.addWidget(QLabel('所长战队伍 COST 上限:'))
        self.cost=QSpinBox()
        self.cost.setRange(0,200)
        self.cost.setValue(int(config.get('olgaCost',111)))
        self.cost.valueChanged.connect(lambda v:self.config.__setitem__('olgaCost',v))
        cost_layout.addWidget(self.cost)
        cost_layout.addStretch(1)
        layout.addLayout(cost_layout)
        self.status=QLabel('就绪')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.counts=QLabel('')
        layout.addWidget(self.counts)
        close_layout=QHBoxLayout()
        close_layout.addStretch(1)
        self.btnClose=QPushButton('关闭')
        close_layout.addWidget(self.btnClose)
        layout.addLayout(close_layout)
        self.btnServant.clicked.connect(lambda:self.start('servants'))
        self.btnCE.clicked.connect(lambda:self.start('ces'))
        self.btnStop.clicked.connect(self.stop)
        self.btnClose.clicked.connect(self.accept)
        self.progressSignal.connect(self.status.setText)
        self.doneSignal.connect(self.onDone)
        self.updateCounts()
    def updateCounts(self):
        try:
            box=loadBox()
            self.counts.setText(f'已缓存：从者 {len(box["servants"])}，礼装 {len(box["craftEssences"])}')
        except Exception as e:
            self.counts.setText(f'读取缓存失败：{e}')
    def start(self,kind):
        if self.scanning:return
        if not fgoDevice.device.available:return QMessageBox.critical(self,'FGO-py','未连接设备')
        self.scanning=True
        self.stopEvent.clear()
        self.btnServant.setEnabled(False)
        self.btnCE.setEnabled(False)
        self.btnClose.setEnabled(False)
        self.btnStop.setEnabled(True)
        self.status.setText('扫描开始，请稍候...')
        def worker():
            try:
                from fgoBoxScan import BoxScanner
                scanner=BoxScanner(progress=self.progressSignal.emit,stop=self.stopEvent)
                if kind=='servants':scanner.scan_servants()
                else:scanner.scan_ces()
            except Exception as e:
                fgoScanStatus.fail(str(e))
                self.doneSignal.emit(False,str(e))
            else:
                self.doneSignal.emit(True,'')
        threading.Thread(target=worker,daemon=True).start()
    def stop(self):
        self.stopEvent.set()
        fgoScanStatus.markStopping()
        self.status.setText('正在停止（当前卡片完成后停止）...')
    def onDone(self,ok,msg):
        self.scanning=False
        self.btnServant.setEnabled(True)
        self.btnCE.setEnabled(True)
        self.btnClose.setEnabled(True)
        self.btnStop.setEnabled(False)
        self.updateCounts()
        if ok:self.status.setText('扫描完成')
        else:
            self.status.setText('扫描失败')
            QMessageBox.warning(self,'FGO-py',msg)
    def closeEvent(self,event):
        if self.scanning:
            QMessageBox.information(self,'FGO-py','扫描进行中，请等待完成或点击停止')
            event.ignore()
        else:event.accept()
