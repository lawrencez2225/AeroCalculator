"""Desktop design tokens, reusable controls, and the model gallery."""
from __future__ import annotations
from dataclasses import dataclass
import sys

from PySide6.QtCore import Qt, QSize, QRectF, QPointF
from PySide6.QtGui import QFont, QPainter, QColor, QPainterPath, QLinearGradient, QPalette
from PySide6.QtWidgets import (
    QApplication, QWidget, QFrame, QLabel, QPushButton, QHBoxLayout, QVBoxLayout,
    QGridLayout, QScrollArea, QSizePolicy, QAbstractSpinBox, QComboBox, QLineEdit,
)
from .art import icon, draw_illustration, pen, tint, arrow, line
from .config import MODULES
from .core import tr


# Logical pixels shared by single-line inputs and result pickers.
FIELD_WIDTH = 180
FIELD_HEIGHT = 32


@dataclass(frozen=True)
class Theme:
    bg: str
    paper: str
    field: str
    ink: str
    muted: str
    border: str
    accent: str
    hover: str
    warning: str
    danger: str
    dark: bool


DAY = Theme("#EFF4F7","#FFFFFF","#F5F8FA","#142F46","#526B80","#DCE5EB","#087D79","#E1F4F1","#AC5A10","#B03843",False)
NIGHT = Theme("#102030","#192C3D","#122435","#EBF3FC","#9DB6C9","#30475B","#5ADBCD","#173F48","#FFBC7B","#FF929B",True)


