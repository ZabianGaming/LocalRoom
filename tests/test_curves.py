import numpy as np
import pytest
from PIL import Image
from localroom.curves import curve_table, IDENTITY
from localroom.state import Recipe, History
from localroom.imaging import render, decode, export_image, to_linear, render_region


def test_curve_interpolation_bounds_and_validation():
    for points in [IDENTITY, ((0,0),(.25,.1),(.75,.9),(1,1)), ((0,1),(.5,0),(1,1))]:
        table=curve_table(points)
        assert np.isfinite(table).all() and table.min()>=0 and table.max()<=1
        for x,y in points:
            assert table[round(x*4096)]==pytest.approx(y,abs=1e-6)
    table=curve_table(((0,0),(.25,.1),(.75,.9),(1,1)))
    assert np.all(np.diff(table)>=0)
    for points in [((0,0),(.5,.4),(.5,.8),(1,1)), ((0,0),(1,float('nan'))), ((.1,0),(1,1))]:
        with pytest.raises(ValueError): Recipe(curves=(points,)*4)


def test_curve_channels_export_region_and_history(tmp_path):
    pixels=np.arange(256,dtype=np.uint8).reshape(16,16,1).repeat(3,axis=2)
    source=tmp_path/'source.png';Image.fromarray(pixels).save(source)
    original=source.read_bytes()
    red=((0,0),(.5,.8),(1,1))
    recipe=Recipe(curves=(IDENTITY,red,IDENTITY,IDENTITY))
    decoded=decode(source)
    result=render(decoded,recipe)
    assert result[8,0,0]>pixels[8,0,0]+50
    np.testing.assert_array_equal(result[:,:,1:],pixels[:,:,1:])
    np.testing.assert_array_equal(render(decoded,Recipe()),pixels)
    np.testing.assert_array_equal(render_region(decoded,recipe,(2,3,8,9)),result[3:12,2:10])
    out=tmp_path/'out.png';export_image(source,out,recipe)
    np.testing.assert_array_equal(np.asarray(Image.open(out)),result)
    assert source.read_bytes()==original
    history=History();history.commit('Curve',recipe)
    assert History.loads(history.dumps()).current==recipe
    # Old recipes without curve fields remain neutral.
    assert History.loads('{"schema":1,"cursor":0,"entries":[["Original",{}]]}').current.curves==(IDENTITY,)*4


def test_combined_curve_then_channel_curve():
    values=to_linear(np.full((1,1,3),.5,dtype=np.float32))
    master=((0,0),(.5,.75),(1,1))
    blue=((0,0),(.75,.25),(1,1))
    result=render(values,Recipe(curves=(master,IDENTITY,IDENTITY,blue)))
    np.testing.assert_allclose(result[0,0],[191,191,64],atol=1)
