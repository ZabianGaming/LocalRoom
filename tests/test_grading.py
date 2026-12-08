from dataclasses import replace
import numpy as np
import pytest
from PIL import Image
from localroom.grading import DEFAULT, tonal_weights, apply_grading
from localroom.state import Recipe, History
from localroom.imaging import render, render_region, to_linear, decode, export_image

def test_weights_balance_blending_and_neutral():
    tone=np.array([[0,.2,.5,.8,1]],dtype=np.float32)
    weights=tonal_weights(tone,50,0)
    np.testing.assert_allclose(weights.sum(axis=2),1,atol=1e-6)
    assert weights[0,0,0]>weights[0,0,2]
    assert weights[0,-1,2]>weights[0,-1,0]
    assert tonal_weights(tone,50,100)[0,2,2]>weights[0,2,2]
    assert tonal_weights(tone,50,-100)[0,2,0]>weights[0,2,0]
    assert tonal_weights(tone,100,0)[0,0,2]>tonal_weights(tone,0,0)[0,0,2]
    source=np.full((1,5,3),.2,dtype=np.float32)
    settings=list(DEFAULT);settings[0]=240;settings[12]=100;settings[13]=-100
    np.testing.assert_array_equal(apply_grading(source,tone,settings),source)
    np.testing.assert_array_equal(render(source,Recipe(grading=settings)),render(source,Recipe()))

def test_tonal_color_and_global_luminance():
    display=np.array([[[.2]*3,[.8]*3]],dtype=np.float32)
    source=to_linear(display)
    settings=list(DEFAULT);settings[0:3]=[240,100,0];settings[6:9]=[0,100,0];settings[12]=0
    pixels=render(source,Recipe(grading=settings))
    assert pixels[0,0,2]>pixels[0,0,0]
    assert pixels[0,1,0]>pixels[0,1,2]
    settings=list(DEFAULT);settings[11]=50
    assert (render(source,Recipe(grading=settings))>render(source,Recipe())).all()
    settings[11]=-50
    assert (render(source,Recipe(grading=settings))<render(source,Recipe())).all()
    for i,v in [(0,361),(1,-1),(2,101),(12,101),(13,float('nan'))]:
        settings=list(DEFAULT);settings[i]=v
        with pytest.raises(ValueError):Recipe(grading=settings)

def test_grading_export_region_and_persistence(tmp_path):
    path=tmp_path/'input.png'
    Image.fromarray(np.random.default_rng(2).integers(0,256,(70,100,3),dtype=np.uint8)).save(path)
    original=path.read_bytes()
    recipe=Recipe(grading=(240,70,-10,30,20,15,45,65,0,300,15,5,80,-20),clarity=25)
    source=decode(path);pixels=render(source,recipe)
    np.testing.assert_array_equal(render_region(source,recipe,(5,8,25,30)),pixels[8:38,5:30])
    out=tmp_path/'out.png';export_image(path,out,recipe)
    np.testing.assert_array_equal(np.asarray(Image.open(out)),pixels)
    assert path.read_bytes()==original
    history=History();history.commit('Grade',recipe)
    assert History.loads(history.dumps()).current==recipe
    assert History.loads('{"schema":1,"cursor":0,"entries":[["Original",{}]]}').current.grading==DEFAULT
