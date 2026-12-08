import hashlib
from pathlib import Path
import numpy as np
from PIL import Image
import pytest
from localroom.catalog import Catalog
from localroom.state import Recipe, History
from localroom.imaging import decode, render, process, export_image, to_linear, to_display

def test_neutral_roundtrip_and_float_precision():
    pixels = np.arange(256, dtype=np.uint8).reshape(16, 16, 1).repeat(3, axis=2)
    linear = to_linear(pixels / 255)
    assert linear.dtype == np.float32
    np.testing.assert_array_equal(render(linear, Recipe()), pixels)
    values = np.linspace(0.1, 0.2, 4096, dtype=np.float32).reshape(64, 64, 1).repeat(3, axis=2)
    result = process(values, Recipe(exposure=0.35))
    assert np.unique(result[:, :, 0]).size == 4096
    assert result.dtype == np.float32

def test_exposure_is_stops_and_input_is_immutable():
    source = np.full((4, 4, 3), 0.18, dtype=np.float32)
    original = source.copy()
    np.testing.assert_allclose(process(source, Recipe(exposure=1)), 0.36, atol=1e-6)
    np.testing.assert_array_equal(source, original)

def test_history_branch_persistence_and_version_rejection(tmp_path):
    history = History()
    history.commit("Exposure", Recipe(exposure=1))
    history.commit("Contrast", Recipe(exposure=1, contrast=20))
    history.move(-1)
    catalog = Catalog(tmp_path / "catalog.db")
    catalog.save(tmp_path / "source.jpg", history)
    catalog.close()
    catalog = Catalog(tmp_path / "catalog.db")
    loaded = catalog.load(tmp_path / "source.jpg")
    assert loaded.current.exposure == 1 and loaded.current.contrast == 0
    loaded.move(1)
    assert loaded.current.contrast == 20
    loaded.move(-1)
    loaded.commit("New branch", Recipe(saturation=-100))
    assert len(loaded.entries) == 3
    assert loaded.current.saturation == -100
    catalog.close()
    with pytest.raises(ValueError):
        Recipe(engine_version=2)
    with pytest.raises(ValueError):
        Recipe(exposure=float("nan"))

def test_orientation_export_profile_and_original_safety(tmp_path):
    source = tmp_path / "original.jpg"
    exif = Image.Exif()
    exif[274] = 6
    Image.new("RGB", (80, 40), (100, 130, 180)).save(source, exif=exif)
    checksum = hashlib.sha256(source.read_bytes()).hexdigest()
    decoded = decode(source)
    assert decoded.shape == (80, 40, 3)
    destination = tmp_path / "edited.png"
    recipe = Recipe(exposure=0.5, saturation=20)
    export_image(source, destination, recipe)
    with Image.open(destination) as im:
        assert im.info["icc_profile"]
        np.testing.assert_array_equal(np.asarray(im), render(decoded, recipe))
    with pytest.raises(ValueError):
        export_image(source, source, recipe)
    with pytest.raises(FileExistsError):
        export_image(source, destination, recipe)
    assert hashlib.sha256(source.read_bytes()).hexdigest() == checksum
    assert not list(tmp_path.glob(".localroom-*"))

def test_parameter_extremes_are_finite():
    from localroom.state import CONTROLS
    source = np.random.default_rng(17).random((40, 60, 3), dtype=np.float32) * 4
    for edge in (0, 1):
        recipe = Recipe(**{name: bounds[edge] for name, bounds in CONTROLS.items()})
        assert np.isfinite(process(source, recipe)).all()

def test_export_failure_does_not_publish_partial_file(tmp_path, monkeypatch):
    source = tmp_path / "source.png"
    Image.new("RGB", (10, 10)).save(source)
    def fail(*args, **kwargs):
        raise OSError("simulated encoder failure")
    monkeypatch.setattr(Image.Image, "save", fail)
    destination = tmp_path / "edited.png"
    with pytest.raises(OSError):
        export_image(source, destination, Recipe())
    assert not destination.exists()
    assert not list(tmp_path.glob(".localroom-*"))