def app_style(theme, lang):
    app = QApplication.instance()
    font = QFont(app.font())
    if sys.platform == "win32":
        font.setFamilies((["Microsoft YaHei UI","Segoe UI"] if lang=="zh" else ["Segoe UI","Microsoft YaHei UI"]))
    elif sys.platform == "darwin":
        font.setFamilies(["PingFang SC","Helvetica Neue"] if lang=="zh" else ["Helvetica Neue","PingFang SC"])
    font.setPixelSize(14)
    app.setFont(font)
    t=theme
    palette=app.palette()
    for name, color in (("Window",t.bg),("WindowText",t.ink),("Base",t.paper),("Text",t.ink),
                        ("AlternateBase",t.field),("ButtonText",t.ink),("Button",t.paper),
                        ("Highlight","#087D79"),("HighlightedText","#FFFFFF"),("Link",t.accent),
                        ("ToolTipBase",t.ink),("ToolTipText",t.paper)):
        palette.setColor(getattr(QPalette.ColorRole,name),QColor(color))
    app.setPalette(palette)
    app.setStyleSheet(f"""
        QWidget {{color:{t.ink};font-size:14px;selection-background-color:#087D79;selection-color:white;}}
        QMainWindow, QDialog, QWidget#base {{background:{t.bg};}}
        QLabel, QWidget#clear, QScrollArea, QStackedWidget, QTabWidget, QSplitter {{background:transparent; border:0;}}
        QFrame#paper, QWidget#paper {{background:{t.paper};border:1px solid {t.border};border-radius:12px;}}
        QFrame#flat, QWidget#flat {{background:{t.paper};border:0;}}
        QFrame#inset {{background:{t.field}; border:0; border-radius:9px;}}
        QFrame#top {{background:{t.paper};border-bottom:1px solid {t.border};}}
        QFrame#bottom {{background:{t.paper};border-top:1px solid {t.border};}}
        QFrame#rule {{background:{t.border};border:0;}}
        QFrame#rail {{background:#0F2639;border:0;}}
        QLabel#wordmark {{color:#F2FAFF;font-size:18px;font-weight:650;}}
        QLabel#group {{color:#89A4B6;font-size:12px;font-weight:600;}}
        QLabel#muted {{color:{t.muted};font-size:13px;}}
        QLabel#caption {{color:{t.muted};font-size:12px;}}
        QLabel#strong {{font-weight:600;}}
        QLabel#h1 {{font-size:22px;font-weight:650;}}
        QLabel#h2 {{font-size:16px;font-weight:650;}}
        QLabel#accent {{color:{t.accent};font-weight:600;}}
        QLabel#warning {{color:{t.warning}; font-size:13px;}}
        QLabel#err {{color:{t.danger}; font-size:13px;}}
        QLabel#metric {{font-size:21px;font-weight:650;}}
        QLabel#chip {{color:{t.accent};background:{t.hover};font-size:12px;font-weight:600;
                       border-radius:5px;padding:3px 7px;}}
        QPushButton {{border:1px solid {t.border}; padding:0 11px; min-height:32px;
                     border-radius:7px; background:{t.paper};font-weight:500;}}
        QPushButton:hover,QPushButton:focus {{border-color:{t.accent}; color:{t.accent};}}
        QPushButton:pressed {{background:{t.hover};}}
        QPushButton:disabled {{color:{t.muted};background:{t.field};border-color:{t.border};}}
        QPushButton#primary {{color:white; background:#087D79;border:1px solid #087D79;font-weight:600;}}
        QPushButton#primary:hover,QPushButton#primary:focus {{background:#086862;border-color:#095F5E;}}
        QPushButton#primary:disabled {{background:{t.border};border-color:{t.border};color:{t.muted};}}
        QPushButton#danger {{color:{t.danger};border-color:{t.danger};}}
        QPushButton#nav,QPushButton#active {{border:0;background:transparent;color:#BDD0DE;
            padding-left:12px;padding-right:5px; text-align:left; font-size:14px; border-radius:7px;}}
        QPushButton#nav:hover,QPushButton#nav:focus {{background:#1B384D;color:white;}}
        QPushButton#active {{color:#83E9D9;background:#154351;font-weight:600;}}
        QPushButton#caseRun {{color:#A9C1D0;background:transparent;border:0;
            margin-left:20px;border-left:1px solid #426273;border-radius:0;min-height:24px;
            padding:0 0 0 14px;text-align:left;font-size:12px;}}
        QPushButton#caseRun:hover,QPushButton#caseRun:focus {{background:#1B384D;color:white;}}
        QPushButton#caseRun:checked {{color:#83E9D9;border-left:2px solid #54CDBE;}}
        QPushButton#quiet,QPushButton#link,QPushButton#tab,QPushButton#chosen {{
            border:0;background:transparent;padding:0 8px; min-height:30px;}}
        QPushButton#quiet:hover,QPushButton#quiet:focus,QPushButton#link:hover,QPushButton#tab:hover
                 {{background:{t.field};color:{t.accent};}}
        QPushButton#link {{color:{t.accent};font-weight:600;text-align:left;}}
        QPushButton#tab {{color:{t.muted};font-size:13px;}}
        QPushButton#chosen {{font-size:13px;font-weight:600;background:{t.paper};color:{t.accent};
            border:1px solid {t.border}; border-radius:6px;}}
        QPushButton#fold {{text-align:left;color:{t.accent};background:{t.hover};border:0;}}
        QPushButton::menu-indicator {{image:none;width:0;}}
        QMenu {{background:{t.paper};border:1px solid {t.border};padding:5px;}}
        QMenu::item {{padding:7px 24px 7px 12px; border-radius:5px;}}
        QMenu::item:selected {{background:{t.hover};color:{t.accent};}}
        QMenu::item:disabled {{color:{t.muted};}}
        QMenu::separator {{height:1px;background:{t.border};margin:4px;}}
        QToolTip {{border:0; color:{t.paper};background:{t.ink};padding:6px;}}
        QLineEdit,QComboBox,QDoubleSpinBox,QSpinBox,QPlainTextEdit,QTextEdit,QTextBrowser {{
            border:1px solid {t.border};border-radius:6px;min-height:30px;padding:0 7px;background:{t.field};}}
        QComboBox {{padding-right:17px;}}
        QComboBox::drop-down {{width:20px;border:0;}}
        QComboBox:focus,QLineEdit:focus,QSpinBox:focus,QDoubleSpinBox:focus {{
            border-color:{t.accent};background:{t.paper};}}
        QLineEdit[invalid="true"] {{border:1px solid {t.danger};}}
        QAbstractItemView {{outline:0; background:{t.paper};alternate-background-color:{t.field};
            gridline-color:{t.border}; selection-background-color:{t.hover};selection-color:{t.ink};
            border:1px solid {t.border};border-radius:5px;}}
        QAbstractItemView::item {{min-height:25px;padding:2px 4px;}}
        QAbstractItemView::item:hover {{background:{t.hover};}}
        QHeaderView::section {{background:{t.field};color:{t.muted};padding:6px;border:0;
                              border-bottom:1px solid {t.border};font-size:12px;font-weight:600;}}
        QTabWidget::pane {{border:0;border-top:1px solid {t.border}; background:{t.paper};}}
        QTabBar::tab {{padding:10px 13px; border-bottom:2px solid transparent;color:{t.muted};font-size:13px;}}
        QTabBar::tab:selected {{font-weight:600;color:{t.accent};border-bottom-color:{t.accent};}}
        QTabBar::tab:hover {{color:{t.accent};}}
        QProgressBar {{border:0;background:{t.border}; border-radius:3px; max-height:6px;}}
        QProgressBar::chunk {{border-radius:3px;background:#139991;}}
        QScrollBar:vertical {{background:transparent;width:11px;margin:0;}}
        QScrollBar:horizontal {{background:transparent;height:11px;margin:0;}}
        QScrollBar::handle {{background:{t.border};border-radius:4px;min-height:24px;min-width:24px;}}
        QScrollBar::handle:hover {{background:{t.muted};}}
        QScrollBar::add-line,QScrollBar::sub-line {{width:0;height:0;}}
        QScrollBar::add-page,QScrollBar::sub-page {{background:transparent;}}
        QSplitter::handle {{background:transparent;}}
    """)


