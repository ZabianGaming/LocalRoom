"""Localroom tonal color grading: overlapping tonal weights and linear gains."""
import colorsys
import numpy as np

TONES = ('Shadows','Midtones','Highlights','Global')
DEFAULT = (0,0,0)*4 + (50,0)
SPECS = [dict(key=f'grade_{tone.lower()}_{name.lower()}',title=name,low=low,high=high,step=1,default=0)
         for tone in TONES for name,low,high in (('Hue',0,360),('Saturation',0,100),('Luminance',-100,100))]
SPECS += [dict(key='grade_blending',title='Blending',low=0,high=100,step=1,default=50),
          dict(key='grade_balance',title='Balance',low=-100,high=100,step=1,default=0)]
KEYS = {spec['key']:i for i,spec in enumerate(SPECS)}

def tonal_weights(tone, blending, balance):
    position=np.clip(tone+balance/400,0,1)
    width=.16+.34*blending/100
    weights=np.exp(-.5*((position[:,:,None]-np.array([0,.5,1],dtype=np.float32))/width)**2)
    return weights/weights.sum(axis=2,keepdims=True)

def apply_grading(rgb, tone, settings):
    if not any(settings[i] for i in (1,2,4,5,7,8,10,11)):
        return rgb
    weights=tonal_weights(tone,settings[12],settings[13])
    gain=np.zeros_like(rgb)
    for index in range(4):
        hue,saturation,luminance=settings[index*3:index*3+3]
        if saturation==0 and luminance==0:continue
        color=np.array(colorsys.hls_to_rgb((hue%360)/360,.5,1),dtype=np.float32)
        color -= color @ np.array([.2126,.7152,.0722],dtype=np.float32)
        shift=color*(saturation/100)*1.5+luminance/50
        gain += shift if index==3 else weights[:,:,index,None]*shift
    return rgb*np.exp2(gain)
