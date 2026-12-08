"""Selective display-referred HSL mixer with overlapping circular hue bands."""
import numpy as np

COLORS = ('Red','Orange','Yellow','Green','Aqua','Blue','Purple','Magenta')
MODES = ('Hue','Saturation','Luminance')
KEYS = {f'hsl_{mode.lower()}_{color.lower()}': (m,c)
        for m,mode in enumerate(MODES) for c,color in enumerate(COLORS)}
ANCHORS = np.array([0,30,60,120,180,240,270,300,360],dtype=np.float32)/360

def mix_hsl(rgb, settings):
    high, low = rgb.max(axis=2), rgb.min(axis=2)
    chroma = high-low
    light = (high+low)*.5
    saturation = np.divide(chroma,1-np.abs(2*light-1),out=np.zeros_like(light),where=chroma>1e-7)
    divisor = np.maximum(chroma,1e-7)
    r,g,b = rgb[:,:,0],rgb[:,:,1],rgb[:,:,2]
    hue = np.where(high==r,((g-b)/divisor)%6,np.where(high==g,(b-r)/divisor+2,(r-g)/divisor+4))/6
    hue = np.where(chroma>1e-7,hue,0)
    index = np.clip(np.searchsorted(ANCHORS,hue,side='right')-1,0,7)
    fraction = (hue-ANCHORS[index])/(ANCHORS[index+1]-ANCHORS[index])
    blend = fraction*fraction*(3-2*fraction)
    changes=[]
    for values in settings:
        extended=np.asarray((*values,values[0]),dtype=np.float32)/100
        changes.append(extended[index]*(1-blend)+extended[index+1]*blend)
    changed = (chroma>1e-7) & ((changes[0]!=0)|(changes[1]!=0)|(changes[2]!=0))
    hue = (hue+changes[0]/12)%1  # Full slider travel shifts a band by 30 degrees.
    saturation = np.clip(saturation*(1+changes[1]),0,1)
    amount=changes[2]*np.clip(chroma/.1,0,1)
    light = np.where(amount>=0,light+(1-light)*amount,light*(1+amount))
    c=(1-np.abs(2*light-1))*saturation
    x=c*(1-np.abs((hue*6)%2-1))
    sector=(hue*6).astype(np.int32)%6
    zero=np.zeros_like(c)
    out=np.stack((np.select([sector==0,sector==1,sector==2,sector==3,sector==4],[c,x,zero,zero,x],default=c),
                  np.select([sector==0,sector==1,sector==2,sector==3,sector==4],[x,c,c,x,zero],default=zero),
                  np.select([sector==0,sector==1,sector==2,sector==3,sector==4],[zero,zero,x,c,c],default=x)),axis=2)
    out += (light-c*.5)[:,:,None]
    return np.clip(out,0,1), changed
