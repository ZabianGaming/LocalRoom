"""Optional real-camera integration test; never downloads anything during tests."""
from pathlib import Path
import hashlib
import numpy as np
from PIL import Image
import pytest
from localroom.imaging import decode, export_image
from localroom.state import Recipe

@pytest.mark.parametrize("filename", ["canon40d.CR2", "nikon.NEF", "kodak.KDC"])
def test_real_raw_decode_edit_export(tmp_path, filename):
    source = Path("artifacts/fixtures") / filename
    if not source.exists():
        pytest.skip(f"Local RAW fixture not present: {filename}")
    original_hash = hashlib.sha256(source.read_bytes()).digest()
    pixels = decode(source)
    assert pixels.dtype == np.float32
    assert pixels.shape[2] == 3 and min(pixels.shape[:2]) > 100
    assert np.isfinite(pixels).all()
    assert pixels.max() > pixels.min()
    output = tmp_path / "raw-edited.jpg"
    export_image(source, output, Recipe(exposure=0.4, shadows=20, vibrance=10))
    with Image.open(output) as im:
        assert im.size == (pixels.shape[1], pixels.shape[0])
        assert im.info["icc_profile"]
    assert hashlib.sha256(source.read_bytes()).digest() == original_hash
