import numpy as np
from PIL import Image
from localroom.state import Recipe, History
from localroom.imaging import process, render, render_region, export_image, decode
from localroom.operations import MemoryPolicy


def test_clarity_adds_and_softens_local_contrast_and_preserves_flat_fields():
    x = np.arange(300, dtype=np.float32)
    gray = .3 + .04 * np.sin(x / 7)
    source = np.broadcast_to(gray[None, :, None], (90, 300, 3)).copy()
    normal = process(source, Recipe())
    stronger = process(source, Recipe(clarity=100))
    softer = process(source, Recipe(clarity=-100))
    assert stronger.std() > normal.std() > softer.std()
    flat = np.full((80, 100, 3), .3, dtype=np.float32)
    np.testing.assert_allclose(process(flat, Recipe(clarity=100)), process(flat, Recipe()), atol=1e-6)


def test_clarity_strip_and_region_halos_match_full_render():
    source = np.random.default_rng(8).uniform(.05, .8, (180, 320, 3)).astype(np.float32)
    recipe = Recipe(clarity=75, exposure=.3, vibrance=20)
    whole = render(source, recipe, policy=MemoryPolicy(tile_pixels=100000))
    tiled = render(source, recipe, policy=MemoryPolicy(tile_pixels=320*7))
    np.testing.assert_array_equal(whole, tiled)
    for region in ((40, 50, 100, 90), (0, 0, 100, 90), (230, 130, 90, 50)):
        x, y, w, h = region
        np.testing.assert_array_equal(render_region(source, recipe, region), whole[y:y+h, x:x+w])


def test_clarity_history_and_export(tmp_path):
    history = History.loads('{"schema":1,"cursor":0,"entries":[["Original",{}]]}')
    assert history.current.clarity == 0
    recipe = Recipe(clarity=65)
    history.commit('Clarity', recipe)
    assert History.loads(history.dumps()).current.clarity == 65
    source, target = tmp_path/'source.png', tmp_path/'export.png'
    Image.fromarray(np.random.default_rng(9).integers(40, 180, (90, 130, 3), dtype=np.uint8)).save(source)
    expected = render(decode(source), recipe)
    export_image(source, target, recipe)
    with Image.open(target) as image:
        np.testing.assert_array_equal(np.asarray(image), expected)
