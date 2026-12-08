import colorsys
from dataclasses import replace
import numpy as np
import pytest
from PIL import Image
from localroom.state import Recipe, History
from localroom.hsl import mix_hsl
from localroom.imaging import render, render_region, decode, export_image, to_linear

def setting(mode,color,value):
    rows=[[0]*8 for _ in range(3)];rows[mode][color]=value
    return rows

def test_selective_channels_and_neutral_preservation():
    source=np.array([[[.8,.2,.2],[.2,.2,.8],[.4,.4,.4],[0,0,0],[1,1,1]]],dtype=np.float32)
    neutral=render(to_linear(source),Recipe())
    for mode in range(3):
        edited=render(to_linear(source),Recipe(hsl=setting(mode,0,80)))
        assert not np.array_equal(edited[:,0],neutral[:,0])
        np.testing.assert_array_equal(edited[:,1:],neutral[:,1:])
    desaturated=render(to_linear(source),Recipe(hsl=setting(1,0,-100)))
    assert np.ptp(desaturated[0,0])==0
    np.testing.assert_array_equal(render(to_linear(source),Recipe(hsl=((0,)*8,)*3)),neutral)

def test_smooth_hue_wrap_and_extremes():
    rgb=np.array([[colorsys.hls_to_rgb(h%1,.5,.6) for h in [-.00001,0,.00001,.49999,.5,.50001]]],dtype=np.float32)
    for edge in (-100,100):
        settings=setting(0,0,edge)
        result,_=mix_hsl(rgb,settings)
        assert np.max(np.abs(result[0,0]-result[0,2]))<.001
        for mode in range(3):
            for band in range(8):
                result,_=mix_hsl(rgb,setting(mode,band,edge))
                assert np.isfinite(result).all() and result.min()>=0 and result.max()<=1
    for value in (float('nan'),101,-101):
        with pytest.raises(ValueError):Recipe(hsl=setting(0,0,value))
    with pytest.raises(ValueError):Recipe(hsl=((0,)*7,)*3)

def test_hsl_history_export_and_native_region(tmp_path):
    pixels=np.random.default_rng(9).integers(0,256,(80,120,3),dtype=np.uint8)
    path=tmp_path/'source.png';Image.fromarray(pixels).save(path);original=path.read_bytes()
    recipe=Recipe(hsl=setting(2,5,-60),clarity=20,exposure=.2)
    source=decode(path);expected=render(source,recipe)
    np.testing.assert_array_equal(render_region(source,recipe,(10,15,30,40)),expected[15:55,10:40])
    out=tmp_path/'out.png';export_image(path,out,recipe)
    np.testing.assert_array_equal(np.asarray(Image.open(out)),expected)
    assert path.read_bytes()==original
    history=History();history.commit('HSL',recipe)
    assert History.loads(history.dumps()).current==recipe
    assert History.loads('{"schema":1,"cursor":0,"entries":[["Original",{}]]}').current.hsl==Recipe().hsl
