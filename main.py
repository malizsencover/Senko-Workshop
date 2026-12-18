"""Senko Workshop · optional launcher companion."""
import sys, os, argparse, wave, shutil, time
if __name__=='__main__':
    from startup import Instance
    instance=Instance()
    if not instance.owner:sys.exit(0)
from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal, QTimer, QUrl, QRect, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QPixmap, QImage, QFont, QFontDatabase, QLinearGradient, QDesktopServices, QPen, QIcon, QBrush
from PySide6.QtWidgets import (QApplication,QWidget,QFrame,QVBoxLayout,QHBoxLayout,QGridLayout,
    QLineEdit,QListWidget,QListWidgetItem,QPushButton,QLabel,QFileDialog,QMessageBox,QProgressBar,
    QSlider,QButtonGroup,QSizePolicy,QStackedLayout)
from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput,QVideoSink
import numpy as np
import library as lib
import character
import media as md

RU=False
def t(en,ru):return ru if RU else en
def kind_name(k):return {'Image':t('Images','Изображения'),'Audio':t('Audio','Звук'),'Video':t('Video','Видео')}[k]
def label(s,style=''):
    w=QLabel(s);w.setTextFormat(Qt.PlainText)
    if style:w.setObjectName(style)
    return w
def button(s,slot,style=''):
    b=QPushButton(s);b.setCursor(Qt.PointingHandCursor);b.clicked.connect(slot)
    if style:b.setObjectName(style)
    return b
def layout(parent,vertical=False,m=(0,0,0,0),gap=10):
    a=(QVBoxLayout if vertical else QHBoxLayout)(parent);a.setContentsMargins(*m);a.setSpacing(gap);return a
def named(name):
    a=QFrame();a.setObjectName(name);return a
def short(n):
    n=n.removeprefix('T_').replace('FAM_','').replace('PRERENDER_','').replace('_',' ')
    return ' '.join(i if i in ('EN','JP','SC','UI','BGM','SE','AA','RGB') else i.capitalize() for i in n.split())
