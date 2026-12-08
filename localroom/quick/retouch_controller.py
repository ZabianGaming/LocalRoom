"""Retouch interaction state; recipes contain completed source-anchored edits only."""
from dataclasses import replace
import math
from PySide6.QtCore import QObject,Property,Signal,Slot
from ..geometry import geometry_key
from ..retouch import Retouch,choose_source

class RetouchController(QObject):
    changed=Signal()

    def __init__(self,bridge):
        super().__init__(bridge)
        self.bridge=bridge;self.host=bridge.host
        self.mode='heal';self.size=40.;self.feather=.6;self.opacity=1.
        self.source=None;self.selected=-1;self.pins=True;self.message=''
        self.draft=None;self.edit_index=-1;self.move_kind='';self.start=None
        self.option=None;self.path=None;self._state={}
        for signal in (bridge.changed,bridge.valuesChanged,bridge.frameChanged,bridge.detailChanged,bridge.busyChanged):signal.connect(self.refresh)

    @property
    def active(self):return self.bridge.active_tool in ('spot','red_eye')

    def ready(self):
        h=self.host;c=h.geometry_cache
        return self.active and h.source is not None and not (h.loading or h.rendering or h.render_pending or h.before) and c is not None and c[0]==(id(h.native_source),geometry_key(h.recipe),h.recipe.retouches)

    def source_point(self,x,y):
        h=self.host;mapping=getattr(h,'display_mapping',None)
        if mapping is None or not all(math.isfinite(v) and 0<=v<=1 for v in (x,y)):return None
        px,py=mapping.map((x*h.display_shape[1]-.5,y*h.display_shape[0]-.5))
        ih,iw=h.native_source.shape[:2]
        u,v=(px+.5)/iw,(py+.5)/ih
        return (u,v) if all(math.isfinite(t) and 0<=t<=1 for t in (u,v)) else None

    def view_point(self,point):
        h=self.host;ih,iw=h.native_source.shape[:2]
        x,y=h.display_mapping.map((point[0]*iw-.5,point[1]*ih-.5),forward=True)
        return ((x+.5)/h.display_shape[1],(y+.5)/h.display_shape[0])

    def pin(self,op,index):
        x,y=self.view_point(op.points[0]);sx,sy=self.view_point(op.source)
        ih,iw=self.host.native_source.shape[:2];r=op.radius*min(ih,iw)
        px,py=self.view_point((op.points[0][0]+r/iw,op.points[0][1]))
        qx,qy=self.view_point((op.points[0][0],op.points[0][1]+r/ih))
        return dict(index=index,x=x,y=y,sx=sx,sy=sy,rx=math.hypot(px-x,qx-x),ry=math.hypot(py-y,qy-y),mode=op.mode,
                    selected=index==self.selected,path=[list(self.view_point(p)) for p in op.points])

    @Slot()
    def refresh(self):
        h=self.host
        if self.path!=h.path:
            self.path=h.path;self.source=None;self.selected=-1;self.draft=None;self.option=None;self.message=''
        if self.selected>=len(h.recipe.retouches):self.selected=-1;self.option=None
        active=self.active
        operations=list(h.recipe.retouches)
        if self.option is not None and 0<=self.selected<len(operations):operations[self.selected]=self.option
        if self.draft is not None:
            if self.edit_index>=0:operations[self.edit_index]=self.draft
            else:operations.append(self.draft)
        op=operations[self.selected] if 0<=self.selected<len(operations) else None
        source_size=min(h.native_source.shape[:2]) if h.native_source is not None else 1
        pins=[];source_pin=[]
        if active and not h.before and h.native_source is not None and hasattr(h,'display_mapping'):
            for i,operation in enumerate(operations):
                if (operation.mode=='red_eye') != (self.bridge.active_tool=='red_eye'):continue
                p=self.pin(operation,i)
                if all(math.isfinite(p[k]) for k in ('x','y','sx','sy','rx','ry')):pins.append(p)
            if self.source is not None and self.bridge.active_tool=='spot':source_pin=list(self.view_point(self.source))
        state=dict(active=active,ready=bool(self.ready()),mode='red_eye' if self.bridge.active_tool=='red_eye' else self.mode,
                   size=op.radius*source_size*2 if op else self.size,feather=op.feather*100 if op else self.feather*100,
                   opacity=op.opacity*100 if op else self.opacity*100,selected=self.selected,pins=pins,showPins=self.pins,
                   source=source_pin,count=len(h.recipe.retouches),message=self.message,drawing=self.draft is not None)
        if state!=self._state:self._state=state;self.changed.emit()

    @Property('QVariantMap',notify=changed)
    def state(self):return self._state

    @Slot(str)
    def setMode(self,mode):
        if mode not in ('heal','clone'):return
        self.cancel();self.mode=mode;self.selected=-1;self.option=None;self.message='';self.refresh()

    @Slot(bool)
    def showPins(self,visible):self.pins=visible;self.refresh()

    @Slot()
    def newStroke(self):self.cancel();self.selected=-1;self.option=None;self.message='';self.refresh()

    @Slot()
    def clearSource(self):self.source=None;self.newStroke()

    @Slot()
    def cancel(self):self.draft=None;self.option=None;self.move_kind='';self.refresh()

    @Slot()
    def done(self):
        self.cancel();self.bridge.active_tool='';self.bridge.sync_state();self.refresh()

    @Slot(float,float,result='QVariantList')
    def radiusAt(self,x,y):
        p=self.source_point(x,y)
        if p is None:return [0,0]
        h,w=self.host.native_source.shape[:2]
        op=Retouch('red_eye',(p,),min(.5,self._state.get('size',self.size)/2/min(h,w)))
        pin=self.pin(op,-1)
        return [pin['rx'],pin['ry']]

    @Slot(float,float,bool,float)
    def begin(self,x,y,alt,tolerance):
        if not self.ready():return
        point=self.source_point(x,y)
        if point is None:return
        self.message='';self.option=None;self.start=point
        if alt and self.bridge.active_tool=='spot':
            if self.selected>=0:
                ops=list(self.host.recipe.retouches);ops[self.selected]=replace(ops[self.selected],source=point)
                self.commit(ops,'Change retouch source')
            self.source=point;self.refresh();return
        if self.pins:
            aspect=self.host.display_shape[0]/self.host.display_shape[1]
            for pin in reversed(self._state.get('pins',[])):
                for kind,px,py in [('target',pin['x'],pin['y'])]+([('source',pin['sx'],pin['sy'])] if pin['mode']!='red_eye' else []):
                    if math.hypot(x-px,(y-py)*aspect)<=tolerance:
                        self.selected=pin['index'];self.edit_index=self.selected
                        self.draft=self.host.recipe.retouches[self.selected];self.move_base=self.draft;self.move_kind=kind
                        self.refresh();return
        mode='red_eye' if self.bridge.active_tool=='red_eye' else self.mode
        radius=min(.5,self.size/2/min(self.host.native_source.shape[:2]))
        if mode=='clone' and self.source is None:
            self.message='Alt-click a clean source area first.';self.refresh();return
        source=self.source
        if mode=='heal' and source is None:
            try:source=choose_source(self.host.native_source,point,radius)
            except ValueError as exc:self.message=str(exc);self.refresh();return
        if not self.host.commit():return
        self.edit_index=-1;self.selected=-1;self.move_kind='paint'
        self.draft=Retouch(mode,(point,),radius,source or point,self.feather,self.opacity)
        self.refresh()

    @Slot(float,float)
    def move(self,x,y):
        if self.draft is None:return
        point=self.source_point(x,y)
        if point is None:return
        if self.move_kind=='source':self.draft=replace(self.move_base,source=point)
        elif self.move_kind=='target':
            dx,dy=point[0]-self.start[0],point[1]-self.start[1]
            points=self.move_base.points
            dx=max(-min(p[0] for p in points),min(1-max(p[0] for p in points),dx))
            dy=max(-min(p[1] for p in points),min(1-max(p[1] for p in points),dy))
            self.draft=replace(self.move_base,points=tuple((p[0]+dx,p[1]+dy) for p in points))
        elif self.draft.mode=='red_eye':
            h,w=self.host.native_source.shape[:2]
            distance=math.hypot((point[0]-self.start[0])*w,(point[1]-self.start[1])*h)
            if distance>2:self.draft=replace(self.draft,radius=min(.5,distance/min(h,w)))
        else:
            h,w=self.host.native_source.shape[:2];last=self.draft.points[-1]
            if math.hypot((point[0]-last[0])*w,(point[1]-last[1])*h)<max(1,self.draft.radius*min(h,w)*.2):return
            if len(self.draft.points)<1024:self.draft=replace(self.draft,points=(*self.draft.points,point))
        self.refresh()

    @Slot()
    def finish(self):
        if self.draft is None:return
        ops=list(self.host.recipe.retouches)
        if self.edit_index>=0:ops[self.edit_index]=self.draft;self.selected=self.edit_index
        else:
            if len(ops)>=256:self.message='This photo has reached the 256-stroke limit.';self.cancel();return
            ops.append(self.draft);self.selected=len(ops)-1
        label={'heal':'Heal stroke','clone':'Clone stroke','red_eye':'Red-eye correction'}[self.draft.mode]
        self.draft=None;self.move_kind='';self.commit(ops,label)

    def commit(self,ops,label):
        h=self.host
        if tuple(ops)==h.recipe.retouches:self.refresh();return
        h.recipe=replace(h.recipe,retouches=tuple(ops));h.last_label=label;h.commit()
        h.request_render()
        if not h.viewer.fitted and h.native_region is not None:h.native_next=True
        self.bridge.sync_state();self.refresh()

    @Slot(str,float,bool)
    def configure(self,name,value,final):
        if name not in ('size','feather','opacity') or not math.isfinite(value):return
        value=max(1,min(500,value)) if name=='size' else max(0,min(100,value))/100
        setattr(self,name,value)
        if 0<=self.selected<len(self.host.recipe.retouches):
            op=self.option or self.host.recipe.retouches[self.selected]
            updates={'radius':min(.5,value/2/min(self.host.native_source.shape[:2]))} if name=='size' else {name:value}
            self.option=replace(op,**updates)
            if final:
                ops=list(self.host.recipe.retouches);ops[self.selected]=self.option;self.option=None;self.commit(ops,'Adjust retouch')
        self.refresh()

    @Slot()
    def deleteSelected(self):
        if not self.ready() or not 0<=self.selected<len(self.host.recipe.retouches):return
        ops=list(self.host.recipe.retouches);del ops[self.selected];self.selected=-1;self.option=None
        self.commit(ops,'Delete retouch')

    @Slot()
    def clear(self):
        if not self.ready():return
        self.selected=-1;self.option=None;self.source=None;self.commit([],'Clear retouching')
