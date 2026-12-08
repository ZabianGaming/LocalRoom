"""Non-destructive source-anchored clone/heal strokes and red-eye spots."""
from dataclasses import dataclass
import math
import numpy as np
from .corrections import sample

@dataclass(frozen=True)
class Retouch:
    mode: str
    points: tuple
    radius: float
    source: tuple = (0.,0.)
    feather: float = .6
    opacity: float = 1.

    def __post_init__(self):
        points=tuple(tuple(p) for p in self.points);source=tuple(self.source)
        if self.mode not in ('heal','clone','red_eye'):raise ValueError('Invalid retouch mode')
        if not 1<=len(points)<=1024 or (self.mode=='red_eye' and len(points)!=1):raise ValueError('Invalid retouch path')
        if any(len(p)!=2 or any(not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<=v<=1 for v in p) for p in (*points,source)):
            raise ValueError('Invalid retouch coordinates')
        if not isinstance(self.radius,(int,float)) or not math.isfinite(self.radius) or not 0<self.radius<=.5:raise ValueError('Invalid retouch radius')
        if any(not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<=v<=1 for v in (self.feather,self.opacity)):raise ValueError('Invalid retouch strength')
        object.__setattr__(self,'points',points);object.__setattr__(self,'source',source)

def choose_source(source,point,radius):
    """Local deterministic patch search using the surrounding ring, not the blemish."""
    h,w=source.shape[:2];cx,cy=point[0]*w-.5,point[1]*h-.5
    r=max(1,radius*min(h,w))
    angles=np.linspace(0,2*np.pi,48,endpoint=False)
    dx,dy=np.cos(angles)*r*1.15,np.sin(angles)*r*1.15
    def ring(x,y):
        ix=np.clip(np.rint(x+dx).astype(int),0,w-1);iy=np.clip(np.rint(y+dy).astype(int),0,h-1)
        return source[iy,ix]
    reference=ring(cx,cy);best=None
    for distance in (2.5,4,6):
        for angle in np.linspace(0,2*np.pi,24,endpoint=False):
            x,y=cx+math.cos(angle)*r*distance,cy+math.sin(angle)*r*distance
            if x-r<0 or x+r>w-1 or y-r<0 or y+r>h-1:continue
            patch=ring(x,y)
            score=float(np.mean((patch-reference)**2))+.00005*distance
            if best is None or score<best[0]:best=(score,x,y)
    if best is None:raise ValueError('No nearby source fits this brush. Use a smaller brush or Alt-click a source.')
    return ((best[1]+.5)/w,(best[2]+.5)/h)

def apply_retouch(source,operations,cancel=None):
    if not operations:return source
    result=source.copy();h,w=source.shape[:2]
    for op in operations:
        if cancel:cancel.check()
        if op.opacity==0:continue
        r=max(.5,op.radius*min(h,w))
        path=np.asarray(op.points,dtype=np.float64)*[w,h]-.5
        left=max(0,int(math.floor(path[:,0].min()-r-1)));right=min(w,int(math.ceil(path[:,0].max()+r+2)))
        top=max(0,int(math.floor(path[:,1].min()-r-1)));bottom=min(h,int(math.ceil(path[:,1].max()+r+2)))
        base=result[top:bottom,left:right].copy()
        coverage=np.zeros(base.shape[:2],dtype=np.float32)
        offset=np.asarray(op.source)*[w,h]-.5-path[0]
        if op.mode!='red_eye':
            sl=max(0,int(math.floor(left+offset[0]-2)));sr=min(w,int(math.ceil(right+offset[0]+2)))
            st=max(0,int(math.floor(top+offset[1]-2)));sb=min(h,int(math.ceil(bottom+offset[1]+2)))
            if sr<=sl or sb<=st:continue
            donor=result[st:sb,sl:sr].copy()  # Frozen per stroke, even when source overlaps target.
        length=float(np.linalg.norm(np.diff(path,axis=0),axis=1).sum()) if len(path)>1 else 0
        spacing=max(.5,r*.35,length/4096)
        stamps=[path[0]]
        for a,b in zip(path,path[1:]):
            count=max(1,int(math.ceil(np.linalg.norm(b-a)/spacing)))
            stamps.extend(a+(b-a)*(i/count) for i in range(1,count+1))
        for cx,cy in stamps:
            if cancel:cancel.check()
            l=max(left,int(math.floor(cx-r)));t=max(top,int(math.floor(cy-r)))
            rr=min(right,int(math.ceil(cx+r+1)));bb=min(bottom,int(math.ceil(cy+r+1)))
            if rr<=l or bb<=t:continue
            yy,xx=np.mgrid[t:bb,l:rr].astype(np.float64)
            distance=np.hypot(xx-cx,yy-cy)/r
            alpha=np.clip((1-distance)/max(.001,op.feather),0,1)
            alpha=alpha*alpha*(3-2*alpha)*op.opacity
            original=base[t-top:bb-top,l-left:rr-left]
            if op.mode=='red_eye':
                red=original[:,:,0];other=np.maximum(original[:,:,1],original[:,:,2])
                red_mask=np.clip((red-1.5*other)/(red+1e-6),0,1)
                alpha*=np.clip(red_mask*2,0,1)
                replacement=original.copy()
                replacement[:,:,0]=(original[:,:,1]+original[:,:,2])*.5
            else:
                sx,sy=xx+offset[0]-sl,yy+offset[1]-st
                channels=[];valid=None
                for c in range(3):
                    pixels,inside=sample(donor,sx,sy,c);channels.append(pixels)
                    valid=inside if valid is None else valid & inside
                replacement=np.stack(channels,axis=2).astype(np.float32)
                alpha*=valid
                if op.mode=='heal':
                    ring=(distance>.7)&(distance<=1)&valid
                    if not ring.any():ring=(distance<=1)&valid
                    if ring.any():replacement=np.maximum(0,replacement+original[ring].mean(axis=0)-replacement[ring].mean(axis=0))
            old=coverage[t-top:bb-top,l-left:rr-left]
            take=alpha>old
            mixed=original*(1-alpha[:,:,None])+replacement*alpha[:,:,None]
            target=result[t:bb,l:rr]
            target[take]=mixed[take];np.maximum(old,alpha,out=old)
    return result