def stamp(ms):
    x=max(0,int(ms)//1000);return f'{x//60}:{x%60:02}'
class Worker(QThread):
    step=Signal(int,str)
    result=Signal(object)
    failed=Signal(str)
    def __init__(self,fn):
        super().__init__();self.fn=fn
    def run(self):
        try:self.result.emit(self.fn(self.step.emit))
        except Exception as e:self.failed.emit(str(e) or type(e).__name__)
def preview_image(frame):
    # Some decoders align RGB rows (e.g. 3984 bytes for 1320 pixels).
    # Qt requires a contiguous memoryview. Keep all pixels, then detach from PyAV.
    pixels=np.ascontiguousarray(frame.to_ndarray(format='rgb24'))
    height,width,_=pixels.shape
    image=QImage(pixels.data,width,height,pixels.strides[0],QImage.Format_RGB888).copy()
    if image.isNull():raise ValueError(t('Unable to display video frame.','Не удалось отобразить кадр видео.'))
    return image

class Stage(QWidget):
    def __init__(self):
        super().__init__();self.setMinimumSize(310,165)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
        self.img=None;self.wave=None;self.pos=0
    def showfile(self,path,kind):
        self.img=None;self.wave=None;self.pos=0
        if kind=='Image':
            self.img=QImage(str(path))
            if self.img.isNull():raise ValueError('Unable to display image.')
        elif kind=='Video':
            with md.av.open(str(path)) as c:
                frame=next(c.decode(video=0),None)
                if frame is None:raise ValueError(t('No decodable video frames.','В ролике нет доступных кадров.'))
                self.img=preview_image(frame)
        else:
            with wave.open(str(path)) as w:
                a=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype('f')
                self.wave=np.array([float(np.max(np.abs(x),initial=0)) for x in np.array_split(a,196)])
                self.wave/=max(1,self.wave.max())
        self.update()
    def paintEvent(self,e):
        p=QPainter(self);r=self.rect();w,h=r.width(),r.height()
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.fillRect(r,QColor('#0f0e11'))
        if self.img is not None:
            if self.img.hasAlphaChannel():
                for i in range(0,w,22):
                    for j in range(0,h,22):
                        p.fillRect(i,j,22,22,QColor('#2d272b' if ((i+j)//22)%2==0 else '#272125'))
            size=self.img.size().scaled(r.size(),Qt.KeepAspectRatio)
            a=QRect(0,0,size.width(),size.height());a.moveCenter(r.center())
            p.drawImage(a,self.img)
        elif self.wave is not None:
            g=QLinearGradient(0,0,w,h)
            g.setColorAt(0,QColor('#321c25'));g.setColorAt(1,QColor('#1c141d'));p.fillRect(r,g)
            p.setRenderHint(QPainter.Antialiasing)
            for i,x in enumerate(self.wave):
                dx=(w-84)/len(self.wave);xx=42+dx*i;hh=max(1,h*.38*float(x)**.64)
                p.setPen(QPen(QColor('#ffd099' if i/len(self.wave)<self.pos else '#eb7061'),max(1.5,dx*.61),Qt.SolidLine,Qt.RoundCap))
                p.drawLine(QPointF(xx,h/2-hh),QPointF(xx,h/2+hh))
        p.end()

CSS="""
QWidget { background:#191619; color:#f9efe4; font: 14px 'Segoe UI'; }
QLabel {background: transparent;}
#side {background:#211c20; border-right:1px solid #423337}
#brand {font: bold 30px Georgia; color:#fff0de}
#hero {font: 32px Georgia;color:#fff1e5}
#eyebrow {font: bold 12px 'Segoe UI'; color:#ffac73;letter-spacing:2px}
#mono {font: 13px Consolas; color:#d0bfc1}
#small {color:#cdafb2;font-size:13px;}
#notice {background:#382126;color:#ffcb9a;padding:12px}
QPushButton {background:#31292d; color:#fff1e5; border:1px solid #514147; border-radius:5px;padding:10px 14px; font-weight:600}
QPushButton:hover {background:#533139;border-color:#bf6560}
QPushButton:disabled {color:#8a777c;border-color:#372e32;background:#261f23}
QPushButton:checked {color:#ffc892;background:#492a2c;border-color:#934539}
#primary {background:#ff734c;color:#25131b;border:1px solid #ff9065;font-weight:bold}
#primary:hover {background:#ff9a60}
#primary:disabled {background:#4d3532;color:#ba9489;border:1px solid #562d29}
#ghost {background:transparent; border:none;color:#e0c6be;padding:6px}
#ghost:hover {color:#ffad78}
#ghost:disabled {color:#816970}
#tab {background:transparent;border:none;border-radius:0;padding:8px 12px;color:#c3afb0;border-bottom:2px solid transparent}
#tab:checked {color:#ffb27e;border-bottom-color:#fa6b48}
#tab:hover {color:white;}
#tab:disabled {color:#74666a}
#filter {padding:7px 8px;font-size:13px}
#filter:!checked {background:transparent;border-color:transparent;color:#d7bfc0}
#filter:hover {background:#462c32}
QLineEdit {border:1px solid #574148;background:#171417;border-radius:5px;padding:10px;selection-background-color:#914237}
QLineEdit:focus {border-color:#ff9167}
QListWidget {background:transparent;outline:0;border:none;font-size:14px;}
QListWidget::item {padding:10px 7px;border-left:3px solid transparent;color:#e2d2ce}
QListWidget::item:hover {background:#36252b;}
QListWidget::item:selected {color:#ffcfac;background:#462930;border-left:3px solid #ff774b}
QScrollBar:vertical {background:#211c20;width:7px}
QScrollBar::handle:vertical {background:#62464c;border-radius:3px;min-height:35px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QSlider::groove:horizontal {height:4px;background:#533c42}
QSlider::sub-page:horizontal {background:#ff8b5d}
QSlider::handle:horizontal {background:#ffe0bd;border-radius:6px;width:12px;margin:-4px 0}
QProgressBar {background:#4d3137;border:none;border-radius:4px;height:8px}
QProgressBar::chunk {background:#ff8757;border-radius:4px}
"""

from PySide6.QtCore import QSize
from PySide6.QtGui import QPolygonF,QPainterPath
from PySide6.QtWidgets import QStyledItemDelegate
import math,random
SKIN=Path(os.environ.get('SENKO_SKIN',md.HERE/'skin'))
def art_file():
    f=SKIN/'evening.png'
    return QPixmap(str(f)) if f.is_file() else QPixmap()
def typefaces():
    for f in SKIN.glob('*.ttf'):QFontDatabase.addApplicationFont(str(f))
def flower(p,x,y,r,accent='#ef3335'):
    p.save();p.translate(x,y);p.setRenderHint(QPainter.Antialiasing);p.setPen(Qt.NoPen)
    p.setBrush(QColor(accent));p.scale(r/10,r/10)
    for _ in range(5):
        p.rotate(72);p.drawEllipse(QRectF(-3.35,-10,6.7,8))
    p.setBrush(QColor('#ffdaa0'));p.drawEllipse(QPointF(0,0),1.8,1.8);p.restore()
def stroke(p,rect,strong,hover=False):
    p.save();p.translate(rect.topLeft())
    w=rect.width();h=rect.height();p.setPen(Qt.NoPen)
    g=QLinearGradient(0,0,w,0)
    g.setColorAt(0,QColor('#fc3033' if strong else '#8e1529'));g.setColorAt(.75,QColor('#ff5734' if hover else '#cf1226' if strong else '#591221'));g.setColorAt(1,QColor('#a01527' if strong else '#37131d'))
    r=random.Random(1730);p.setBrush(g)
    pts=[QPointF(x,2.4-1.8*x/w+r.random()*1.1) for x in range(8,w-12,5)]
    pts+=[QPointF(w-r.random()**1.8*14,y) for y in range(3,h-2)]
    pts+=[QPointF(x,h-1.8*x/w-r.random()*1.8) for x in range(w-15,8,-6)]
    pts+=[QPointF(r.random()**1.7*11,y) for y in range(h-1,2,-1)]
    p.drawPolygon(QPolygonF(pts))
    for j in range(50):
        p.setPen(QColor(255,146,94,round(47*r.random())))
        x=r.randint(2,w-9);y=r.uniform(2,h-3);p.drawLine(QPointF(x,y),QPointF(min(w-6,x+r.uniform(10,42)),y-.5))
    p.restore()
class BrushButton(QPushButton):
    def __init__(self,text,slot):
        super().__init__(text);self.clicked.connect(slot);self.setMinimumHeight(50);self.setCursor(Qt.PointingHandCursor)
    def sizeHint(self):return QSize(max(self.fontMetrics().horizontalAdvance(self.text())+76,218),50)
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():p.setOpacity(.5)
        stroke(p,self.rect().adjusted(0,2,0,-1),True,self.underMouse())
        x=self.width()*.5-(self.fontMetrics().horizontalAdvance(self.text())+30)*.5
        flower(p,max(18,x-5),self.height()/2,10,'#fff0cf')
        p.setPen(QColor('#fff5d9'));p.setFont(self.font())
        p.drawText(self.rect().adjusted(23,1,0,0),Qt.AlignCenter,self.text())
        if self.hasFocus():p.fillRect(19,self.height()-4,self.width()-42,1,QColor('#fff2c9'))
        p.end()
class Background(QFrame):
    def __init__(self,name):
        super().__init__();self.setObjectName(name);self.name=name;self.art=art_file()
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.SmoothPixmapTransform);w,h=self.width(),self.height()
        p.fillRect(self.rect(),QColor('#120b13'))
        art=self.art
        if self.name=='flag':
            if not art.isNull():
                p.drawPixmap(QRectF(0,0,w,h),art,QRectF(12,42,759,340))
            else:
                f=QFont('Georgia',46);f.setBold(True);f.setItalic(True);p.setFont(f);p.setPen(QColor('#ffebca'))
                p.drawText(self.rect(),Qt.AlignCenter,'Senko');flower(p,w-34,45,14)
        elif self.name=='wait':
            if not art.isNull():
                aw=h*art.width()/art.height()
                p.drawPixmap(QRectF(w-aw,0,aw,h),art,QRectF(art.rect()))
            g=QLinearGradient(0,0,w,0)
            for pos,col in [(0,'#ff130910'),(.36,'#fa170914'),(.64,'#c5210914'),(.97,'#220c0910')]:g.setColorAt(pos,QColor(col))
            p.fillRect(self.rect(),g)
        elif self.name=='side':
            p.fillRect(self.rect(),QColor('#120a11'));p.fillRect(w-1,0,1,h,QColor('#543039'))
            if not art.isNull():
                p.setOpacity(.15);p.drawPixmap(QRectF(0,h-w*.50,w,w*.50),art,QRectF(400,400,650,325))
        elif self.name=='page':
            g=QLinearGradient(0,0,w*.6,h)
            g.setColorAt(0,QColor('#33111b'));g.setColorAt(.43,QColor('#190e15'));g.setColorAt(1,QColor('#0f090e'));p.fillRect(self.rect(),g)
            if not art.isNull():
                p.setOpacity(.24);p.drawPixmap(QRectF(w-477,-23,479,183),art,QRectF(815,0,850,326))
                shade=QLinearGradient(w-478,0,w-254,0);shade.setColorAt(0,QColor('#280e18'));shade.setColorAt(1,QColor('#00280e18'));p.setOpacity(1);p.fillRect(QRectF(w-478,0,260,165),shade)
                p.setOpacity(1);m=QLinearGradient(0,0,0,165);m.setColorAt(0,QColor('#0017090e'));m.setColorAt(1,QColor('#c51c0b13'))
                p.fillRect(0,0,w,165,m)
            p.fillRect(32,69,w-64,1,QColor('#603133'))
        p.end()
class Entry(QStyledItemDelegate):
    def sizeHint(self,opt,index):return QSize(0,38)
    def paint(self,p,opt,index):
        from PySide6.QtWidgets import QStyle
        p.save();p.setRenderHint(QPainter.Antialiasing);r=opt.rect
        a=bool(opt.state & QStyle.State_Selected);hover=bool(opt.state & QStyle.State_MouseOver)
        if a:stroke(p,r.adjusted(0,-1,0,0),False)
        elif hover:p.fillRect(r,QColor('#35131e'))
        x,y=r.left()+19,r.center().y()
        p.setPen(QPen(QColor('#ffe5aa' if a else '#cd8361'),1.25))
        k=index.data(Qt.UserRole+1)
        if k=='Audio':
            for j,h in enumerate((2,5,8,4,6,2)):p.drawLine(x-7+3*j,y-h,x-7+3*j,y+h)
        elif k=='Video':
            p.drawRect(QRect(x-8,y-6,16,12))
            p.drawLine(x-2,y-3,x+3,y);p.drawLine(x+3,y,x-2,y+3);p.drawLine(x-2,y-3,x-2,y+3)
        else:
            p.drawRect(QRect(x-7,y-7,14,14));p.drawEllipse(QPointF(x+2,y-3),1,1)
            p.drawPolyline(QPolygonF([QPointF(x-7,y+3),QPointF(x-2,y-2),QPointF(x+3,y+3),QPointF(x+5,y+1),QPointF(x+7,y+3)]))
        if index.data(Qt.UserRole+2):flower(p,r.right()-16,y,7,'#ffaf5b')
        p.setPen(QColor('#fff0ce' if a else '#ddc7bc'))
        p.drawText(r.adjusted(37,0,-28,0),Qt.AlignVCenter|Qt.AlignLeft,opt.fontMetrics.elidedText(index.data(),Qt.ElideRight,r.width()-65))
        p.restore()
class Fuse(QProgressBar):
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);y=self.height()//2
        w=self.width()-24;x=11+round(w*self.value()/100)
        p.fillRect(11,y-2,w,4,QColor('#815046'));p.fillRect(11,y-2,x-11,4,QColor('#f8362a'))
        p.fillRect(11,y-1,x-11,1,QColor('#ffb162'));flower(p,x,y,10,'#ffbc68');p.end()

CSS+="""
QWidget {font: 14px 'Segoe UI'; background:transparent; color:#ffe5cb}
QWidget#workshop {background:#120b13;}
QFrame#side,QFrame#right,QFrame#page,QFrame#wait {background:transparent;border:none;}
QLabel#hero {font: bold 32px Georgia; color:#ffeace}
QLabel#eyebrow {font: bold 12px 'Segoe UI';letter-spacing:2px;color:#ffb571}
QLabel#small {color:#cdb4a6;font-size:13px}
QLabel#mono {font: 14px Consolas;color:#edc5a3}
QPushButton {border:none;background:transparent;color:#f1ceaa;font: bold 15px 'Segoe UI'; padding:8px 12px}
QPushButton:hover {color:white;background:#562333}
QPushButton:disabled {color:#815864;background:transparent}
QPushButton#ghost {color:#ddb694;font:14px 'Segoe UI'}
QPushButton#ghost:disabled {color:#775c5a}
QPushButton#tab {background:#1d0c16;color:#ebc7a9; padding:6px 19px;border-bottom:2px solid #49232b;}
QPushButton#tab:checked {background:#741729;color:#fff1d0;border-bottom:2px solid #ff563f;}
QPushButton#tab:disabled {color:#956e60}
QPushButton#filter {font:bold 13px 'Segoe UI';padding:6px 9px;border-radius:0;}
QPushButton#filter:!checked {background:transparent;color:#d4b4a2;}
QPushButton#filter:checked {color:#fff2d3;border:none;border-bottom:2px solid #fe4e34;background:#4c1020}
QPushButton#filter:hover {color:#fff4c9;}
QPushButton#repl {border:1px solid #7d3b30;background:#26121a;border-radius:0;padding:7px;font-size:14px}
QPushButton#repl:checked {background:#7b1224;color:#fff0d4;}
QPushButton#action {font:bold 17px 'Segoe UI'; color:#fff0ce;}
QPushButton#export {border:1px solid #9a5b43;border-radius:0;padding:10px 17px;}
QLineEdit {border:0;background:#21111a;border-radius:0;border-bottom:1px solid #814837;color:#ffdfc1;padding:10px 8px;}
QLineEdit:focus {border:0;border-bottom:1px solid #ff7445;}
QScrollBar:vertical {width:5px;background:#21111a}
QScrollBar::handle:vertical {background:#91513c;}
QMessageBox,QFileDialog {background:#25111b}
"""
from PySide6.QtWidgets import (QDialog,QDialogButtonBox,QCheckBox,QRadioButton,QAbstractItemView,
    QComboBox,QSplitter,QMenu,QStyle,QTreeWidget,QTreeWidgetItem,QHeaderView)
from PySide6.QtCore import QItemSelectionModel
from PySide6.QtGui import QKeySequence,QShortcut
import studio,threading

CSS+="""
QPushButton#libraryKey {background:#3b1821;border:1px solid #8b4037; color:#ffd8aa; font-size:14px; padding:8px 6px;}
QPushButton#libraryKey:hover {background:#681a25; border-color:#ef8656;}
QPushButton#libraryKey:disabled {color:#825758;}
QDialog#drawer{background:#180e15;}
QDialog QLabel#hero{font-size:27px;}
QDialog QWidget#well,QDialog QTreeWidget,QDialog QListWidget {background:#110a11; border:1px solid #48282d;}
QDialog QTreeWidget {font-size:14px;outline:0;alternate-background-color:#1f1017;}
QDialog QTreeWidget::item {height:33px;border:0;}
QDialog QTreeWidget::item:selected {background:#49202b;color:#ffeacf;}
QDialog QHeaderView::section {background:#35151e;color:#edb88d;border:0;padding:7px 5px;font-weight:bold;}
QDialog QCheckBox,QDialog QRadioButton {spacing:9px;padding:5px 2px;}
QDialog QRadioButton:disabled,QDialog QCheckBox:disabled{color:#7e5a59;}
QDialog QListWidget::item {border:0;padding:9px 8px;}
QDialog QListWidget::item:selected{background:#631e28;color:#ffe7ce;}
QDialog QListWidget::item:hover{background:#47202b;}
QDialog QLineEdit {background:#28151d; border:1px solid #5e3033;}
QDialog QLineEdit:focus {border:1px solid #ea7953;}
QDialog QPushButton#primary {background:#c3262c;color:#fff0d7;font-size:15px;border:0;padding:10px 19px;}
QDialog QPushButton#primary:hover {background:#eb3431;}
QDialog QPushButton#primary:disabled {background:#49242a;color:#926b64;}
QDialog QPushButton#ghost {padding:6px 9px;}
QDialog QPushButton#export {font-size:14px;padding:8px 13px;}
QDialog QCheckBox::indicator,QDialog QTreeWidget::indicator,QDialog QRadioButton::indicator{width:14px;height:14px;border:1px solid #a46b50;background:#231319;}
QDialog QRadioButton::indicator{border-radius:8px;}
QDialog QCheckBox::indicator:checked,QDialog QTreeWidget::indicator:checked,QDialog QRadioButton::indicator:checked{background:#ffae64;border:2px solid #713829;width:12px;height:12px;}
QDialog QCheckBox::indicator:hover,QDialog QTreeWidget::indicator:hover,QDialog QRadioButton::indicator:hover{border-color:#ffba79;}
QDialog QTreeWidget::item:selected{background:#542030;}
QToolTip{background:#21121a;color:#ffe4c2;border:1px solid #82463a;}
"""
def line():
    v=QFrame();v.setFixedHeight(1);v.setStyleSheet('background:#573039');return v
def caption(text):
    w=label(text,'small');w.setWordWrap(True);return w
def notify(parent,title,text,confirm=False):
    box=QMessageBox(parent);box.setTextFormat(Qt.PlainText);box.setText(text);box.setWindowTitle(title)
    box.setStandardButtons(QMessageBox.Yes|QMessageBox.No if confirm else QMessageBox.Ok)
    if confirm:box.setDefaultButton(QMessageBox.No)
    return box.exec()==QMessageBox.Yes

class Panel(QDialog):
    def __init__(self,parent,over,title,w,h):
        super().__init__(parent)
        self.setObjectName('drawer');self.setStyleSheet(CSS);self.setWindowTitle('Senko   /   '+title)
        space=self.screen().availableGeometry()
        self.resize(min(w,space.width()-46),min(h,space.height()-68))
        self.outer=layout(self,True,(24,20,24,20),11)
        self.outer.addWidget(label(over,'eyebrow'))
        self.heading=label(title,'hero');self.heading.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.outer.addWidget(self.heading);self.outer.addWidget(line())
    def finish(self,text):
        self.outer.addWidget(line())
        self.actions=layout(None,gap=10);self.outer.addLayout(self.actions)
        self.actions.addStretch()
        self.actions.addWidget(button(t('Cancel','Отмена'),self.reject,'ghost'))
        self.ok=button(text,self.accept,'primary');self.actions.addWidget(self.ok)
        self.ok.setDefault(True)
        for b in self.findChildren(QPushButton):
            if b!=self.ok:b.setAutoDefault(False)
class NameBoard(QWidget):
    """A typesetting preview with the original board and dividers from this install."""
    def __init__(self,db):
        super().__init__()
        self.setFixedSize(236,211)
        self.text=''
        self.setAccessibleName(t('Scoreboard preview','Пример табло'))
        def texture(key):
            try:
                if key in db.assets and db.assets[key]['kind']=='Image':
                    return QPixmap(str(db.preview(key)))
            except (ValueError,KeyError,RuntimeError,OSError):
                pass
            return QPixmap()
        self.board=texture('6e408dfddd37688700000001')
        self.rule=texture('c9bc8cef8c25073600000001')
        self.divider=texture('6163e2f1a618516f00000001')
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHints(QPainter.TextAntialiasing|QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect(),QColor('#170b0e'))
        face=self.rect().adjusted(11,12,-11,-12)
        p.fillRect(face,QColor('#100b10'))
        if not self.board.isNull() and self.board.size()==QSize(1024,1024):
            for x in (1,224):
                p.drawPixmap(QRect(x,1,11,209),self.board,QRect(873,10,76,353))
            for y in (1,199):
                p.drawPixmap(QRect(9,y,218,11),self.board,QRect(6,426,424,63))
            p.drawPixmap(face,self.board,QRect(15,16,318,381))
            p.fillRect(self.rect(),QColor(68,3,12,112))
            p.fillRect(face,QColor(5,0,4,187))
        p.setPen(QColor('#97635b'));p.drawRect(face)
        if not self.divider.isNull():
            p.drawPixmap(QRect(115,22,6,166),self.divider,self.divider.rect())
        else:p.drawLine(118,21,118,189)
        def draw(rect,value,size):
            font=QFont('Georgia');font.setBold(True);font.setPixelSize(size)
            p.setFont(font)
            while size>11 and p.fontMetrics().horizontalAdvance(value)>rect.width():
                size-=1;font.setPixelSize(size);p.setFont(font)
            visible=p.fontMetrics().elidedText(value,Qt.ElideRight,rect.width())
            p.setPen(QColor('#000000'));p.drawText(rect.translated(1,2),Qt.AlignCenter,visible)
            p.setPen(QColor('#fff9ef'));p.drawText(rect,Qt.AlignCenter,visible)
        for x,who,score,total in ((17,self.text,'6','48'),(124,t('YOU','ТЫ'),'2','24')):
            draw(QRect(x,24,95,32),who,18)
            draw(QRect(x,52,95,73),score,62)
            if not self.rule.isNull():p.drawPixmap(QRect(x+8,125,80,10),self.rule,self.rule.rect())
            else:p.drawLine(x+9,127,x+86,127)
            draw(QRect(x,132,95,49),total,34)
        p.end()

class NamePanel(Panel):
    def __init__(self,parent):
        super().__init__(parent,t('CUSTOM ASSETS','СВОИ АССЕТЫ'),t('Character name','Имя персонажа'),688,424)
        db=parent.db
        self.before=db.character_name
        self.default=(t('SENKO','Сенко') if (db.paks/'SenkoSceneMod').is_dir() else t('FEMME','Фамм'))
        content=layout(None,gap=24);self.outer.addLayout(content,1)
        left=layout(None,True,gap=3);content.addLayout(left)
        left.addStretch()
        self.preview=NameBoard(db);left.addWidget(self.preview)
        note=label(t('Scoreboard preview','Пример табло'),'small')
        note.setAlignment(Qt.AlignCenter);left.addWidget(note);left.addStretch()
        right=layout(None,True,gap=8);content.addLayout(right,1)
        right.addStretch()
        title=layout(None);right.addLayout(title)
        heading=label(t('Display name','Имя в игре'))
        title.addWidget(heading);title.addStretch()
        self.counter=label('','small');title.addWidget(self.counter)
        self.edit=QLineEdit();heading.setBuddy(self.edit)
        self.edit.setAccessibleName(heading.text())
        self.edit.setPlaceholderText(t('Default','По умолчанию')+' · '+self.default)
        self.edit.setClearButtonEnabled(True)
        self.edit.setText(self.before or '')
        right.addWidget(self.edit)
        self.hint=caption('');self.hint.setMinimumHeight(55);right.addWidget(self.hint)
        right.addWidget(line())
        right.addWidget(caption(t('Press Play in the launcher to use the change. You can share it in Templates.',
                                  'Нажми «Играть» в лаунчере, чтобы применить имя в игре. Его можно включить в шаблон.')))
        right.addStretch()
        self.finish(t('Apply','Применить'))
        self.restore=button(t('Use default','По умолчанию'),self.edit.clear,'export')
        self.restore.setAutoDefault(False);self.actions.insertWidget(0,self.restore)
        self.edit.textChanged.connect(self.changed);self.changed()
        self.edit.selectAll();self.edit.setFocus()
    def changed(self,*args):
        raw=self.edit.text().strip(' ')
        self.restore.setEnabled(bool(self.edit.text()))
        try:
            self.value=character.clean(raw) if raw else None
            message=t('Used on the scoreboard, in dialogue and in item descriptions in all 15 languages.',
                      'Меняет имя на табло, в репликах и описаниях предметов на всех 15 языках.')
            if self.value and len(self.value)>8:
                message=t('Long names may not fit the in-game scoreboard. A shorter name is easier to read.',
                          'Длинное имя может не поместиться на игровом табло. Попробуй сократить его.')
            if not self.value and self.before:
                message=t('Remove only the custom name. Your other edits will stay installed.',
                          'Вернётся стандартное имя. Остальные замены сохранятся.')
            valid=True
        except ValueError:
            self.value=None;valid=False
            message=t(character.NAME_ERROR,'Введи от 1 до 16 букв или цифр. Можно использовать пробел, точку, апостроф, дефис и подчёркивание.')
        self.preview.text=(self.value or self.default) if valid else '…'
        self.preview.update()
        self.counter.setText(f'{len(self.value or raw)} / {character.MAX_NAME}')
        self.hint.setText(message)
        self.hint.setStyleSheet('' if valid else 'color:#ff8b6a;')
        self.ok.setEnabled(valid and self.value!=self.before)

class BatchPanel(Panel):
    def __init__(self,parent):
        super().__init__(parent,'SENKO    /    PNG   WAV   MP4',t('Batch export','Пакетный экспорт'),564,470)
        self.db=parent.db;visible=parent.visibleKeys()
        mode=parent.mode
        category=[k for k,a in self.db.assets.items() if mode=='All' or a['kind']==mode]
        cat=t('Entire catalog','Весь каталог') if mode=='All' else kind_name(mode)+t(' · entire category',' · вся категория')
        self.choices=[];self.group=QButtonGroup(self)
        self.outer.addWidget(caption(t('Select multiple rows with Ctrl or Shift. Ctrl+A selects the visible list.',
            'Ctrl или Shift выделяют несколько строк. Ctrl+A выделяет весь список на экране.')))
        for name,keys in [(t('Selected','Выбранные'),parent.selectedKeys()),(t('Visible results','С учётом фильтров'),visible),(cat,category)]:
            b=QRadioButton(name+'    ·    '+str(len(keys)));self.group.addButton(b)
            b.setEnabled(bool(keys));self.choices.append((b,keys));self.outer.addWidget(b)
            b.toggled.connect(self.changed)
        self.outer.addWidget(line())
        self.custom=QCheckBox(t('Only custom replacements','Только свои замены'));self.outer.addWidget(self.custom)
        self.custom.toggled.connect(self.changed)
        self.info=caption('');self.outer.addWidget(self.info);self.outer.addStretch()
        self.finish(t('Choose folder…','Выбрать папку…'))
        if parent.edited.isChecked():self.custom.setChecked(True)
        self.choices[0 if len(self.choices[0][1])>1 else 1 if visible else 2][0].setChecked(True)
        self.changed()
    def changed(self,*args):
        if not hasattr(self,'ok'):return
        self.keys=next((keys for btn,keys in self.choices if btn.isChecked()),[])
        if self.custom.isChecked():self.keys=[k for k in self.keys if k in self.db.active_map]
        counts=[(kind_name(kind),sum(self.db.assets[k]['kind']==kind for k in self.keys)) for kind in lib.EXT]
        self.info.setText(('    /    '.join(f'{name}  {n}' for name,n in counts if n) or t('No files selected','Нет файлов для экспорта'))+
            '\n'+t('A new folder keeps the original paths. Existing files stay intact.','Создам новую папку со структурой игры. Старые файлы сохранятся.'))
        self.ok.setEnabled(bool(self.keys))
class ComparePanel(Panel):
    def __init__(self,panel,key):
        self.db=panel.db;self.k=key
        a=self.db.assets[key];self.kind=a['kind']
        super().__init__(panel,'SENKO    /    '+kind_name(self.kind).upper(),short(a['name']),830,615)
        self.original=None;self.incoming=None;self.worker=None
        self.temp=studio.tempfile.TemporaryDirectory(dir=self.db.cache)
        self.player=QMediaPlayer(self);self.sink=QVideoSink(self);self.audio=QAudioOutput(self)
        self.player.setAudioOutput(self.audio);self.player.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self.frame)
        self.player.playbackStateChanged.connect(self.playState)
        self.player.positionChanged.connect(self.clock)
        self.stage=Stage();self.outer.addWidget(self.stage,1)
        self.note=caption(t('Checking the file…','Проверяю файл…'));self.outer.addWidget(self.note)
        row=layout(None,gap=6);self.outer.addLayout(row)
        self.tabs=QButtonGroup(self)
        self.mine=button(t('My edit','Моя замена') if key in self.db.active_map else t('Original','Оригинал'),lambda:self.switch(False),'tab')
        self.author=button(t('Template','Из шаблона'),lambda:self.switch(True),'tab')
        for b in (self.mine,self.author):
            self.tabs.addButton(b);b.setCheckable(True);b.setEnabled(False);row.addWidget(b)
        self.play=button(t('Play','Старт'),self.toggle,'primary')
        self.play.setEnabled(False);self.play.setVisible(self.kind!='Image');row.addWidget(self.play)
        row.addStretch()
        row.addWidget(button(t('Back','Назад'),self.reject,'ghost'))
        self.player.errorOccurred.connect(lambda *a:self.note.setText(self.player.errorString()))
        path=panel.path;spec=panel.spec;dest=Path(self.temp.name)
        def prepare(cb):
            with studio.zipfile.ZipFile(path) as z:
                md.require(studio.manifest_of(self.db,z)==spec,'Template changed. Open it again.')
                part=next(i for i in spec['items'] if i['key']==key)
                target=studio.extract_checked(z,part,dest)
                studio.check_media(a,target)
            return self.db.preview(key,key in self.db.active_map),target
        self.worker=Worker(prepare)
        self.worker.result.connect(self.got);self.worker.failed.connect(self.note.setText)
        self.worker.finished.connect(self.ready);self.worker.start()
    def got(self,paths):self.original,self.incoming=paths
    def ready(self):
        self.worker.deleteLater();self.worker=None
        if self.incoming:
            self.mine.setEnabled(True);self.author.setEnabled(True);self.play.setEnabled(True)
            self.author.setChecked(True);self.switch(True)
    def done(self,result):
        if self.worker is not None:return
        self.player.stop();self.player.setSource(QUrl())
        try:self.temp.cleanup()
        except OSError:pass
        super().done(result)
    def switch(self,incoming):
        self.player.stop();self.player.setSource(QUrl())
        p=self.incoming if incoming else self.original
        try:
            self.stage.showfile(p,self.kind)
            self.note.setText(t('Template preview. Nothing has been installed.','Предпросмотр. Файлы игры не менялись.'))
            if self.kind!='Image':
                self.player.setSource(QUrl.fromLocalFile(str(p)));self.play.setEnabled(True)
        except Exception as e:self.note.setText(str(e));self.play.setEnabled(False)
    def frame(self,f):
        if f.isValid() and self.kind=='Video':
            self.stage.img=f.toImage();self.stage.update()
    def clock(self,ms):
        self.stage.pos=ms/max(1,self.player.duration());self.stage.update()
    def playState(self,*args):self.play.setText(t('Pause','Пауза') if self.player.isPlaying() else t('Play','Старт'))
    def toggle(self):
        if self.player.isPlaying():self.player.pause()
        else:self.player.play()


class TemplatePanel(Panel):
    def __init__(self,parent,path=None,create=False):
        self.create=create
        super().__init__(parent,'SENKO    /    .SENKOMOD',t('Create template','Сохранить шаблон') if create else t('Mod templates','Шаблоны модов'),960 if not create else 810,656)
        self.owner=parent;self.db=parent.db;self.path=None;self.spec=None;self.resultMode='';self.boxes={}
        db=self.db
        body=layout(None,gap=18);self.outer.addLayout(body,1)
        if not create:
            side=QWidget();side.setFixedWidth(220);sl=layout(side,True,gap=9);body.addWidget(side)
            sl.addWidget(button(t('Open .senkomod…','Открыть .senkomod…'),self.openfile,'export'))
            self.saved=QListWidget();self.saved.currentItemChanged.connect(self.pick)
            self.saved.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff);sl.addWidget(self.saved,1)
            self.new=button(t('Create from edits…','Создать из замен…'),lambda:self.end('create'),'libraryKey')
            self.new.setEnabled(bool(db.active_map or db.character_name));sl.addWidget(self.new)
            self.revert=button(t('Undo last template','Отменить шаблон'),lambda:self.end('undo'),'ghost')
            self.revert.setEnabled(studio.can_undo(db));sl.addWidget(self.revert)
        right=layout(None,True,gap=8);body.addLayout(right,1)
        if create:
            meta=layout(None,gap=12);right.addLayout(meta)
            self.title=QLineEdit();self.title.setMaxLength(72);self.title.setPlaceholderText(t('Template name','Название шаблона'))
            self.author=QLineEdit();self.author.setMaxLength(54);self.author.setPlaceholderText(t('Author (optional)','Автор (необязательно)'))
            meta.addWidget(self.title,3);meta.addWidget(self.author,2);self.title.textChanged.connect(self.updateCount)
        else:
            self.title=label('','hero');self.title.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
            self.author=label('','small');self.author.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
            right.addWidget(self.title);right.addWidget(self.author)
        self.hint=caption('');right.addWidget(self.hint)
        self.nameBoardSlot=QWidget()
        self.nameBoardLayout=layout(self.nameBoardSlot)
        self.nameBoardLayout.addStretch()
        self.nameBoard=None
        right.addWidget(self.nameBoardSlot,1)
        self.nameCheck=QCheckBox()
        self.nameCheck.setStyleSheet('QCheckBox {color:#ffca90;font-weight:bold;}')
        self.nameCheck.toggled.connect(self.updateCount);right.addWidget(self.nameCheck)
        self.incoming=None
        self.nav=QWidget();nav=layout(self.nav,gap=5);right.addWidget(self.nav)
        self.find=QLineEdit();self.find.setPlaceholderText(t('Search assets…','Поиск по шаблону…'))
        self.find.textChanged.connect(self.filterRows);nav.addWidget(self.find,1)
        nav.addWidget(button(t('All','Все'),lambda:self.mark(True),'ghost'))
        nav.addWidget(button(t('None','Снять'),lambda:self.mark(False),'ghost'))
        if not create:nav.addWidget(button(t('Skip conflicts','Без конфликтов'),lambda:self.mark(True,True),'ghost'))
        self.tree=QTreeWidget();self.tree.setRootIsDecorated(False);self.tree.setAlternatingRowColors(True)
        self.tree.setHeaderLabels([t('Game asset','Ресурс игры'),t('File','Файл'),t('Type','Тип') if create else t('Action','Действие')])
        self.tree.setUniformRowHeights(True);self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.tree.header().setStretchLastSection(False)
        for n in (0,1):self.tree.header().setSectionResizeMode(n,QHeaderView.Stretch)
        self.tree.header().setSectionResizeMode(2,QHeaderView.Fixed);self.tree.setColumnWidth(2,112)
        self.tree.itemChanged.connect(self.updateCount);right.addWidget(self.tree,1)
        self.total=caption('');right.addWidget(self.total)
        if not create:
            self.compareBtn=button(t('Compare before installing','Сравнить до установки'),self.compare,'libraryKey')
            right.addWidget(self.compareBtn)
            self.tree.itemDoubleClicked.connect(lambda *_:self.compare())
            self.tree.currentItemChanged.connect(lambda cur,*_:self.compareBtn.setEnabled(bool(cur)))
        self.finish(t('Save locally','Сохранить у себя') if create else t('Apply selected','Применить'))
        self.ok.clicked.disconnect();self.ok.clicked.connect(lambda:self.end('save' if create else 'apply'))
        self.share=button(t('Export file…','Экспорт файла…'),lambda:self.end('export'),'export');self.actions.insertWidget(0,self.share)
        if not create:
            self.keep=button(t('Add to library','В библиотеку'),lambda:self.end('keep'),'ghost')
            self.actions.insertWidget(1,self.keep)
            files=sorted(studio.templates(db).glob('*.senkomod'),key=lambda p:p.stat().st_mtime,reverse=True)
            if path:
                path=Path(path);files=[path]+[p for p in files if p!=path]
            for f in files:
                item=QListWidgetItem(self.saved.fontMetrics().elidedText(f.stem,Qt.ElideRight,189))
                item.setToolTip(str(f));item.setData(Qt.UserRole,str(f));self.saved.addItem(item)
            if files:self.saved.setCurrentRow(0)
            else:self.empty(t('Open a .senkomod file or drag one onto the Workshop. You can also save a set of your own replacements.',
                              'Открой файл .senkomod или перетащи его в мастерскую. Здесь можно сохранить свой набор замен.'))
        else:
            self.hint.setText(t('Only checked replacements are included. Keep this template or export a single file to share.',
                                'В шаблон попадут только отмеченные замены. Его можно сохранить в библиотеке или отправить одним файлом.'))
            pick=set(parent.selectedKeys())&set(db.active_map)
            self.offerName(db.character_name)
            self.rows([dict(key=k,name=v['name']) for k,v in db.active_map.items()],pick if len(pick)>1 else set(db.active_map))
            self.title.setFocus()
    def offerName(self,name):
        self.incoming=name
        self.nameCheck.setVisible(bool(name))
        self.nameCheck.setChecked(bool(name and (self.create or not self.db.character_name)))
        if not name:return
        text=t('Character name','Имя персонажа')+'   ·   '+name
        if not self.create and self.db.character_name:
            text+=t('    (current · ','    (сейчас · ')+self.db.character_name+')'
        self.nameCheck.setToolTip(text)
        self.nameCheck.setText(self.nameCheck.fontMetrics().elidedText(text,Qt.ElideRight,540))
    def compare(self):
        item=self.tree.currentItem()
        if not item or item.isHidden() or not self.spec:return
        pop=ComparePanel(self,item.data(0,Qt.UserRole))
        pop.exec();pop.deleteLater()
    def openfile(self):
        name,_=QFileDialog.getOpenFileName(self,t('Open a template','Открыть шаблон'),'','Senko (*.senkomod)')
        if name:
            f=Path(name);it=QListWidgetItem(f.stem);it.setData(Qt.UserRole,str(f));it.setToolTip(str(f))
            self.saved.insertItem(0,it);self.saved.setCurrentItem(it)
    def pick(self,item,*args):
        if not item:return
        self.path=Path(item.data(Qt.UserRole))
        try:
            self.spec=studio.inspect_mod(self.db,self.path)
            obj=self.spec;names=[r['key'] for r in obj['items']]
            fresh=set(names)-set(self.db.active_map)
            title=obj['title'];self.title.setToolTip(title);self.title.setText(self.title.fontMetrics().elidedText(title,Qt.ElideRight,500))
            size=self.path.stat().st_size
            size_label=(str(size)+t(' B',' Б') if size<1024 else
                        f'{size/1024:.1f} KB' if size<1048576 else f'{size/1048576:.2f} MB')
            self.author.setText((obj['author'] or t('No author','Без автора'))+f"   /   Steam {obj['build']}   /   {size_label}")
            self.hint.setText(t('Choose what to install. Existing replacements are unchecked by default. Other assets will stay as they are.',
                            'Отметь, что установить. Текущие замены по умолчанию пропущены. Остальные файлы останутся на месте.'))
            self.offerName(obj.get('character_name'))
            self.rows(obj['items'],fresh)
            self.keep.setEnabled(self.path.parent.resolve()!=studio.templates(self.db).resolve())
        except Exception as ex:self.empty(str(ex))
    def empty(self,text):
        self.spec=None;self.path=None;self.title.setText(t('Your library','Твоя библиотека'));self.author.setText('')
        self.offerName(None)
        self.hint.setText(text);self.keep.setEnabled(False);self.rows([],set())
    def rows(self,rows,pick):
        name_only=bool(self.incoming and not rows)
        self.nameBoardSlot.setVisible(name_only)
        if name_only:
            if self.nameBoard is None:
                self.nameBoard=NameBoard(self.db)
                self.nameBoardLayout.addWidget(self.nameBoard)
                self.nameBoardLayout.addStretch()
            self.nameBoard.text=self.incoming
            self.nameBoard.update()
        self.nav.setVisible(not name_only)
        self.tree.setVisible(not name_only)
        if not self.create:self.compareBtn.setVisible(not name_only)
        if name_only:
            self.hint.setText(t('Name only. Requires Senko Workshop 1.5.1 or newer.',
                                'Только имя. Нужна версия Senko Workshop 1.5.1 или новее.'))
        self.tree.blockSignals(True);self.tree.clear();self.boxes.clear()
        for row in rows:
            k=row['key'];a=self.db.assets[k];conflict=k in self.db.active_map
            action=kind_name(a['kind']) if self.create else (t('Replace','Заменить') if conflict else t('Add','Добавить'))
            item=QTreeWidgetItem([short(a['name']),row['name'],action])
            item.setToolTip(0,a['path']);item.setToolTip(1,row['name'])
            if conflict and not self.create:item.setToolTip(2,t('Current file · ','Сейчас · ')+self.db.active_map[k]['name'])
            item.setForeground(2,QColor('#ffab77' if conflict else '#a8d8a6'))
            item.setData(0,Qt.UserRole,k);item.setCheckState(0,Qt.Checked if k in pick else Qt.Unchecked)
            self.tree.addTopLevelItem(item);self.boxes[k]=item
        self.tree.blockSignals(False);self.filterRows(self.find.text());self.updateCount()
    def mark(self,value,fresh=False):
        if self.incoming and (fresh or not self.find.text()):
            self.nameCheck.setChecked(value and not (fresh and self.db.character_name is not None))
        self.tree.blockSignals(True)
        for k,item in self.boxes.items():
            if fresh or not item.isHidden():item.setCheckState(0,Qt.Checked if value and not (fresh and k in self.db.active_map) else Qt.Unchecked)
        self.tree.blockSignals(False);self.updateCount()
    def filterRows(self,query):
        for k,item in self.boxes.items():
            item.setHidden(query.casefold() not in (' '.join([item.text(0),item.text(1),self.db.assets[k]['path']])).casefold())
        active=self.tree.currentItem()
        if not self.create and (not active or active.isHidden()):
            nxt=next((item for item in self.boxes.values() if not item.isHidden()),None)
            self.tree.setCurrentItem(nxt)
            self.compareBtn.setEnabled(nxt is not None)
        self.updateCount()
    def updateCount(self,*args):
        if not hasattr(self,'ok'):return
        self.keys=[k for k,it in self.boxes.items() if it.checkState(0)==Qt.Checked]
        self.include_name=bool(self.incoming and self.nameCheck.isChecked())
        n=len(self.keys)+int(self.include_name)
        conflicts=sum(k in self.db.active_map for k in self.keys)+int(self.include_name and bool(self.db.character_name))
        hidden=sum(self.boxes[k].isHidden() for k in self.keys)
        count=t('Selected ','Выбрано ')+str(n)+' / '+str(len(self.boxes)+int(bool(self.incoming)))
        if not self.create:count+=t('    ·    To overwrite ','    ·    Перезаписать ')+str(conflicts)
        if hidden:count+=t('    ·    Hidden ','    ·    Скрыто ')+str(hidden)
        self.total.setText(count)
        ok=bool(n and (not self.create or self.title.text().strip()))
        self.ok.setEnabled(ok)
        if hasattr(self,'share'):self.share.setEnabled(ok if self.create else bool(self.spec))
    def end(self,mode):
        self.resultMode=mode;self.accept()


