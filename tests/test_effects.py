from dataclasses import replace
import numpy as np
import pytest
from PIL import Image
from localroom.effects import DEFAULT,apply_effects
from localroom.state import Recipe,History
from localroom.imaging import render,render_region,decode,export_image
from localroom.geometry import apply_geometry
from localroom.operations import DEFAULT_POLICY

def test_vignette_directions_styles_highlights_and_controls():
    rgb=np.full((80,120,3),.8,dtype=np.float32);frame=(120,80,0,0,1,1)
    np.testing.assert_array_equal(apply_effects(rgb,DEFAULT,0,frame),rgb)
    settings=[-70,50,0,50,0,0,25,50]
    for style in range(3):
        out=apply_effects(rgb,settings,style,frame)
        assert out[0,0,0]<out[40,60,0]
        np.testing.assert_allclose(out[40,60],rgb[40,60],atol=1e-6)
        bright=settings.copy();bright[0]=70
        assert apply_effects(rgb,bright,style,frame)[0,0,0]>.8
    protected=settings.copy();protected[4]=100
    assert apply_effects(rgb,protected,0,frame)[0,0,0]>apply_effects(rgb,settings,0,frame)[0,0,0]
    base=apply_effects(rgb,settings,0,frame)
    for i,value in [(1,80),(2,80),(3,90),(4,80)]:
        candidate=settings.copy();candidate[i]=value
        assert np.max(np.abs(apply_effects(rgb,candidate,0,frame)-base))>1e-4
    rgb[:]=[.6,.3,.2]
    outputs=[apply_effects(rgb,settings,s,frame) for s in range(3)]
    assert all(not np.array_equal(outputs[i],outputs[j]) for i,j in [(0,1),(0,2),(1,2)])

def test_grain_determinism_size_roughness_and_bounds():
    rgb=np.full((70,90,3),.5,dtype=np.float32);frame=(90,70,0,0,1,1)
    settings=list(DEFAULT);settings[5]=60
    result=apply_effects(rgb,settings,0,frame)
    assert result.std()>.005
    np.testing.assert_array_equal(result,apply_effects(rgb,settings,0,frame))
    for i in (6,7):
        candidate=settings.copy();candidate[i]=90
        assert not np.array_equal(result,apply_effects(rgb,candidate,0,frame))
    for i,value in [(0,101),(6,-1),(7,float('nan'))]:
        candidate=list(DEFAULT);candidate[i]=value
        with pytest.raises(ValueError):Recipe(effects=candidate)
    with pytest.raises(ValueError):Recipe(vignette_style=3)

def test_effects_crop_tile_region_and_export_parity(tmp_path):
    path=tmp_path/'input.png'
    Image.fromarray(np.random.default_rng(1).integers(0,256,(100,150,3),dtype=np.uint8)).save(path)
    original=path.read_bytes()
    recipe=Recipe(crop=(.1,.1,.8,.8),rotation=1,effects=(-65,40,30,65,35,55,40,70),vignette_style=1,clarity=20,detail=(50,1.5,25,30,25,50,0,30,50,50))
    source=apply_geometry(decode(path),recipe);expected=render(source,recipe)
    np.testing.assert_array_equal(render(source,recipe,policy=replace(DEFAULT_POLICY,tile_pixels=source.shape[1]*7)),expected)
    for region in [(0,0,20,20),(15,25,35,30),(60,90,20,30)]:
        x,y,w,h=region
        np.testing.assert_array_equal(render_region(source,recipe,region),expected[y:y+h,x:x+w])
    out=tmp_path/'out.png';export_image(path,out,recipe)
    np.testing.assert_array_equal(np.asarray(Image.open(out)),expected)
    assert path.read_bytes()==original
    history=History();history.commit('Effects',recipe)
    assert History.loads(history.dumps()).current==recipe
    assert History.loads('{"schema":1,"cursor":0,"entries":[["Original",{}]]}').current.effects==DEFAULT
