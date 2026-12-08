from dataclasses import replace
import numpy as np
import pytest
from PIL import Image
from localroom.retouch import Retouch,apply_retouch,choose_source
from localroom.state import Recipe,History
from localroom.coordinates import GeometryMap
from localroom.geometry import apply_geometry
from localroom.imaging import decode,render,export_image


def test_clone_feather_opacity_and_frozen_overlap():
    source=np.zeros((100,120,3),np.float32);source[20:50,10:40]=.8
    original=source.copy()
    op=Retouch('clone',((.7,.35),),.1,(.2,.35),.5,.5)
    result=apply_retouch(source,(op,))
    np.testing.assert_allclose(result[35,84],.4,atol=1e-6)
    np.testing.assert_array_equal(result[0],source[0])
    np.testing.assert_array_equal(source,original)
    # Repeated/overlapping dabs do not compound opacity or sample their own paint.
    repeated=replace(op,points=(op.points[0],op.points[0],(.72,.35)))
    np.testing.assert_allclose(apply_retouch(source,(repeated,))[35,84],.4,atol=1e-6)
    ramp=np.repeat(np.linspace(0,1,120,dtype=np.float32)[None,:,None],100,axis=0).repeat(3,axis=2)
    stroke=Retouch('clone',((.4,.5),(.65,.5)),.1,(.35,.5),0,1)
    painted=apply_retouch(ramp,(stroke,))
    np.testing.assert_allclose(painted[50,70],ramp[50,64],atol=1e-6)


def test_heal_matches_target_ring_and_auto_source():
    source=np.full((100,120,3),.4,np.float32);source[47:53,57:63]=.01
    point=(.5,.5);donor=choose_source(source,point,.1)
    result=apply_retouch(source,(Retouch('heal',(point,),.1,donor),))
    np.testing.assert_allclose(result[50,60],.4,atol=1e-6)
    source[15:45,5:35]=.8
    result=apply_retouch(source,(Retouch('heal',(point,),.1,(20.5/120,30.5/100)),))
    np.testing.assert_allclose(result[50,60],.4,atol=1e-5)
    with pytest.raises(ValueError):choose_source(source,point,.5)


def test_red_eye_preserves_neutrals_catchlights_and_outside():
    source=np.full((80,100,3),.2,np.float32)
    source[33:47,43:57]=[.9,.08,.06];source[38:40,48:50]=1
    source[2,2]=[.9,.08,.06]
    result=apply_retouch(source,(Retouch('red_eye',((.5,.5),),.15,feather=.2),))
    assert result[42,52,0]<.1
    np.testing.assert_array_equal(result[38:40,48:50],source[38:40,48:50])
    np.testing.assert_array_equal(result[2,2],source[2,2])
    np.testing.assert_array_equal(result[:,:,1:],source[:,:,1:])


@pytest.mark.parametrize('kwargs',[dict(mode='bad'),dict(radius=0),dict(radius=float('nan')),dict(points=()),dict(points=((2,0),)),dict(opacity=2),dict(feather=-1),dict(source=(float('inf'),0))])
def test_invalid_retouch(kwargs):
    values=dict(mode='clone',points=((.5,.5),),radius=.1);values.update(kwargs)
    with pytest.raises(ValueError):Retouch(**values)


def test_saved_retouch_export_geometry_and_original(tmp_path):
    path=tmp_path/'source.png'
    pixels=np.random.default_rng(4).integers(0,256,(100,160,3),dtype=np.uint8)
    Image.fromarray(pixels).save(path);original=path.read_bytes()
    recipe=Recipe(retouches=(Retouch('clone',((.5,.5),(.6,.5)),.07,(.2,.2)),Retouch('red_eye',((.4,.4),),.1)),rotation=1,straighten=5,crop=(.1,.1,.8,.8))
    history=History();history.commit('Retouch',recipe)
    assert History.loads(history.dumps()).current==recipe
    output=tmp_path/'result.png';export_image(path,output,recipe)
    expected=render(apply_geometry(decode(path),recipe),recipe)
    np.testing.assert_array_equal(np.asarray(Image.open(output)),expected)
    assert path.read_bytes()==original
    assert History.loads('{"schema":1,"cursor":0,"entries":[["Original",{}]]}').current.retouches==()


@pytest.mark.parametrize('recipe',[Recipe(rotation=1,flip_horizontal=True,crop=(.1,.2,.7,.7)),Recipe(rotation=3,flip_vertical=True,straighten=8,crop=(.1,.1,.8,.8)),Recipe(lens=(25,0,50,0,0),transform=(10,-8,2,0,100,0,0),constrain_crop=True)])
def test_geometry_mapping_matches_pixels(recipe):
    h,w=150,200;y,x=np.mgrid[:h,:w]
    source=np.stack((x/w,y/h,np.zeros_like(x)),axis=2).astype(np.float32)
    trace=GeometryMap(source.shape);result=apply_geometry(source,recipe,trace=trace)
    for u,v in ((.3,.3),(.5,.5),(.7,.6)):
        px,py=int(result.shape[1]*u),int(result.shape[0]*v)
        sx,sy=trace.map((px,py))
        np.testing.assert_allclose(trace.map((sx,sy),forward=True),(px,py),atol=1e-5)
        np.testing.assert_allclose(result[py,px,:2],(sx/w,sy/h),atol=.002)
