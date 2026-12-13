"""Shared view of the exact geometry passed to the batch solvers."""
from __future__ import annotations

import math
import numpy as np
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QOpenGLContext
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtOpenGLWidgets import QOpenGLWidget

from xfoil_mac.wing_geometry import surface_lofts, section_profile
from .art import pen, poly, diagram, draw_illustration, tint, line
from .core import tr


def grid(p, w, h, color):
    p.setPen(pen(tint(color,105),.8))
    s=26
    for x in range((w//2)%s,w,s):
        p.drawLine(x,0,x,h)
    for y in range((h//2)%s,h,s):
        p.drawLine(0,y,w,y)


class Schematic(QWidget):
    def __init__(self, key, params, theme, lang):
        super().__init__()
        self.key, self.params, self.theme, self.lang=key, params, theme, lang
        self.setMinimumSize(185,128)
        self.reload()

    def reload(self):
        self.profile=None
        self.error=False
        if self.key == "airfoil":
            try:
                section={"coordinates":self.params["coordinates"]} if "coordinates" in self.params else self.params
                self.profile=section_profile(section,121)
            except (ValueError,TypeError,IndexError):
                self.error=True
        self.update()

    def paintEvent(self,event):
        p=QPainter(self)
        t=self.theme
        w,h=self.width(),self.height()
        p.fillRect(self.rect(),t.paper)
        grid(p,w,h,t.border)
        if self.key != "airfoil":
            draw_illustration(p,QRectF(15,13,w-30,h-26),self.key,t)
        elif not self.error:
            diagram(p,QRectF(10,8,w-20,h-16),self.key,t.accent,t.ink,t.paper,self.profile)
        p.end()


def planform(params):
    """Normalized 3D mesh for the interactive view, independent of solver panel count."""
    from .aero import wing_config
    config=wing_config(params)
    parts=[]
    for surf in config["surfaces"]:
        for mesh in surface_lofts(surf,samples=21,span_steps=11):
            parts.append(mesh)
    xyz=np.vstack([chunk.reshape(-1,3) for chunk in parts])
    if not np.isfinite(xyz).all():
        raise ValueError("Non-finite wing preview")
    center=(xyz.max(axis=0)+xyz.min(axis=0))/2.
    size=np.ptp(xyz,axis=0).max()
    if size<=0:
        raise ValueError("Empty wing")
    return [(chunk-center)/size for chunk in parts]


class WingInteraction:
    def prepare(self, params, theme, lang):
        self.params, self.theme, self.lang = params, theme, lang
        self.last=None
        self.setMinimumSize(210,160)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.reset()
        self.reload()

    def reset(self):
        self.yaw, self.pitch, self.zoom = -.55, .55, 1.
        self.update()

    def reload(self):
        try:
            self.mesh=planform(self.params)
        except (KeyError, ValueError, TypeError, ZeroDivisionError, IndexError):
            self.mesh=[]
        self.update()

    def mousePressEvent(self,event):
        self.last=event.position()
        self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseReleaseEvent(self,event):
        self.last=None
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mouseDoubleClickEvent(self,event):
        self.reset()

    def mouseMoveEvent(self,event):
        if self.last is not None:
            d=event.position()-self.last
            self.last=event.position()
            self.yaw+=d.x()*.009
            self.pitch=max(-1.56,min(1.56,self.pitch+d.y()*.009))
            self.update()

    def wheelEvent(self,event):
        self.zoom=min(8.,max(.22,self.zoom*1.15**(event.angleDelta().y()/120.)))
        self.update()
        event.accept()

    def render_mesh(self):
        t=self.theme
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w,h=self.width(),self.height()
        p.fillRect(self.rect(),QColor(t.paper))
        grid(p,w,h,t.border)
        if not self.mesh:
            p.setPen(QColor(t.danger))
            p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,tr("几何无效|Invalid geometry",self.lang))
            p.end()
            return
        c,s=math.cos(self.yaw),math.sin(self.yaw)
        cp,sp=math.cos(self.pitch),math.sin(self.pitch)
        cam=np.array([[s,c,0], [c*sp,-s*sp,-cp], [-c*cp,s*cp,-sp]]).T
        scale=min(w*.84,h*1.45)*self.zoom
        faces=[]
        for chunk in self.mesh:
            points=chunk@cam
            points[:,:,:2] *= (scale/(1+points[:,:,2,None]*.24))
            points[:,:,:2] += [w/2,h/2]
            m,n=points.shape[:2]
            quads=np.stack([points[:-1,:-1],points[:-1,1:],points[1:,1:],points[1:,:-1]],axis=2)
            depths=quads[:,:,:,2].mean(axis=2)
            original=chunk@cam
            normals=np.cross(original[:-1,1:]-original[:-1,:-1],original[1:,:-1]-original[:-1,:-1])
            normals/=np.maximum(np.linalg.norm(normals,axis=-1,keepdims=True),1e-12)
            lights=np.abs(normals@np.array([.24,-.63,-.74]))
            for i in range(m-1):
                for j in range(n-1):
                    faces.append((depths[i,j],lights[i,j],quads[i,j,:,:2],j))
        for _,lum,q,j in sorted(faces,key=lambda f:-f[0]):
            col=QColor.fromHsvF(.505+.045*(1.-float(lum)),.60-.25*float(lum),.46+.52*float(lum))
            p.setBrush(col)
            p.setPen(pen(col,.66))
            p.drawPolygon(poly(*q))
            p.setPen(pen(tint("#103D58",125),.72))
            line(p,q[0],q[1])
            if j%5==0:
                line(p,q[0],q[3])
        for k,c,label in zip(np.eye(3),("#E97356","#07998D","#5297DE"),"XYZ"):
            u,v,_=k@cam
            p.setPen(pen(c,1.7))
            line(p,(42,h-39),(42+23*u,h-39+23*v))
            p.drawText(QPointF(38+33*u,h-35+33*v),label)
        p.end()


class SoftwareWing(WingInteraction, QWidget):
    def paintEvent(self,event):
        self.render_mesh()


class GLWing(WingInteraction, QOpenGLWidget):
    def paintGL(self):
        self.render_mesh()


def preview(key, params, theme, lang):
    if key!="wing":
        return Schematic(key, params, theme, lang)
    can_gl = QApplication.platformName() not in ("offscreen", "minimal")
    if can_gl:
        context=QOpenGLContext()
        can_gl=context.create() and context.isValid()
    widget=GLWing() if can_gl else SoftwareWing()
    widget.prepare(params,theme,lang)
    return widget
