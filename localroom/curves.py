"""Bounded, shape-preserving point curves in display-referred sRGB coordinates."""
from functools import lru_cache
import numpy as np

IDENTITY = ((0, 0), (1, 1))

@lru_cache(maxsize=128)
def curve_table(points):
    x, y = np.asarray(points, dtype=np.float64).T
    h = np.diff(x)
    d = np.diff(y)/h
    slopes = np.zeros(len(x))
    slopes[0], slopes[-1] = d[0], d[-1]
    for i in range(1, len(x)-1):
        if d[i-1]*d[i] > 0:
            w1, w2 = 2*h[i]+h[i-1], h[i]+2*h[i-1]
            slopes[i] = (w1+w2)/(w1/d[i-1]+w2/d[i])
    samples = np.linspace(0,1,4097)
    index = np.clip(np.searchsorted(x,samples,side='right')-1,0,len(x)-2)
    t = (samples-x[index])/h[index]
    values = ((2*t**3-3*t**2+1)*y[index] + (t**3-2*t**2+t)*h[index]*slopes[index]
              + (-2*t**3+3*t**2)*y[index+1] + (t**3-t**2)*h[index]*slopes[index+1])
    values = np.clip(values,0,1).astype(np.float32)
    values.flags.writeable = False
    return values

def map_curve(values, points):
    return np.interp(values, np.linspace(0,1,4097), curve_table(points)).astype(np.float32)
