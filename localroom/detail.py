"""Finite-support CPU sharpening and edge-aware luminance/chroma denoising."""
import math
import numpy as np

DEFINITIONS = (
    ('sharp_amount','Amount',0,150,1,0), ('sharp_radius','Radius',.5,3,.1,1),
    ('sharp_detail','Detail',0,100,1,25), ('sharp_masking','Masking',0,100,1,0),
    ('noise_luminance','Luminance',0,100,1,0), ('noise_detail','Detail',0,100,1,50),
    ('noise_contrast','Contrast',0,100,1,0), ('noise_color','Color',0,100,1,0),
    ('noise_color_detail','Color Detail',0,100,1,50), ('noise_smoothness','Smoothness',0,100,1,50))
SPECS=[dict(key='detail_'+key,title=title,low=lo,high=hi,step=step,default=default,decimals=1 if step<1 else 0)
       for key,title,lo,hi,step,default in DEFINITIONS]
KEYS={s['key']:i for i,s in enumerate(SPECS)}
DEFAULT=tuple(s['default'] for s in SPECS)

def active(settings):
    return bool(settings[0] or settings[4] or settings[7])

def radius(sigma):return max(1,math.ceil(3*max(.15,sigma)))

def halo(settings, scale=1):
    nr=max(radius(2*scale) if settings[4] else 0,
           radius((1+settings[9]/25)*scale) if settings[7] else 0)
    sharp=max(radius(settings[1]*scale),radius(.5*scale),radius(scale)+1) if settings[0] else 0
    return nr+sharp

def blur(values,sigma):
    sigma=max(.15,sigma);r=radius(sigma)
    offsets=np.arange(-r,r+1);weights=np.exp(-.5*(offsets/sigma)**2);weights/=weights.sum()
    result=values
    for axis in (0,1):
        padding=[(0,0)]*values.ndim;padding[axis]=(r,r)
        padded=np.pad(result,padding,mode='edge');out=np.zeros_like(result)
        for i,w in enumerate(weights):
            sl=[slice(None)]*values.ndim;sl[axis]=slice(i,i+result.shape[axis])
            out+=padded[tuple(sl)]*w
        result=out
    return result

def denoise(values,sigma,amount,detail,contrast=0):
    mean=blur(values,sigma)
    variance=np.maximum(blur(values*values,sigma)-mean*mean,0)
    threshold=(.004+.09*amount/100)*(1-.85*detail/100)
    preserve=variance/(variance+threshold**2+1e-12)
    preserve=np.clip(preserve+contrast/100*(1-preserve)*.8,0,1)
    return values+(mean-values)*(amount/100)*(1-preserve)

def process_detail(rgb,settings,scale=1):
    if not active(settings):return rgb
    amount,sharp_radius,sharp_detail,masking,lum,lum_detail,contrast,color,color_detail,smoothness=settings
    y=rgb @ np.array([.2126,.7152,.0722],dtype=np.float32)
    chroma=rgb-y[:,:,None]
    if lum:y=denoise(y,2*scale,lum,lum_detail,contrast)
    if color:chroma=denoise(chroma,(1+smoothness/25)*scale,color,color_detail)
    if amount:
        coarse=y-blur(y,sharp_radius*scale)
        fine=y-blur(y,.5*scale)
        residual=(1-sharp_detail/100)*coarse+(sharp_detail/100)*fine*1.5
        mask=1
        if masking:
            base=blur(y,scale);p=np.pad(base,1,mode='edge')
            edge=np.sqrt(((p[1:-1,2:]-p[1:-1,:-2])*.5)**2+((p[2:,1:-1]-p[:-2,1:-1])*.5)**2)
            threshold=.002+.1*(masking/100)**2
            mask=np.clip(edge/threshold,0,1)**2
        y=y+residual*(amount/100)*mask
    return np.clip(y[:,:,None]+chroma,0,1).astype(np.float32)
