from dataclasses import replace
from pathlib import Path
import numpy as np
from PIL import Image
import pytest
from localroom.imaging import decode, render, process, to_display, export_image
from localroom.operations import Cancellation, OperationCancelled, MemoryPolicy
from localroom.state import Recipe

def test_strip_render_matches_whole_frame_without_seams():
    source = np.random.default_rng(91).random((513, 117, 3), dtype=np.float32) * 2
    recipe = Recipe(exposure=-0.4, temperature=12, tint=-7, contrast=24,
                    highlights=-30, shadows=45, whites=10, blacks=-20, vibrance=19, saturation=-10)
    expected = np.rint(to_display(process(source, recipe)) * 255).astype(np.uint8)
    for tile_pixels in (117, 1000, 262144):
        np.testing.assert_array_equal(render(source, recipe, policy=MemoryPolicy(tile_pixels=tile_pixels)), expected)

def test_render_cancellation_between_strips():
    source = np.ones((100, 100, 3), dtype=np.float32)
    token = Cancellation()
    progress = []
    def callback(value):
        progress.append(value)
        token.cancel()
    with pytest.raises(OperationCancelled):
        render(source, Recipe(), cancel=token, policy=MemoryPolicy(tile_pixels=100), progress=callback)
    assert progress == [0.01]

def test_memory_check_before_raster_conversion(tmp_path, monkeypatch):
    path = tmp_path / "photo.png"
    Image.new("RGB", (1500, 1200)).save(path)
    def forbidden(*args, **kwargs):
        pytest.fail("Should reject before pixel conversion")
    monkeypatch.setattr(Image.Image, "convert", forbidden)
    with pytest.raises(ValueError, match="above the 64 MiB limit"):
        decode(path, policy=MemoryPolicy(64))

def test_cancelled_export_during_encode_leaves_no_output(tmp_path, monkeypatch):
    source = tmp_path / "source.png"
    Image.new("RGB", (30, 20), "red").save(source)
    token = Cancellation()
    original_save = Image.Image.save
    def save_and_cancel(*args, **kwargs):
        original_save(*args, **kwargs)
        token.cancel()
    monkeypatch.setattr(Image.Image, "save", save_and_cancel)
    target = tmp_path / "output.png"
    with pytest.raises(OperationCancelled):
        export_image(source, target, Recipe(), cancel=token)
    assert not target.exists()
    assert not list(tmp_path.glob(".localroom-*"))

def test_precancelled_operation_does_not_read_source(tmp_path):
    token = Cancellation()
    token.cancel()
    with pytest.raises(OperationCancelled):
        decode(tmp_path / "does-not-exist.jpg", cancel=token)
    with pytest.raises(OperationCancelled):
        export_image(tmp_path / "missing.jpg", tmp_path / "export.jpg", Recipe(), cancel=token)