class Window(QWidget):
    def __init__(self,db):
        super().__init__();self.db=db;self.busy=False;self.k=None;self.worker=None;self.mode='All'
        self.setAcceptDrops(True);self.setWindowTitle('Senko 1.5.1   /   '+t('Custom assets','Свои ассеты'))
        self.resize(min(1400,self.screen().availableGeometry().width()-26),min(855,self.screen().availableGeometry().height()-54))
        typefaces();self.setObjectName('workshop');self.setStyleSheet(CSS)
        if (SKIN/'fox.ico').exists():self.setWindowIcon(QIcon(str(SKIN/'fox.ico')))
        self.player=QMediaPlayer(self);self.sink=QVideoSink(self);self.sound=QAudioOutput(self)
        self.player.setAudioOutput(self.sound);self.player.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self.video)
        self.player.positionChanged.connect(self.clock)
        self.player.playbackStateChanged.connect(self.state)
        self.player.errorOccurred.connect(lambda *a:self.status.setText(self.player.errorString()))
        root=layout(self,gap=0)
        self.side=Background('side');self.side.setFixedWidth(354 if RU else 328);root.addWidget(self.side)
        left=layout(self.side,True,(18,9,18,12),9)
        brand=Background('flag');brand.setFixedHeight(103);left.addWidget(brand)
        word=label(t('ASSET WORKSHOP','МАСТЕРСКАЯ'),'eyebrow');word.setAlignment(Qt.AlignCenter);left.addWidget(word)
        self.search=QLineEdit();self.search.setPlaceholderText(t('Find a name or path…','Поиск по имени или пути…'));self.search_timer=QTimer(self);self.search_timer.setSingleShot(True);self.search_timer.setInterval(230)
        self.search_timer.timeout.connect(self.refresh);self.search.textChanged.connect(lambda _:self.search_timer.start())
        left.addSpacing(3);left.addWidget(self.search)
        row=layout(None,gap=0);left.addLayout(row);self.filters=QButtonGroup(self);self.buttons={}
        for mode,word in [('All',t('All','Все'))]+[(k,kind_name(k)) for k in lib.EXT]:
            b=button(word,lambda _,m=mode:self.filter(m),'filter');row.addWidget(b)
            self.filters.addButton(b);self.buttons[mode]=b;b.setCheckable(True);b.setChecked(mode=='All')
        self.edited=button(t('Replaced','Заменённые'),self.refresh);self.edited.setObjectName('repl');self.edited.setCheckable(True);left.addWidget(self.edited)
        self.total=label('','small');left.addWidget(self.total)
        self.list=QListWidget();self.list.setItemDelegate(Entry(self.list));self.list.setMouseTracking(True);self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.list.currentItemChanged.connect(self.pick);left.addWidget(self.list,1)
        self.list.setToolTip(t('Ctrl / Shift · select multiple assets   |   Ctrl+A · select list','Ctrl / Shift · выбрать несколько   |   Ctrl+A · выбрать список'))
        row=layout(None,gap=8);left.addLayout(row)
        self.batch=button(t('Export…','Экспорт…'),self.batchDialog,'libraryKey')
        self.mods=button(t('Templates','Шаблоны'),lambda:self.templatesDialog(),'libraryKey')
        self.mods.setToolTip(t('Create, open or share .senkomod files','Создать, открыть или передать .senkomod'))
        row.addWidget(self.batch,1);row.addWidget(self.mods,1)
        self.nameButton=button(t('Character name','Имя персонажа'),self.nameDialog,'libraryKey')
        self.nameButton.setEnabled(False)
        left.insertWidget(left.count()-1,self.nameButton)
        self.list.itemSelectionChanged.connect(self.countSelection)
        self.shortcuts=[]
        for combo,fn in [('Ctrl+E',self.batchDialog),('Ctrl+O',self.templatesDialog),('Ctrl+F',self.search.setFocus)]:
            shortkey=QShortcut(QKeySequence(combo),self);shortkey.activated.connect(fn);self.shortcuts.append(shortkey)
        self.reset=button(t('Restore all originals','Снять все замены'),self.restore_all,'ghost');left.addWidget(self.reset)
        self.right=named('right');root.addWidget(self.right,1)
        self.stack=QStackedLayout(self.right)
        self.page=Background('page');self.stack.addWidget(self.page)
        detail=layout(self.page,True,(32,26,32,22),11)
        head=layout(None);detail.addLayout(head)
        self.category=label('','eyebrow');head.addWidget(self.category);head.addStretch()
        self.ab=QButtonGroup(self)
        for key,word in [('before',t('Original','Оригинал')),('after',t('Custom','Замена'))]:
            b=button(word,self.preview,'tab');b.setCheckable(True)
            setattr(self,key,b);self.ab.addButton(b);head.addWidget(b)
        self.before.setChecked(True)
        self.hero=label('','hero');self.meta=label('','mono')
        for l in (self.hero,self.meta):
            l.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);detail.addWidget(l)
        self.stage=Stage();detail.addWidget(self.stage,1)
        self.transport=QWidget();row=layout(self.transport)
        self.toggle=button(t('Play','Слушать'),self.play);row.addWidget(self.toggle)
        self.pos=QSlider(Qt.Horizontal);self.pos.setRange(0,10000);self.pos.sliderMoved.connect(self.seek);row.addWidget(self.pos,1)
        self.counter=label('','mono');row.addWidget(self.counter);detail.addWidget(self.transport)
        self.filename=label('','mono');self.filename.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.filename.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);detail.addWidget(self.filename)
        feedback=layout(None,gap=6);detail.addLayout(feedback)
        self.status=label('','small');self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);feedback.addWidget(self.status,1)
        self.reveal=button(t('Open folder','В папку'),self.folder,'ghost');self.reveal.setFixedHeight(28)
        self.reveal.setStyleSheet('padding:2px 6px;color:#ffbe8e');feedback.addWidget(self.reveal);self.reveal.hide()
        row=layout(None);detail.addLayout(row)
        self.save=button(t('Export original','Экспорт оригинала'),self.export)
        self.undo=button(t('Restore','Вернуть'),lambda:self.apply(None),'ghost')
        self.save.setObjectName('export');self.replace=BrushButton(t('Replace asset','Заменить'),self.choose);self.replace.setObjectName('action')
        for b in (self.save,self.undo):row.addWidget(b)
        row.addStretch();row.addWidget(self.replace)
        self.waitpage=Background('wait');self.stack.addWidget(self.waitpage)
        flow=layout(self.waitpage,True,(46,50,35,50),16);flow.addStretch()
        self.working=label('','eyebrow');flow.addWidget(self.working)
        self.step=label('','hero')
        self.step.setMaximumWidth(444)
        self.step.setMinimumHeight(66)
        self.step.setWordWrap(True)
        thisfont=QFont('Georgia');thisfont.setBold(True);thisfont.setPixelSize(28);self.step.setFont(thisfont)
        flow.addWidget(self.step)
        self.bar=Fuse();self.bar.setMaximumWidth(420);self.bar.setTextVisible(False);self.bar.setFixedHeight(28);flow.addWidget(self.bar)
        self.workinfo=label('','mono');self.workinfo.setWordWrap(True);flow.addWidget(self.workinfo)
        self.cancelWork=button(t('Cancel','Отмена'),lambda:self.abort.set(),'export')
        flow.addWidget(self.cancelWork,0,Qt.AlignLeft);self.cancelWork.hide();flow.addStretch()
        self.blank=named('blank');self.stack.addWidget(self.blank);row=layout(self.blank)
        self.blanktext=label(t('No matching assets','Ничего не найдено'),'small');self.blanktext.setWordWrap(True);self.blanktext.setAlignment(Qt.AlignCenter);row.addWidget(self.blanktext)
        self.loading=True
        self.loadStart=time.monotonic()
        self.elapsed=QTimer(self)
        self.elapsed.timeout.connect(self.load_info)
        self.elapsed.start(500)
        self.closing=False
        self.task(lambda cb:db.load(cb,cancel=self.abort),lambda _:self.refresh(),t('READING GAME','ЧТЕНИЕ ИГРЫ'),True,True)
    def load_info(self):
        if not self.loading:return
        minutes,seconds=divmod(int(time.monotonic()-self.loadStart),60)
        build=self.db.build_id
        details=self.db.detail
        self.workinfo.setText(f'{self.bar.value()}%    /    {minutes:02d}:{seconds:02d}    /    Steam {build}\n{details}')
    def closeEvent(self,e):
        if self.loading and self.busy:
            self.closing=True;self.abort.set()
            self.step.setText(t('Stopping scan…','Останавливаю проверку…'))
            e.ignore();return
        if self.busy:e.ignore()
        else:self.stop();e.accept()
    def task(self,fn,done,caption,show=True,cancellable=False):
        if self.busy:return
        self.abort=threading.Event()
        self.cancelWork.setVisible(cancellable);self.cancelWork.setEnabled(True)
        self.reveal.hide()
        self.busy=True;self.hadfocus=self.focusWidget();self.side.setEnabled(False);self.page.setEnabled(False)
        if show:
            self.working.setText(caption);self.stack.setCurrentWidget(self.waitpage);self.progress(1,'Preparing')
        w=self.worker=Worker(fn);self.returned=None;self.problem=''
        w.step.connect(self.progress);w.result.connect(self.success);w.failed.connect(self.failure)
        self.complete=done;w.finished.connect(self.finished);w.start()
    def success(self,result):self.returned=result
    def failure(self,message):self.problem=message
    def finished(self):
        self.worker.deleteLater();self.worker=None;self.cancelWork.hide()
        self.busy=False;self.side.setEnabled(True);self.page.setEnabled(True)
        if self.loading:
            self.elapsed.stop();self.loading=False
            if self.closing or self.problem=='Cancelled':
                self.close();return
        if self.hadfocus:self.hadfocus.setFocus()
        if not self.problem:
            try:self.complete(self.returned);return
            except Exception as e:self.problem=str(e)
        if self.problem.startswith('Story episode is mounted'):
            self.problem=t(self.problem,'Подключён сюжетный эпизод. Закрой игру, дождись отключения эпизода в лаунчере и повтори попытку.')
        elif self.problem.startswith('Senko Launcher is changing'):
            self.problem=t(self.problem,'Лаунчер меняет файлы игры. Повтори попытку через несколько секунд.')
        elif self.problem==character.FORMAT_ERROR:
            self.problem=t(self.problem,'Имя недоступно для этих файлов. Проверь версию PGST и кэш мастерской. Текущие замены сохранены.')
        elif self.problem.startswith('Close the game before changing assets'):
            self.problem=t(self.problem,'Закрой игру перед изменением имени или ресурсов.')
        elif self.problem.startswith(('Missing game package: ', 'Empty game package: ')):
            package=self.problem.split(': ',1)[1].split('. Finish updating',1)[0]
            reason='Пустой файл игры' if self.problem.startswith('Empty') else 'Не найден файл игры'
            self.problem=t(self.problem,f'{reason} {package}. Дождись обновления, проверь целостность файлов PGST в Steam и снова открой Workshop.')
        self.stack.setCurrentWidget(self.page if self.k else self.blank)
        if not self.k:
            self.blanktext.setText(self.problem)
            if self.db.active.is_dir() and not self.db.lock.exists() and self.db.layer_conflict:
                if self.db.pending_layer and self.working.text()!=t('REBUILDING','ПЕРЕСБОРКА'):
                    text=t('PGST has updated. Rebuild your replacements for the new files? Workshop will keep a backup.',
                           'Игра обновилась. Пересобрать замены для новых файлов? Workshop сохранит резервную копию.')
                    if QMessageBox.question(self,'Senko Workshop',text)==QMessageBox.Yes:
                        self.task(lambda cb:studio.migrate_layer(self.db,cb),lambda _:self.refresh(),t('REBUILDING','ПЕРЕСБОРКА'))
                        return
                msg=t('The workshop could not load. Move the custom layer to a backup outside Paks?', 'Мастерская не загрузилась. Перенести свои замены в резервную папку вне Paks?')
                if QMessageBox.question(self,'Senko',self.problem+'\n\n'+msg)==QMessageBox.Yes:
                    try:
                        dst=self.db.park()
                        QMessageBox.information(self,'Senko',t('Saved in ','Сохранено в ')+str(dst))
                        if self.db.assets:self.refresh()
                        else:self.close()
                        return
                    except Exception as e:self.problem=str(e)
        if self.problem=='Cancelled':
            self.status.setText(t('Cancelled','Отменено'));return
        QMessageBox.warning(self,t('Cannot finish','Операция не выполнена'),self.problem)
    def progress(self,n,s):
        ru={'Checking Steam files':'Проверяю файлы Steam','Reading game content · first launch may take several minutes':'Читаю ресурсы игры. Первый запуск займёт несколько минут','Indexing media':'Собираю каталог','Checking video timelines':'Проверяю видео','Checking custom layer':'Проверяю замены','Checking installed assets':'Проверяю текущие ассеты','Matching frame rate and duration':'Подгоняю частоту и длительность','Rebuilding texture levels':'Собираю уровни текстуры','Matching sample rate and channels':'Подгоняю частоту и каналы','Decoding the replacement':'Проверяю декодирование','Preparing the custom layer':'Подготавливаю замены','Packing textures and sound':'Упаковываю текстуры и звук','Packing movie tracks':'Упаковываю видео','Verifying game packages':'Проверяю пакеты','Activating custom layer':'Применяю замены','Ready':'Готово','Preparing':'Подготовка'}
        if self.cancelWork.isVisible() and (self.abort.is_set() or s in ('Preparing the custom layer','Ready')):
            self.cancelWork.setEnabled(False);self.cancelWork.hide()
        ru.update({'Updating the character name':'Меняю имя персонажа',
                   'Packing game assets':'Упаковываю ресурсы',
                   'Verifying updated packages':'Проверяю обновление игры',
                   'Unpacking game assets':'Распаковываю ресурсы',
                   'Unpacking videos':'Распаковываю видео',
                   'Checking the cache':'Проверяю кэш',
                   'Preparing the catalogue':'Готовлю каталог'})
        self.bar.setValue(n);words=t(s,ru.get(s,s))
        # QLabel includes its existing minimum in heightForWidth. Feeding this
        # back on every update also grows the hidden page and the preview.
        if self.step.text()!=words:self.step.setText(words)
        if self.loading:self.load_info();return
        name=self.db.assets[self.k]['name'] if self.k else 'Steam  /  '+self.db.build_id
        self.workinfo.setText(f'{n}%     /     {name}')
    def filter(self,m):
        self.mode=m;self.refresh()
    def refresh(self,*args):
        # A preview can outlast the search debounce. Keep the latest query
        # pending and consume it exactly once after the worker gives back the UI.
        if self.busy:
            if not self.closing:self.search_timer.start()
            return
        self.search_timer.stop()
        self.stop();self.list.blockSignals(True);self.list.clear()
        token=self.search.text().casefold().strip().split()
        custom=self.db.active_map
        self.edited.setText(t('Replaced','Заменённые')+'   ·   '+str(len(custom)))
        self.reset.setEnabled(bool(custom or self.db.character_name))
        self.nameButton.setEnabled(bool(self.db.assets) and not self.db.layer_conflict)
        caption=t('Character name','Имя персонажа')
        if self.db.character_name:caption+='   ·   '+self.db.character_name
        self.nameButton.setToolTip(caption)
        self.nameButton.setText(self.nameButton.fontMetrics().elidedText(caption,Qt.ElideRight,self.side.width()-68))
        pos=0
        for k,a in self.db.assets.items():
            if self.mode!='All' and a['kind']!=self.mode:continue
            if self.edited.isChecked() and k not in custom:continue
            if token and not all(x in (a['path']+' '+short(a['name'])).casefold() for x in token):continue
            if k==self.k:pos=self.list.count()
            item=QListWidgetItem(short(a['name']));item.setData(Qt.UserRole+1,a['kind']);item.setData(Qt.UserRole+2,k in custom)
            item.setToolTip(a['path']);item.setData(Qt.UserRole,k)
            self.list.addItem(item)
        self.list.blockSignals(False)
        n=self.list.count();self.total.setText(f'{n:,}  /  {len(self.db.assets):,}   '+t('game assets','ресурсов игры'))
        if n:self.list.setCurrentRow(pos,QItemSelectionModel.ClearAndSelect)
        else:
            self.k=None;self.stack.setCurrentWidget(self.blank)
            self.blanktext.setText(t('No matching assets','Ничего не найдено'))
        self.countSelection()
    def pick(self,item,*args):
        if not item or self.busy:return
        self.k=item.data(Qt.UserRole);custom=self.k in self.db.active_map
        self.after.setEnabled(custom);self.undo.setEnabled(custom)
        (self.after if custom else self.before).setChecked(True)
        self.preview()
    def preview(self):
        if not self.k or self.busy:return
        self.stop();k=self.k;a=self.db.assets[k];kind=a['kind'];custom=self.after.isChecked()
        self.stack.setCurrentWidget(self.page)
        self.category.setText(kind_name(kind).upper()+'    /    '+a['fmt'].upper())
        self.hero.setText(self.hero.fontMetrics().elidedText(short(a['name']),Qt.ElideRight,max(300,self.right.width()-72)))
        self.hero.setToolTip(a['name'])
        info=[]
        if 'w' in a:info.append(f"{a['w']} × {a['h']}")
        if 'depth' in a:info.append(f"{a['depth']} "+t('layers','слоёв') if a['depth']>1 else 'PNG')
        if 'fps' in a:info.append(a['fps']+' fps')
        if 'seconds' in a:info.append(f"{a['seconds']:.2f} s")
        if a.get('sr'):info.append(f"{a['sr']} Hz  {a['channels']} ch")
        self.meta.setText('    /    '.join(info))
        name=self.db.active_map[k]['name'] if custom else a['path'].split('Content/')[-1]
        self.filename.setText(self.filename.fontMetrics().elidedText(name,Qt.ElideLeft,max(300,self.page.width()-72)));self.filename.setToolTip(name)
        self.transport.setVisible(kind!='Image')
        self.status.setToolTip('');self.status.setText(t('Loading…','Загрузка…'));self.stage.img=None;self.stage.wave=None;self.stage.update()
        self.task(lambda cb:self.db.preview(k,custom),self.display,'',False)
    def display(self,path):
        a=self.db.assets[self.k];kind=a['kind']
        self.stage.showfile(path,kind)
        if kind!='Image':
            self.player.setSource(QUrl.fromLocalFile(str(path)));self.clock(0);self.state()
        self.status.setText({'Image':t('Images are resized to the original canvas. Keep transparency.','Подгонка под размер оригинала. Сохраняйте прозрачность.'),
            'Audio':t('Longer audio is trimmed. Shorter audio ends in silence.','Длинный звук обрезается, короткий дополняется тишиной.'),
            'Video':t('Speed adjusts to the original duration. A silent file keeps the original soundtrack.','Скорость подгоняется под хронометраж. Для немого видео сохраняется родной звук.')}[kind] if a.get('depth',1)==1 else t('Use the exported vertical sheet at its original dimensions.','Используйте вертикальный лист оригинального размера.'))
    def video(self,f):
        if f.isValid() and self.k and self.db.assets[self.k]['kind']=='Video' and not self.player.source().isEmpty():
            self.stage.img=f.toImage();self.stage.update()
    def clock(self,x):
        if not self.k:return
        dur=self.player.duration() or round(self.db.assets[self.k].get('seconds',0)*1000)
        self.stage.pos=x/max(1,dur);self.stage.update()
        if not self.pos.isSliderDown():self.pos.setValue(round(10000*self.stage.pos))
        self.counter.setText(stamp(x)+' / '+stamp(dur))
    def state(self,*args):
        self.toggle.setText(t('Pause','Пауза') if self.player.isPlaying() else t('Play','Старт'))
    def play(self):
        if self.player.isPlaying():self.player.pause()
        else:self.player.play()
    def seek(self,n):self.player.setPosition(round(n*self.player.duration()/10000))
    def stop(self):
        self.player.stop();self.player.setSource(QUrl())
    def visibleKeys(self):
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())]
    def selectedKeys(self):
        return [item.data(Qt.UserRole) for item in self.list.selectedItems()]
    def countSelection(self):
        if not hasattr(self,'batch'):return
        n=len(self.list.selectedItems())
        self.batch.setText(t('Export','Экспорт')+('  ·  '+str(n) if n>1 else '…'))
        if self.k:self.save.setText(t('Export selected','Экспорт выбранных') if n>1 else t('Export original','Экспорт оригинала'))
    def reportFile(self,p):
        self.stack.setCurrentWidget(self.page if self.k else self.blank)
        self.resultPath=Path(p)
        self.reveal.show()
        if self.k:
            self.status.setText(t('Saved · ','Сохранено · ')+self.resultPath.name)
            self.status.setToolTip(str(self.resultPath))
        else:self.blanktext.setText(t('Saved · ','Сохранено · ')+str(self.resultPath))
    def folder(self):
        p=getattr(self,'resultPath',None)
        if p:QDesktopServices.openUrl(QUrl.fromLocalFile(str(p if p.is_dir() else p.parent)))
    def batchDialog(self):
        if self.busy or not self.db.assets:return
        panel=BatchPanel(self)
        if panel.exec()!=QDialog.Accepted:return
        directory=QFileDialog.getExistingDirectory(self,t('Export to folder','Папка для экспорта'))
        if not directory:return
        keys=panel.keys;custom=panel.custom.isChecked()
        self.player.pause()
        self.task(lambda cb:studio.export_many(self.db,keys,directory,cb,custom=custom,cancel=self.abort),
                  self.reportFile,t('EXPORTING ASSETS','ЭКСПОРТ РЕСУРСОВ'),cancellable=True)
    def nameDialog(self):
        if self.busy or not self.db.assets or self.db.layer_conflict:return
        self.player.pause()
        panel=NamePanel(self)
        try:
            if panel.exec()!=QDialog.Accepted or not panel.ok.isEnabled():return
            value=panel.value
        finally:panel.deleteLater()
        self.stop()
        self.task(lambda cb:self.db.change(character_name=value,progress=cb),
                  lambda _:self.refresh(),t('CHARACTER NAME','ИМЯ ПЕРСОНАЖА'))
    def templatesDialog(self,path=None,create=False):
        if self.busy:return
        self.player.pause()
        if not self.db.assets:
            self.blanktext.setText(t('Load a supported Steam build first.','Сначала загрузи поддерживаемую сборку Steam.'));return
        panel=TemplatePanel(self,path,create)
        if panel.exec()!=QDialog.Accepted:return
        mode=panel.resultMode;spec=panel.spec;path=panel.path;keys=panel.keys[:];include_name=panel.include_name
        if mode=='create':return self.templatesDialog(create=True)
        if mode=='undo':
            if notify(self,'Senko',t('Restore the set in use before this template?','Вернуть набор замен, который был до установки шаблона?'),True):
                self.stop()
                self.task(lambda cb:studio.undo_mod(self.db,cb),lambda _:self.refresh(),t('RESTORING SET','ВОЗВРАТ НАБОРА'))
            return
        if mode=='apply':
            n=sum(k in self.db.active_map for k in keys)+int(include_name and bool(self.db.character_name))
            if n and not notify(self,'Senko',t(f'Replace {n} existing edits? The previous set can be restored from Templates.',
                                f'Заменить текущие файлы ({n})? Предыдущий набор можно вернуть в разделе «Шаблоны».'),True):return
            self.stop()
            def applied(_):
                if keys:
                    self.edited.setChecked(True);self.mode='All';self.buttons['All'].setChecked(True)
                    self.search.clear();self.search_timer.stop();self.k=keys[0]
                self.refresh()
            self.task(lambda cb:studio.apply_mod(self.db,path,spec,keys,cb,self.abort,include_name=include_name),applied,t('APPLYING TEMPLATE','УСТАНОВКА ШАБЛОНА'),cancellable=True)
            return
        dst=None
        if mode=='export':
            name=panel.title.text() if create else spec['title']
            dst,_=QFileDialog.getSaveFileName(self,t('Export template','Экспорт шаблона'),studio.file_stem(name)+studio.SUFFIX,'Senko (*.senkomod)')
            if not dst:return
        if create:
            title=panel.title.text();author=panel.author.text()
            self.task(lambda cb:studio.save_mod(self.db,keys,title,author,dst,cb,self.abort,include_name=include_name),self.reportFile,
                      t('SAVING TEMPLATE','СОХРАНЕНИЕ ШАБЛОНА'),cancellable=True)
        else:
            self.task(lambda cb:studio.copy_mod(self.db,path,dst),self.reportFile,t('COPYING TEMPLATE','КОПИРОВАНИЕ ШАБЛОНА'))
    def dragEnterEvent(self,e):
        urls=e.mimeData().urls()
        if not self.busy and len(urls)==1 and urls[0].isLocalFile() and urls[0].toLocalFile().lower().endswith(studio.SUFFIX):
            e.acceptProposedAction()
    def dropEvent(self,e):
        urls=e.mimeData().urls()
        if not self.busy and len(urls)==1 and urls[0].isLocalFile() and urls[0].toLocalFile().lower().endswith(studio.SUFFIX):
            e.acceptProposedAction();path=Path(urls[0].toLocalFile())
            QTimer.singleShot(0,lambda:self.templatesDialog(path=path))


    def choose(self):
        kind=self.db.assets[self.k]['kind']
        ext={'Video':'*.mp4 *.mov *.webm *.mkv *.avi *.m4v','Audio':'*.wav *.mp3 *.flac *.m4a *.aac *.ogg *.opus','Image':'*.png *.tga *.jpg *.jpeg *.webp *.bmp *.tif *.tiff'}[kind]
        path,_=QFileDialog.getOpenFileName(self,t('Replace asset','Заменить ресурс'),'',kind_name(kind)+' ('+ext+')')
        if path:self.apply(Path(path))
    def apply(self,path):
        self.stop();k=self.k
        self.task(lambda progress:self.db.change(k,path,progress),lambda _:self.refresh(),
                  t('REPLACING ASSET','ЗАМЕНА РЕСУРСА') if path else t('RESTORING ORIGINAL','ВОССТАНОВЛЕНИЕ'))
    def restore_all(self):
        if QMessageBox.question(self,'Senko',t('Remove all Workshop replacements and reset the character name?',
                                             'Снять все замены мастерской и сбросить имя персонажа?'))==QMessageBox.Yes:
            self.stop();self.edited.setChecked(False)
            self.task(lambda p:self.db.change(progress=p),lambda _:self.refresh(),t('RESTORING ORIGINALS','ВОССТАНОВЛЕНИЕ'))
    def export(self):
        if len(self.selectedKeys())>1:return self.batchDialog()
        a=self.db.assets[self.k];ext=lib.EXT[a['kind']]
        f,_=QFileDialog.getSaveFileName(self,t('Export original','Экспорт оригинала'),a['name']+ext,f'{ext[1:].upper()} (*{ext})')
        if f:self.task(lambda p:self.db.export(a['key'],f),self.reportFile,t('EXPORTING ORIGINAL','ЭКСПОРТ'))

def main():
    global RU
    parser=argparse.ArgumentParser();parser.add_argument('--game');parser.add_argument('--lang',default='1');parser.add_argument('--cache')
    args=parser.parse_args();RU=args.lang in ('0','ru')
    app=QApplication(sys.argv);app.setStyle('Fusion')
    game=args.game
    if not game or not (Path(game)/md.GAME/'Content'/'Paks').exists():
        game=QFileDialog.getExistingDirectory(None,t('Choose the Steam game folder','Выберите папку игры в Steam'))
    if not game:return
    win=Window(lib.Library(game,args.cache));win.show()
    if __name__=='__main__':instance.attach(win)
    sys.exit(app.exec())
if __name__=='__main__':main()
