from dataclasses import replace
import numpy as np
import pytest
from PIL import Image
from localroom.detail import DEFAULT, process_detail
from localroom.state import Recipe,History
from localroom.imaging import render,render_region,process,to_display,decode,export_image
from localroom.operations import DEFAULT_POLICY

def test_noise_reduction_sharpening_and_masking():
    rng=np.random.default_rng(7)
    noise=rng.normal(0,.03,(80,100,1)).astype(np.float32)
    gray=np.repeat(.4+noise,3,axis=2)
    values=list(DEFAULT);values[4]=100;values[5]=0
    reduced=process_detail(gray,values)
    assert reduced[10:-10,10:-10,0].std()<gray[10:-10,10:-10,0].std()*.65
    colored=np.clip(.4+rng.normal(0,.04,(80,100,3)),0,1).astype(np.float32)
    values=list(DEFAULT);values[7]=100;values[8]=0
    reduced=process_detail(colored,values)
    assert np.std(reduced[:,:,0]-reduced[:,:,1])<np.std(colored[:,:,0]-colored[:,:,1])*.65
    edge=np.full((50,80,3),.3,dtype=np.float32);edge[:,40:]=.7
    values=list(DEFAULT);values[0]=100
    sharp=process_detail(edge,values)
    assert sharp[25,40,0]>.7 and sharp[25,39,0]<.3
    unmasked=process_detail(gray,values);values[3]=100;masked=process_detail(gray,values)
    assert np.std(masked-gray)<np.std(unmasked-gray)
    np.testing.assert_array_equal(process_detail(gray,DEFAULT),gray)

def test_every_detail_control_changes_active_output():
    rng=np.random.default_rng(10)
    source=np.clip(rng.normal(.4,.05,(45,60,3)),0,1).astype(np.float32)
    source[:,30:]+=.2
    settings=[70,1,25,20,65,50,20,65,50,50]
    baseline=process_detail(source,settings)
    for i,value in enumerate([140,2.3,85,85,95,90,90,95,90,90]):
        candidate=settings.copy();candidate[i]=value
        assert np.max(np.abs(process_detail(source,candidate)-baseline))>1e-6,i
    for i,value in [(0,151),(1,.4),(4,float('nan'))]:
        candidate=list(DEFAULT);candidate[i]=value
        with pytest.raises(ValueError):Recipe(detail=candidate)

def test_detail_tiles_regions_export_and_legacy(tmp_path):
    path=tmp_path/'input.png'
    Image.fromarray(np.random.default_rng(6).integers(0,256,(90,110,3),dtype=np.uint8)).save(path)
    original=path.read_bytes();source=decode(path)
    recipe=Recipe(detail=(90,1.7,60,35,60,40,20,75,40,80),clarity=30)
    expected=render(source,recipe)
    tiled=render(source,recipe,policy=replace(DEFAULT_POLICY,tile_pixels=110*9))
    np.testing.assert_array_equal(tiled,expected)
    for x,y,w,h in [(0,0,25,20),(35,32,20,25),(85,70,25,20)]:
        np.testing.assert_array_equal(render_region(source,recipe,(x,y,w,h)),expected[y:y+h,x:x+w])
    live=render_region(source,recipe,(35,32,20,25),scale=.85)
    assert live.size and np.isfinite(live).all()
    out=tmp_path/'out.png';export_image(path,out,recipe)
    np.testing.assert_array_equal(np.asarray(Image.open(out)),expected)
    assert path.read_bytes()==original
    history=History();history.commit('Detail',recipe)
    assert History.loads(history.dumps()).current==recipe
    assert History.loads('{"schema":1,"cursor":0,"entries":[["Original",{}]]}').current.detail==DEFAULT