def box(kind="clear", *, horizontal=False, margin=0, gap=8, grid=False):
    w=QFrame()
    w.setObjectName(kind)
    layout=(QGridLayout if grid else QHBoxLayout if horizontal else QVBoxLayout)(w)
    layout.setSpacing(gap)
    if isinstance(margin,int):
        margin=(margin,)*4
    layout.setContentsMargins(*margin)
    return w, layout


def label(text, role="", wrap=False):
    w=QLabel(str(text))
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setObjectName(role)
    w.setWordWrap(wrap)
    w.setMinimumWidth(0)
    w.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
    return w


def entry(text=""):
    control=QLineEdit(text)
    control.setFixedSize(FIELD_WIDTH,FIELD_HEIGHT)
    return control


def button(text, callback=None, role="", glyph="", color=None, tip=""):
    b=QPushButton(text)
    b.setObjectName(role)
    if glyph:
        color = color or ("white" if role=="primary" else "#68899D")
        b.setIcon(icon(glyph, color))
        b.setIconSize(QSize(18,18))
    if callback:
        b.clicked.connect(lambda checked=False:callback())
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(tip)
    if not text and glyph:
        b.setFixedWidth(32)
    b.setAutoDefault(False)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def scroll(child):
    s=QScrollArea()
    s.setWidgetResizable(True)
    s.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    s.setWidget(child)
    return s


def divider():
    w=QFrame()
    w.setObjectName("rule")
    w.setFixedHeight(1)
    return w


class Choice(QComboBox):
    """Do not let scrolling a long form silently change physical settings."""
    def wheelEvent(self,event):
        event.ignore()

    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(pen("#7390A4",1.4))
        x,y=self.width()-14,self.height()/2
        line(p,(x-4,y-2),(x,y+2),(x+4,y-2))
        p.end()


class ResultChoice(Choice):
    """Use the input size unless two selectors share a narrow plot toolbar."""
    def __init__(self):
        super().__init__()
        self.setFixedHeight(FIELD_HEIGHT)
        self.setMaximumWidth(FIELD_WIDTH)
        self.setSizePolicy(QSizePolicy.Policy.Preferred,QSizePolicy.Policy.Fixed)
        self.currentTextChanged.connect(self.setToolTip)

    def sizeHint(self):
        return QSize(FIELD_WIDTH,FIELD_HEIGHT)

    def minimumSizeHint(self):
        return QSize(64,FIELD_HEIGHT)

    def showPopup(self):
        # Long scientific labels remain available even in a narrow splitter.
        metrics=self.fontMetrics()
        needed=max((metrics.horizontalAdvance(self.itemText(i)) for i in range(self.count())),default=0)
        self.view().setMinimumWidth(max(self.width(),needed+44))
        super().showPopup()


class ModelCard(QPushButton):
    def __init__(self, key, lang, theme, callback):
        super().__init__()
        self.key, self.lang, self.theme = key, lang, theme
        self.title, self.desc = [tr(s,lang) for s in MODULES[key]]
        self.setAccessibleName(self.title)
        self.setMinimumSize(220,144)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(lambda:callback(key))

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t=self.theme
        w,h=self.width(),self.height()
        hot=self.underMouse() or self.hasFocus()
        p.setBrush(QColor(t.paper))
        p.setPen(pen(t.accent if hot else t.border,1.5 if hot else 1))
        p.drawRoundedRect(QRectF(1,1,w-2,h-2),12,12)
        accent = (("#54D5C7" if t.dark else "#008C86") if self.key in ("airfoil","wing","flow")
                  else ("#77B7FF" if t.dark else "#3476B5") if self.key in ("fan","jet","engine")
                  else ("#EFA66B" if t.dark else "#CC6B2A"))
        margin=18
        font=QFont(self.font())
        font.setWeight(QFont.Weight.DemiBold)
        font.setPixelSize(12)
        p.setFont(font)
        tag = dict(airfoil="XFOIL",wing="AVL",cycle="CoolProp",flow="M  /  T₀  /  P₀",
                   nozzle="A  /  V  /  M",jet="Turbojet",fan="Turbofan",engine="Cantera",verify="75 checks")[self.key]
        p.setPen(pen(accent))
        p.drawText(QPointF(margin,28),tag)
        bounds = QRectF(w*.40,5,w*.56,min(h-76,105))
        draw_illustration(p,bounds,self.key,t)
        font.setPixelSize(19 if w>300 else 17)
        p.setFont(font)
        p.setPen(pen(t.ink))
        p.drawText(QPointF(margin,h-58),self.title)
        font.setWeight(QFont.Weight.Normal)
        font.setPixelSize(13)
        p.setFont(font)
        p.setPen(pen(t.muted))
        p.drawText(QRectF(margin,h-48,w-margin*2,42),int(Qt.TextFlag.TextWordWrap),self.desc)
        p.setPen(pen(t.accent if hot else t.muted,1.6))
        arrow(p,w-41,h-65,w-22,h-65,6)
        p.end()

    def enterEvent(self, event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super().leaveEvent(event)
