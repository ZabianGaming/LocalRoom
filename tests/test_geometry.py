import numpy as np
import pytest
from PIL import Image
from localroom.geometry import apply_geometry
from localroom.state import Recipe, History
from localroom.imaging import decode, render, export_image


def test_crop_rotation_flips_and_history():
    source = np.arange(12*18*3, dtype=np.float32).reshape(12,18,3)
    original = source.copy()
    recipe = Recipe(rotation=1, flip_horizontal=True, crop=(.25, 0, .5, 1))
    expected = np.rot90(source, -1)[:, ::-1][:, 3:9]
    np.testing.assert_array_equal(apply_geometry(source, recipe), expected)
    np.testing.assert_array_equal(apply_geometry(source, Recipe(flip_vertical=True)), source[::-1])
    np.testing.assert_array_equal(source, original)
    history = History()
    history.commit('Crop', recipe)
    restored = History.loads(history.dumps())
    assert restored.current == recipe
    restored.move(-1)
    assert restored.current.crop == (0,0,1,1)


@pytest.mark.parametrize('shape', [(100,200,3), (200,100,3), (100,100,3)])
@pytest.mark.parametrize('angle', [-45, -12, 1, 30, 45])
def test_straightening_trims_empty_corners(shape, angle):
    result = apply_geometry(np.ones(shape, dtype=np.float32), Recipe(straighten=angle))
    assert result.shape[0] <= shape[0] and result.shape[1] <= shape[1]
    np.testing.assert_allclose(result, 1, atol=1e-6)


def test_geometry_export_matches_preview_and_preserves_original(tmp_path):
    path = tmp_path/'source.png'
    pixels = np.random.default_rng(4).integers(0,256,(100,160,3),dtype=np.uint8)
    Image.fromarray(pixels).save(path)
    original = path.read_bytes()
    recipe = Recipe(rotation=3, flip_vertical=True, straighten=6, crop=(.1,.2,.7,.6), exposure=.5)
    expected = render(apply_geometry(decode(path), recipe), recipe)
    output = tmp_path/'export.png'
    export_image(path, output, recipe)
    np.testing.assert_array_equal(np.asarray(Image.open(output)), expected)
    assert path.read_bytes() == original


@pytest.mark.parametrize('values', [dict(crop=(-.1,0,1,1)), dict(crop=(0,0,0,1)), dict(rotation=4), dict(straighten=46)])
def test_invalid_geometry(values):
    with pytest.raises(ValueError):
        Recipe(**values)
