"""Resolution-independent Qt instruments and engineering schematics."""
from __future__ import annotations

from functools import lru_cache
import math

from PySide6.QtCore import QPointF as P, QRectF as R, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF


def tint(color, alpha=255):
    c = QColor(color)
    c.setAlpha(alpha)
    return c


def pen(color, width=1.6, dash=False):
    return QPen(QColor(color), width,
                Qt.PenStyle.DashLine if dash else Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def poly(*pts):
    return QPolygonF([P(*xy) for xy in pts])


def line(p, *pts):
    p.drawPolyline(poly(*pts))


def arrow(p, x, y, a, b, size=4):
    p.drawLine(P(x,y), P(a,b))
    q = math.atan2(b-y, a-x)
    line(p, (a-size*math.cos(q-.52), b-size*math.sin(q-.52)), (a,b),
         (a-size*math.cos(q+.52), b-size*math.sin(q+.52)))


def logo(size=128, tile=True):
    pm = QPixmap(size,size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size/64, size/64)
    p.setPen(Qt.PenStyle.NoPen)
    if tile:
        g = QLinearGradient(12,0,58,64)
        g.setColorAt(0,"#12617A")
        g.setColorAt(1,"#082438")
        p.setBrush(g)
        p.drawRoundedRect(R(1,1,62,62),15,15)
        p.translate(5,5)
        p.scale(.84,.84)
    p.setBrush(QColor("#46DAC9"))
    p.drawPolygon(poly((2,52),(36,8),(44,8),(24,41)))
    p.setBrush(QColor("#E7FBFD"))
    p.drawPolygon(poly((37,23),(45,8),(62,53),(49,48),(44,34),(29,38)))
    p.setBrush(QColor("#80F0DF"))
    p.drawPolygon(poly((2,55),(46,40),(47,45),(29,50)))
    p.end()
    return pm


PATHS = {
    "plus":[[(5,12),(19,12)],[(12,5),(12,19)]],
    "open":[[(3,18),(3,5),(9,5),(11,8),(20,8),(20,11)],[(3,19),(6,11),(22,11),(19,19),(3,19)]],
    "save":[[(4,4),(17,4),(20,7),(20,20),(4,20),(4,4)],[(8,4),(8,10),(16,10),(16,4)],[(8,20),(8,14),(16,14),(16,20)]],
    "export":[[(12,15),(12,3)],[(7,8),(12,3),(17,8)],[(4,13),(4,20),(20,20),(20,13)]],
    "import":[[(12,3),(12,15)],[(7,10),(12,15),(17,10)],[(4,13),(4,20),(20,20),(20,13)]],
    "next":[[(5,12),(19,12)],[(13,6),(19,12),(13,18)]],
    "back":[[(19,12),(5,12)],[(11,6),(5,12),(11,18)]],
    "chevron":[[(9,6),(15,12),(9,18)]],
    "chevdown":[[(6,9),(12,15),(18,9)]],
    "check":[[(4,12),(10,18),(20,6)]],
    "tasks":[[(3,6),(5,8),(8,4)],[(12,6),(21,6)],[(3,15),(5,17),(8,13)],[(12,15),(21,15)]],
    "cycle":[[(5,18),(5,10),(15,4),(19,13),(5,18)],[(14,6),(14,15)]],
    "wing":[[(2,17),(10,6),(13,5),(22,12),(21,15),(12,11),(5,19),(2,17)],[(10,6),(12,11)]],
    "flow":[[(3,6),(14,6),(12,4)],[(3,12),(20,12),(17,9)],[(3,18),(14,18),(12,16)]],
    "nozzle":[[(3,5),(8,5),(16,9),(21,9)],[(3,19),(8,19),(16,15),(21,15)],[(3,12),(20,12)]],
    "jet":[[(2,7),(7,7),(13,5),(19,7),(20,11),(16,12),(20,14),(19,17),(12,19),(7,17),(2,17),(5,12),(2,7)],[(9,8),(9,16)]],
    "fan":[[(3,5),(12,5),(15,8),(7,9),(7,15),(15,16),(12,19),(3,19),(3,5)],[(9,12),(22,12)]],
    "engine":[[(3,5),(12,5),(19,8),(20,11),(16,12),(20,13),(19,16),(12,19),(3,19),(3,5)],[(7,5),(7,19)],[(10,9),(10,15)],[(13,9),(13,15)]],
    "verify":[[(12,3),(20,6),(19,15),(16,19),(12,21),(8,19),(5,15),(4,6),(12,3)],[(8,12),(11,15),(16,9)]],
    "resources":[[(3,8),(12,3),(21,8),(12,13),(3,8)],[(3,12),(12,17),(21,12)],[(3,16),(12,21),(21,16)]],
    "compare":[[(3,20),(3,9),(8,9),(8,20),(3,20)],[(11,20),(11,4),(16,4),(16,20),(11,20)],[(19,20),(19,12),(22,12),(22,20)]],
    "settings":[[(3,6),(9,6)],[(13,6),(21,6)],[(3,12),(14,12)],[(18,12),(21,12)],[(3,18),(6,18)],[(10,18),(21,18)]],
    "history":[[(3,4),(3,10),(9,10)],[(12,7),(12,12),(16,15)]],
    "restart":[[(4,4),(4,10),(10,10)]],
    "help":[[(12,16),(12,16.8)]],
    "fit":[[(3,9),(3,4),(8,4)],[(16,4),(21,4),(21,9)],[(3,15),(3,20),(8,20)],[(16,20),(21,20),(21,15)]],
    "zoom":[[(15,15),(21,21)],[(7,10),(13,10)],[(10,7),(10,13)]],
    "pan":[[(3,12),(21,12)],[(12,3),(12,21)],[(6,9),(3,12),(6,15)],[(18,9),(21,12),(18,15)],[(9,6),(12,3),(15,6)],[(9,18),(12,21),(15,18)]],
}


@lru_cache(maxsize=240)
def icon(key, color="#3E5B70", size=18):
    img = QPixmap(size*2,size*2)
    img.fill(Qt.GlobalColor.transparent)
    p=QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size/12,size/12)
    p.setPen(pen(color,1.75))
    for coords in PATHS.get(key, []):
        line(p,*coords)
    if key in ("start","stop"):
        p.setBrush(QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        if key == "start":
            p.drawPolygon(poly((6,3),(21,12),(6,21)))
        else:
            p.drawRoundedRect(R(5,5,14,14),2,2)
    elif key=="home":
        for x in (4,14):
            for y in (4,14):
                p.drawRoundedRect(R(x,y,6,6),1,1)
    elif key=="airfoil":
        path=QPainterPath(P(22,13))
        path.cubicTo(1,2,-1,14,6,14)
        path.cubicTo(10,14,16,12,22,13)
        p.drawPath(path)
    elif key in ("history","restart"):
        p.drawArc(R(3.5,3.5,17,17),166*16,-300*16)
    elif key=="settings":
        for x,y in ((11,6),(16,12),(8,18)):
            p.drawEllipse(P(x,y),2,2)
    elif key=="help":
        p.drawEllipse(P(12,12),9,9)
        path=QPainterPath(P(9,10))
        path.cubicTo(9,5.5,16,6,14.8,10)
        path.cubicTo(14.3,11.4,12,11.4,12,13.6)
        p.drawPath(path)
    elif key=="zoom":
        p.drawEllipse(P(10,10),6.5,6.5)
    elif key=="sun":
        p.drawEllipse(P(12,12),4,4)
        for i in range(8):
            p.translate(12,12)
            p.rotate(45)
            p.translate(-12,-12)
            p.drawLine(P(12,2),P(12,4))
    elif key=="moon":
        path=QPainterPath(P(12,3))
        path.cubicTo(-1,4,2,24,16,20)
        path.quadTo(20,18.5,21,15)
        path.cubicTo(12,18,7,8,12,3)
        p.drawPath(path)
    p.end()
    img.setDevicePixelRatio(2)
    return QIcon(img)


def diagram(p, rect, key, accent, ink, back, data=None):
    """Draw a compact technical illustration in a 180 x 82 design space."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(rect.center())
    scale=min(rect.width()/180,rect.height()/82)
    p.scale(scale,scale)
    p.translate(-90,-41)
    warm="#ED9153"
    faint=tint(accent,90)
    p.setPen(pen(ink,1.5))
    if key=="airfoil":
        for i in (() if data is not None else (-3,-2,-1,1,2,3)):
            path=QPainterPath(P(4,43+8*i))
            path.cubicTo(40,43+8*i,34,26+10*i if i<0 else 51+9*i,87,34+10*i if i<0 else 46+9*i)
            path.cubicTo(122,37+9*i,127,43+8*i,176,43+8*i)
            p.setPen(pen(tint(accent,205-28*abs(i)),1.1))
            p.drawPath(path)
        p.setBrush(QColor(back))
        p.setPen(pen(ink,1.6))
        if data is not None:
            p.drawPolygon(poly(*[(21+140*float(x),45-140*float(y)) for x,y in data]))
        else:
            path=QPainterPath(P(161,47))
            path.cubicTo(54,5,2,46,28,49)
            path.cubicTo(63,52,94,37,161,47)
            p.drawPath(path)
        p.setPen(pen(accent,1,True))
        chord_y=45 if data is not None else 47
        line(p,(14,chord_y),(171,chord_y))
        if data is None:
            p.setPen(pen(warm,1.5))
            arrow(p,61,32,61,8)
        else:
            p.setPen(pen(accent,.65))
            for pos in range(11):
                x=21+14*pos
                line(p,(x,60),(x,63 if pos%5==0 else 61.5))
            line(p,(21,60),(161,60))
            font=p.font()
            font.setPixelSize(5)
            p.setFont(font)
            for x,text in ((19,"0"),(87,"0.5"),(158,"1.0"),(169,"x/c")):
                p.drawText(P(x,69),text)
    elif key=="wing":
        for side in (-1,1):
            def point(u,v):
                return (82+69*side*u+16*v+5*u,38+13*side*u-22*u+30*v*(1-.6*u))
            p.setBrush(tint(accent,40))
            p.setPen(pen(ink,1.5))
            p.drawPolygon(poly(point(0,0),point(1,0),point(1,1),point(0,1)))
            p.setPen(pen(accent,1))
            for i in range(1,9):
                line(p,point(i/9,0),point(i/9,1))
            for v in (.25,.5,.75):
                line(p,point(0,v),point(1,v))
        p.setPen(pen(warm,1.1,True))
        line(p,(74,23),(103,78))
    elif key=="cycle":
        p.setPen(pen(faint,1.2))
        arrow(p,27,70,161,70)
        arrow(p,27,70,27,5)
        p.setPen(pen(ink,1.7))
        path=QPainterPath(P(47,62))
        path.lineTo(54,31)
        path.quadTo(86,28,127,7)
        path.lineTo(141,40)
        path.quadTo(93,60,47,62)
        p.fillPath(path,tint(accent,45))
        p.drawPath(path)
        p.setPen(pen(accent,1.4))
        arrow(p,49,53,52,40)
        arrow(p,129,13,135,27)
        p.setBrush(QColor(warm))
        p.setPen(Qt.PenStyle.NoPen)
        for a,b in [(47,62),(54,31),(127,7),(141,40)]:
            p.drawEllipse(P(a,b),2.6,2.6)
    elif key in ("flow","nozzle"):
        for sign in (-1,1):
            for j in (1,2,3,4):
                path=QPainterPath(P(8,41+sign*6*j))
                path.cubicTo(76,41+sign*6*j,91,41+sign*2.6*j,121,41+sign*2.6*j)
                path.quadTo(144,41+sign*2.6*j,166,41+sign*4*j)
                p.setPen(pen(tint(accent,135),1.1))
                p.drawPath(path)
            if key=="nozzle":
                path=QPainterPath(P(16,41+sign*32))
                path.cubicTo(76,41+sign*32,91,41+sign*14,121,41+sign*14)
                path.lineTo(142,41+sign*14)
                p.setPen(pen(ink,2.8))
                p.drawPath(path)
        p.setPen(pen(ink,1.6))
        if key=="flow":
            p.setBrush(QColor(back))
            p.drawRoundedRect(R(76,34,92,14),6,6)
            p.setPen(pen(warm,1.4))
            line(p,(76,41),(168,41))
            p.setPen(pen(ink,1.7))
            for y in (13,41,69):
                arrow(p,7,y,43,y)
        else:
            for x,dx in [(7,27),(46,43),(102,69)]:
                arrow(p,x,41,x+dx,41)
    elif key=="fan_inlet":
        # Intake view on the gallery card. The workbench shows a section.
        p.save()
        p.translate(82,41)
        p.setPen(pen(ink,1.55))
        line(p,(0,-35),(38,-35),(61,-27),(61,27),(38,35),(0,35))
        line(p,(61,-15),(75,-11),(75,11),(61,15))
        p.setPen(pen(accent,1.1))
        for y in (-18,18):
            arrow(p,38,y,55,y,3)
        p.setPen(pen(warm,1.1))
        arrow(p,76,0,94,0)
        p.scale(.89,1)
        p.setBrush(QColor(back))
        p.setPen(pen(ink,1.6))
        p.drawEllipse(P(0,0),35,35)
        p.setPen(pen(accent,1))
        p.drawEllipse(P(0,0),31,31)
        p.setBrush(tint(accent,100))
        blade=QPainterPath(P(-1.6,-7))
        blade.cubicTo(-7,-17,-4,-24,1,-30)
        blade.lineTo(9,-28)
        blade.cubicTo(4,-22,0,-16,1.6,-7)
        blade.closeSubpath()
        for _ in range(16):
            p.drawPath(blade)
            p.rotate(22.5)
        p.setBrush(QColor(back))
        p.setPen(pen(ink,1.5))
        p.drawEllipse(P(0,0),7,7)
        p.setBrush(QColor(accent))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(P(0,0),3,3)
        p.restore()
    elif key in ("fan","engine","jet"):
        fan=key!="jet"
        outer=32 if fan else 21
        for sign in (-1,1):
            def xy(x,d):
                return (x,41+sign*d)
            p.setPen(pen(ink,1.6))
            if fan:
                line(p,xy(22,outer),xy(62,outer),xy(94,25))
                p.setPen(pen(accent,1.2))
                arrow(p,*xy(49,24),*xy(76,24))
                p.setPen(pen(ink,1.3))
            line(p,xy(46,18),xy(66,18),xy(89,13),xy(124,15),xy(139,16),xy(151,12))
            p.setPen(pen(accent,1.45))
            for j in range(5 if key!="engine" else 8):
                x = 51+36*j/(5 if key!="engine" else 8)
                line(p,xy(x,4),xy(x-3,15-.7*j))
            p.setPen(pen(warm,1.6))
            for x in (116,123,130):
                line(p,xy(x,4),xy(x+3,12))
            p.setBrush(tint(warm,160))
            p.drawPolygon(poly(xy(90,7),xy(103,12),xy(111,7),xy(102,4)))
            p.setPen(pen(ink,1.6))
            p.setBrush(tint(accent,60))
            p.drawPolygon(poly((16,41),xy(31,5),xy(73,6),xy(135,4),(151,41)))
            p.setPen(pen(accent,2))
            line(p,(33,41),xy(29,outer-3))
            p.setPen(pen(accent,1.1))
            arrow(p,*xy(4,12),*xy(21,12))
            p.setPen(pen(warm,1.3))
            arrow(p,*xy(151,7),*xy(175,7))
        p.setPen(pen(ink,1.2))
        line(p,(18,41),(147,41))
        if key=="engine":
            p.setPen(pen(warm,1.1))
            line(p,(69,39),(121,39))
    else:
        p.setPen(pen(faint,1))
        for y in (16,31,46,61):
            line(p,(22,y),(143,y))
        p.setPen(pen(ink,1.5))
        line(p,(22,6),(22,69),(150,69))
        points = [(30,57),(46,53),(62,49),(78,36),(94,29),(110,18),(126,12)]
        p.setPen(pen(accent,1.5))
        line(p,*points)
        p.setBrush(QColor(back))
        for i,(x,y) in enumerate(points):
            p.drawEllipse(P(x,y+2*(-1)**i),2.5,2.5)
        p.setBrush(QColor(accent))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(P(136,48),16,16)
        p.setPen(pen("#ffffff",2.2))
        line(p,(128,48),(134,54),(145,42))
    p.restore()
