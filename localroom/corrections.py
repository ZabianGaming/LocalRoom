"""Manual optical/geometry corrections and working-space color calibration."""
import colorsys
import math
import numpy as np

def spec(key,title,low=-100,high=100,default=0,step=1):
    return dict(key=key,title=title,low=low,high=high,default=default,step=step,decimals=1 if step<1 else 0)

LENS_SPECS=[spec('lens_distortion','Distortion'),spec('lens_vignetting','Vignetting'),
            spec('lens_midpoint','Midpoint',0,100,50),spec('lens_red','Red / Cyan',-100,100,0,.1),spec('lens_blue','Blue / Yellow',-100,100,0,.1)]
TRANSFORM_SPECS=[spec('transform_vertical','Vertical'),spec('transform_horizontal','Horizontal'),
                 spec('transform_rotate','Rotate',-10,10,0,.1),spec('transform_aspect','Aspect'),
                 spec('transform_scale','Scale',50,150,100,.1),spec('transform_x','X Offset',-100,100,0,.1),spec('transform_y','Y Offset',-100,100,0,.1)]
CALIBRATION_SPECS=[spec('calibration_tint','Tint')]+[spec(f'calibration_{c}_{p}',p.title()) for c in ('red','green','blue') for p in ('hue','saturation')]
TABLES={'lens':LENS_SPECS,'transform':TRANSFORM_SPECS,'calibration':CALIBRATION_SPECS}
DEFAULTS={name:tuple(s['default'] for s in items) for name,items in TABLES.items()}
KEYS={s['key']:(name,i,s) for name,items in TABLES.items() for i,s in enumerate(items)}

def calibrate(source,settings):
    if not any(settings):return source
    matrix=np.eye(3,dtype=np.float32)
    if any(settings[1:]):
        for i in range(3):
            hue,saturation=settings[1+i*2:3+i*2]
            primary=np.array(colorsys.hls_to_rgb((i/3+hue/1200)%1,.5,1),dtype=np.float32)
            matrix[:,i]=1/3+(primary-1/3)*(1+saturation/100)
        # Normalize rows to retain neutral gray under primary adjustments.
        matrix/=np.maximum(matrix.sum(axis=1,keepdims=True),.05)
    rgb=source @ matrix.T
    if settings[0]:
        lum=np.maximum(source @ np.array([.2126,.7152,.0722],dtype=np.float32),0)
        shadow=(1-np.clip(lum,0,1))**3
        rgb*=np.exp2(shadow[:,:,None]*settings[0]/100*np.array([.25,-.5,.25],dtype=np.float32))
    return np.maximum(rgb,0).astype(np.float32)

def sample(source,x,y,channel):
    h,w=source.shape[:2]
    valid=(x>=-1e-6)&(x<=w-1+1e-6)&(y>=-1e-6)&(y<=h-1+1e-6)&np.isfinite(x)&np.isfinite(y)
    x=np.clip(np.nan_to_num(x),0,w-1);y=np.clip(np.nan_to_num(y),0,h-1)
    ix=x.astype(np.int32);iy=y.astype(np.int32);fx=x-ix;fy=y-iy
    jx=np.minimum(ix+1,w-1);jy=np.minimum(iy+1,h-1)
    pixels=(source[iy,ix,channel]*(1-fx)+source[iy,jx,channel]*fx)*(1-fy)+(source[jy,ix,channel]*(1-fx)+source[jy,jx,channel]*fx)*fy
    return np.where(valid,pixels,0),valid

