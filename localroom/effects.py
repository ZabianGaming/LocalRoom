"""Post-crop vignette and deterministic grain in full-image coordinates."""
import numpy as np

STYLES=('Highlight Priority','Color Priority','Paint Overlay')
DEFINITIONS=(('vignette_amount','Amount',-100,100,0),('vignette_midpoint','Midpoint',0,100,50),
 ('vignette_roundness','Roundness',-100,100,0),('vignette_feather','Feather',0,100,50),
 ('vignette_highlights','Highlights',0,100,0),('grain_amount','Amount',0,100,0),
 ('grain_size','Size',0,100,25),('grain_roughness','Roughness',0,100,50))
SPECS=[dict(key='effect_'+k,title=t,low=lo,high=hi,step=1,default=d) for k,t,lo,hi,d in DEFINITIONS]
KEYS={s['key']:i for i,s in enumerate(SPECS)}
DEFAULT=tuple(s['default'] for s in SPECS)

def noise(x,y,cell):
    x=x/cell;y=y/cell
    ix=np.floor(x).astype(np.int64);iy=np.floor(y).astype(np.int64)
    fx=x-ix;fy=y-iy;fx=fx*fx*(3-2*fx);fy=fy*fy*(3-2*fy)
    def sample(a,b):
        n=a.astype(np.uint64)*np.uint64(374761393)+b.astype(np.uint64)*np.uint64(668265263)+np.uint64(1447)
        n=(n^(n>>np.uint64(13)))*np.uint64(1274126177)
        n=n^(n>>np.uint64(16))
        return (n & np.uint64(0xffffffff)).astype(np.float64)/4294967295*2-1
    return ((sample(ix,iy)*(1-fx)+sample(ix+1,iy)*fx)*(1-fy)+
            (sample(ix,iy+1)*(1-fx)+sample(ix+1,iy+1)*fx)*fy)

def apply_effects(rgb,settings,style,frame,start=0):
    amount,midpoint,roundness,feather,highlights,grain,size,roughness=settings
    if not amount and not grain:return rgb
    width,height,left,top,sx,sy=frame
    x=left+(np.arange(rgb.shape[1],dtype=np.float64)[None,:]+.5)*sx
    y=top+(np.arange(start,start+rgb.shape[0],dtype=np.float64)[:,None]+.5)*sy
    out=rgb
    if amount:
        nx=np.abs((x-width/2)/(width/2));ny=np.abs((y-height/2)/(height/2))
        circular=max(0,roundness)/100
        nx*=1+circular*(width/min(width,height)-1)
        ny*=1+circular*(height/min(width,height)-1)
        power=2+max(0,-roundness)/100*6
        distance=(nx**power+ny**power)**(1/power)
        boundary=.3+midpoint/100
        softness=.002+feather/100*.8
        mask=np.clip((distance-boundary+softness/2)/softness,0,1)
        mask=mask*mask*(3-2*mask)
        if amount<0 and style!=2:
            lum=rgb @ np.array([.2126,.7152,.0722],dtype=np.float32)
            mask*=1-highlights/100*np.clip((lum-.5)*2,0,1)**2
        strength=mask[:,:,None]*abs(amount)/100
        if style==2:
            out=rgb*(1-strength)+(strength if amount>0 else 0)
        elif style==1:
            gain=np.exp2(mask[:,:,None]*amount/100*3)
            if amount>0:gain=np.minimum(gain,1/np.maximum(rgb.max(axis=2,keepdims=True),1e-6))
            out=rgb*gain
        else:
            linear=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
            linear=np.clip(linear*np.exp2(mask[:,:,None]*amount/100*4),0,1)
            out=np.where(linear<=.0031308,linear*12.92,1.055*linear**(1/2.4)-.055)
    if grain:
        cell=.6+size/18
        rough=roughness/100
        texture=noise(x,y,cell)*(1-.6*rough)+noise(x+137,y+59,max(.5,cell*.3))*.6*rough
        # Downsampled previews approximate the averaging of native grain.
        attenuation=min(1,cell/max(sx,sy))
        lum=out @ np.array([.2126,.7152,.0722],dtype=np.float32)
        envelope=.25+.75*np.sqrt(np.clip(4*lum*(1-lum),0,1))
        out=out+texture[:,:,None]*(grain/100)*.22*attenuation*envelope[:,:,None]
    return np.clip(out,0,1).astype(np.float32)
