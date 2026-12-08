"""Non-destructive geometry in oriented, straightened image coordinates."""
import math
import numpy as np
from PIL import Image
from .corrections import optical_correction, transform_image
from .retouch import apply_retouch

FIELDS = ('crop', 'rotation', 'flip_horizontal', 'flip_vertical', 'straighten')


def geometry_key(recipe, uncropped=False):
    return (tuple(recipe.crop) if not uncropped else (0, 0, 1, 1), recipe.rotation,
            recipe.flip_horizontal, recipe.flip_vertical, recipe.straighten, recipe.lens, recipe.transform, recipe.constrain_crop)


def apply_geometry(source, recipe, *, uncropped=False, cancel=None, trace=None):
    if cancel:
        cancel.check()
    result=optical_correction(apply_retouch(source,recipe.retouches,cancel),recipe.lens,cancel,recipe.constrain_crop,trace)
    if trace is not None:
        h,w=result.shape[:2]
        for _ in range(recipe.rotation):
            trace.matrix([[0,1,0],[-1,0,h-1],[0,0,1]])
            h,w=w,h
    result = np.rot90(result, -recipe.rotation)
    if recipe.flip_horizontal:
        if trace is not None:trace.matrix([[-1,0,result.shape[1]-1],[0,1,0],[0,0,1]])
        result = result[:, ::-1]
    if recipe.flip_vertical:
        if trace is not None:trace.matrix([[1,0,0],[0,-1,result.shape[0]-1],[0,0,1]])
        result = result[::-1]
    angle = recipe.straighten
    if angle:
        h, w = result.shape[:2]
        radians = abs(math.radians(angle))
        sin, cos = math.sin(radians), math.cos(radians)
        # Largest centered rectangle within a rotated rectangle; no black corners.
        longer, shorter = max(w, h), min(w, h)
        if shorter <= 2 * sin * cos * longer or abs(cos-sin) < 1e-8:
            x = .5 * shorter
            rw, rh = (x / sin, x / cos) if w >= h else (x / cos, x / sin)
        else:
            divisor = cos * cos - sin * sin
            rw, rh = (w*cos-h*sin)/divisor, (h*cos-w*sin)/divisor
        out_w, out_h = max(1, min(w, math.floor(rw))), max(1, min(h, math.floor(rh)))
        left, top = (w-out_w)//2, (h-out_h)//2
        if trace is not None:
            c,s=math.cos(math.radians(angle)),math.sin(math.radians(angle))
            cx,cy=(w-1)/2,(h-1)/2
            trace.matrix([[c,s,cx-c*cx-s*cy],[-s,c,cy+s*cx-c*cy],[0,0,1]])
            trace.crop(left,top)
        channels = []
        for c in range(3):
            if cancel:
                cancel.check()
            plane = Image.fromarray(np.ascontiguousarray(result[:, :, c]))
            plane = plane.rotate(-angle, resample=Image.Resampling.BICUBIC, expand=False)
            channels.append(np.asarray(plane)[top:top+out_h, left:left+out_w])
        result = np.maximum(np.stack(channels, axis=2), 0)
    result=transform_image(result,recipe.transform,recipe.constrain_crop,cancel,trace)
    if not uncropped:
        x, y, width, height = recipe.crop
        h, w = result.shape[:2]
        left, top = min(w-1, round(x*w)), min(h-1, round(y*h))
        right, bottom = min(w, max(left+1, round((x+width)*w))), min(h, max(top+1, round((y+height)*h)))
        if trace is not None:trace.crop(left,top)
        result = result[top:bottom, left:right]
    return np.ascontiguousarray(result)
