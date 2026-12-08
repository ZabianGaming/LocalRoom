from dataclasses import replace
import numpy as np
import pytest
from PIL import Image
from localroom.corrections import DEFAULTS,calibrate,optical_correction,transform_image
from localroom.geometry import apply_geometry,geometry_key
from localroom.state import Recipe,History
from localroom.imaging import decode,render,render_region,export_image

def test_calibration_neutral_primaries_and_shadow_tint():
    rgb=np.random.default_rng(2).random((20,30,3),dtype=np.float32)
    np.testing.assert_array_equal(calibrate(rgb,DEFAULTS['calibration']),rgb)
    for i in range(7):
        settings=[0]*7;settings[i]=65
        output=calibrate(rgb,settings)
        assert np.isfinite(output).all() and output.min()>=0
        assert not np.allclose(output,rgb),i
    gray=np.full((2,2,3),.4,dtype=np.float32)
    np.testing.assert_allclose(calibrate(gray,(0,30,50,-20,-30,60,20)),gray,atol=1e-6)
    tinted=calibrate(np.array([[[.1]*3,[.9]*3]],dtype=np.float32),(80,0,0,0,0,0,0))
    assert tinted[0,0,0]>tinted[0,0,1]
    assert (tinted[0,0,0]-tinted[0,0,1])>(tinted[0,1,0]-tinted[0,1,1])

def test_optical_controls_and_constrain():
    source=np.random.default_rng(3).random((80,120,3),dtype=np.float32)
    np.testing.assert_array_equal(optical_correction(source,DEFAULTS['lens']),source)
    for i in (0,1,3,4):
        settings=list(DEFAULTS['lens']);settings[i]=70
        assert not np.allclose(optical_correction(source,settings),source)
    a=optical_correction(source,(0,80,20,0,0));b=optical_correction(source,(0,80,80,0,0))
    assert not np.allclose(a,b)
    white=np.ones_like(source)
    assert optical_correction(np.ones((81,123,3),dtype=np.float32),(0,-30,50,0,0)).min()>.5
    result=optical_correction(white,(80,0,50,60,-50),constrain=True)
    assert result.shape[0]<80 and result.shape[1]<120
    np.testing.assert_allclose(result,1,atol=1e-6)

def test_transform_controls_borders_and_extremes():
    source=np.random.default_rng(4).random((80,120,3),dtype=np.float32)
    np.testing.assert_array_equal(transform_image(source,DEFAULTS['transform']),source)
    for i,value in enumerate((45,-35,6,50,80,25,-30)):
        settings=list(DEFAULTS['transform']);settings[i]=value
        changed=transform_image(source,settings)
        assert changed.shape==source.shape and not np.allclose(changed,source),i
        constrained=transform_image(np.ones_like(source),settings,True)
        np.testing.assert_allclose(constrained,1,atol=1e-6)
    assert np.isfinite(transform_image(source,(100,-100,10,-100,50,100,100),True)).all()
    for field,values in [('lens',(101,0,50,0,0)),('transform',(0,0,11,0,100,0,0)),('calibration',(0,)*6+(float('nan'),))]:
        with pytest.raises(ValueError):Recipe(**{field:values})

def test_combined_corrections_crop_history_and_export(tmp_path):
    path=tmp_path/'source.png';Image.fromarray(np.random.default_rng(7).integers(0,256,(100,140,3),dtype=np.uint8)).save(path)
    original=path.read_bytes()
    recipe=Recipe(lens=(20,40,60,10,-15),transform=(15,-20,3,10,110,0,0),constrain_crop=True,
                  calibration=(15,20,25,-30,-20,10,20),crop=(.1,.1,.8,.8),rotation=1,effects=(-30,50,0,50,0,20,25,50))
    assert geometry_key(recipe)!=geometry_key(Recipe())
    source=apply_geometry(decode(path),recipe);expected=render(source,recipe)
    np.testing.assert_array_equal(render_region(source,recipe,(2,3,15,20)),expected[3:23,2:17])
    out=tmp_path/'export.png';export_image(path,out,recipe)
    np.testing.assert_array_equal(np.asarray(Image.open(out)),expected)
    assert path.read_bytes()==original
    history=History();history.commit('Corrections',recipe)
    assert History.loads(history.dumps()).current==recipe
    restored=History.loads('{"schema":1,"cursor":0,"entries":[["Original",{}]]}').current
    assert restored.lens==Recipe().lens and restored.transform==Recipe().transform and restored.calibration==Recipe().calibration