def constrain_bounds(valid):
    """Largest valid centered rectangle of the canvas aspect ratio at an interior anchor."""
    h,w=valid.shape
    if valid.all():return 0,0,w,h
    cy,cx=h//2,w//2
    if not valid[cy,cx]:
        rows=np.flatnonzero(valid.any(axis=1))
        if not len(rows):return 0,0,w,h
        cy=int(rows[len(rows)//2]);cols=np.flatnonzero(valid[cy]);cx=int(cols[len(cols)//2])
    def bounds(f):
        rw=max(1,round(w*f));rh=max(1,round(h*f))
        left=max(0,min(w-rw,cx-rw//2));top=max(0,min(h-rh,cy-rh//2))
        return left,top,left+rw,top+rh
    lo,hi=0.,1.
    for _ in range(24):
        mid=(lo+hi)/2;l,t,r,b=bounds(mid)
        if valid[t:b,l:r].all():lo=mid
        else:hi=mid
    return bounds(lo)

def optical_correction(source,settings,cancel=None,constrain=False,trace=None):
    distortion,falloff,midpoint,red,blue=settings
    if not any((distortion,falloff,red,blue)):return source
    h,w=source.shape[:2];result=np.empty_like(source);valid=np.ones((h,w),dtype=bool) if constrain else None
    if trace is not None:trace.lens(w,h,distortion)
    xx=(np.arange(w,dtype=np.float64)-(w-1)/2)/max(1,(w-1)/2)
    for start in range(0,h,96):
        if cancel:cancel.check()
        stop=min(h,start+96)
        yy=(np.arange(start,stop,dtype=np.float64)[:,None]-(h-1)/2)/max(1,(h-1)/2)
        r2=(xx[None,:]**2+yy**2)/2
        radial=1+distortion/100*.35*r2
        for c,shift in enumerate((red,0,blue)):
            factor=radial*(1+shift/100*.01)
            x=(xx[None,:]*factor+1)*(w-1)/2;y=(yy*factor+1)*(h-1)/2
            pixels,inside=sample(source,x,y,c)
            if constrain:valid[start:stop]&=inside
            if falloff:
                weight=np.clip((r2-midpoint/100*.8)/(1-midpoint/100*.8),0,1)
                pixels*=np.exp2(falloff/100*2*weight)
            result[start:stop,:,c]=pixels
    if constrain:
        l,t,r,b=constrain_bounds(valid)
        if trace is not None:trace.crop(l,t)
        return np.ascontiguousarray(result[t:b,l:r])
    return result

def transform_image(source,settings,constrain=False,cancel=None,trace=None):
    if tuple(settings)==DEFAULTS['transform']:return source
    vertical,horizontal,angle,aspect,scale,ox,oy=settings
    h,w=source.shape[:2];ratio=w/max(h,1)
    a=math.radians(angle);c,s=math.cos(a),math.sin(a)
    # Forward homography in centered physical coordinates.
    rotation=np.array([[c,-s,0],[s,c,0],[0,0,1]],dtype=np.float64)
    sizing=np.diag([scale/100*2**(aspect/200),scale/100*2**(-aspect/200),1])
    perspective=np.array([[1,0,0],[0,1,0],[horizontal/100*.25/max(1,ratio),vertical/100*.25,1]],dtype=np.float64)
    translation=np.array([[1,0,ox/100*ratio],[0,1,oy/100],[0,0,1]],dtype=np.float64)
    inverse=np.linalg.inv(translation @ perspective @ rotation @ sizing)
    if trace is not None:
        unit=max(1,(h-1)/2)
        pixels=np.array([[unit,0,(w-1)/2],[0,unit,(h-1)/2],[0,0,1]])
        trace.matrix(pixels @ inverse @ np.linalg.inv(pixels))
    result=np.empty_like(source);valid=np.empty((h,w),dtype=bool)
    xx=(np.arange(w,dtype=np.float64)-(w-1)/2)/max(1,(h-1)/2)
    for start in range(0,h,96):
        if cancel:cancel.check()
        stop=min(h,start+96);yy=(np.arange(start,stop,dtype=np.float64)[:,None]-(h-1)/2)/max(1,(h-1)/2)
        denominator=inverse[2,0]*xx+inverse[2,1]*yy+inverse[2,2]
        denominator=np.where(np.abs(denominator)<1e-9,1e-9,denominator)
        x=(inverse[0,0]*xx+inverse[0,1]*yy+inverse[0,2])/denominator*max(1,(h-1)/2)+(w-1)/2
        y=(inverse[1,0]*xx+inverse[1,1]*yy+inverse[1,2])/denominator*max(1,(h-1)/2)+(h-1)/2
        for channel in range(3):result[start:stop,:,channel],valid[start:stop]=sample(source,x,y,channel)
    if constrain:
        l,t,r,b=constrain_bounds(valid)
        if trace is not None:trace.crop(l,t)
        return np.ascontiguousarray(result[t:b,l:r])
    return result
