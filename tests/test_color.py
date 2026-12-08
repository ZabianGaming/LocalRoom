from io import BytesIO
import json
import numpy as np
from PIL import Image, ImageCms
import pytest
from localroom.color import Profile, ColorSettings, SRGB_PROFILE, display_p3_profile, convert_output
from localroom.imaging import decode, render, export_image
from localroom.operations import Cancellation, OperationCancelled, MemoryPolicy
from localroom.state import Recipe

def swatches():
    return np.array([[[255, 0, 0], [0, 255, 0], [0, 0, 255], [128, 128, 128], [0, 0, 0], [255, 255, 255]]], dtype=np.uint8)

def test_p3_conversion_changes_values_and_preserves_appearance():
    pixels = swatches()
    profile = display_p3_profile()
    converted = convert_output(pixels, profile)
    assert not np.array_equal(converted, pixels)
    # Independent reverse transform: encoded values differ, represented colors agree.
    restored = ImageCms.profileToProfile(Image.fromarray(converted), BytesIO(profile.data),
        BytesIO(SRGB_PROFILE.data), outputMode="RGB", renderingIntent=1,
        flags=ImageCms.Flags.BLACKPOINTCOMPENSATION)
    # Saturated colors are sensitive to 8-bit quantization after the inverse transform.
    assert np.abs(np.asarray(restored).astype(int) - pixels.astype(int)).max() <= 8
    np.testing.assert_array_equal(convert_output(pixels), pixels)

@pytest.mark.parametrize("intent", [0, 1])
def test_icc_strip_conversion_matches_whole_frame(intent):
    pixels = np.random.default_rng(37).integers(0, 256, (37, 91, 3), dtype=np.uint8)
    p3 = display_p3_profile()
    expected = ImageCms.profileToProfile(Image.fromarray(pixels), BytesIO(SRGB_PROFILE.data),
        BytesIO(p3.data), outputMode="RGB", renderingIntent=intent,
        flags=ImageCms.Flags.BLACKPOINTCOMPENSATION)
    actual = convert_output(pixels, p3, intent=intent, policy=MemoryPolicy(tile_pixels=91))
    np.testing.assert_array_equal(actual, np.asarray(expected))

def test_custom_profile_png_export_converts_and_embeds(tmp_path):
    source = tmp_path / "source.png"
    Image.fromarray(swatches()).save(source)
    target = tmp_path / "p3.png"
    p3 = display_p3_profile()
    recipe = Recipe(exposure=-0.25)
    export_image(source, target, recipe, output_profile=p3)
    with Image.open(target) as image:
        assert image.info["icc_profile"] == p3.data
        np.testing.assert_array_equal(np.asarray(image), convert_output(render(decode(source), recipe), p3))
    # Existing input-profile handling should reimport the exported appearance.
    recovered = render(decode(target), Recipe())
    expected = render(decode(source), recipe)
    assert np.abs(recovered.astype(int) - expected.astype(int)).max() <= 8

def test_settings_snapshot_survives_profile_deletion_and_atomic_failure(tmp_path, monkeypatch):
    profile_path = tmp_path / "monitor.icc"
    profile_path.write_bytes(display_p3_profile().data)
    settings = ColorSettings({"Display 1": Profile.from_file(profile_path)}, display_p3_profile(), 0)
    path = tmp_path / "color.json"
    settings.save(path)
    profile_path.unlink()
    restored = ColorSettings.load(path)
    assert restored == settings
    original = path.read_bytes()
    def fail(*args):
        raise OSError("simulated disk failure")
    monkeypatch.setattr("localroom.color.os.replace", fail)
    with pytest.raises(OSError):
        ColorSettings().save(path)
    assert path.read_bytes() == original
    assert not list(tmp_path.glob(".color-*"))

def test_invalid_profiles_and_settings_are_rejected(tmp_path):
    with pytest.raises(ValueError):
        Profile(b"not an ICC profile" * 12)
    lab = ImageCms.ImageCmsProfile(ImageCms.createProfile("LAB")).tobytes()
    with pytest.raises(ValueError, match="RGB ICC"):
        Profile(lab)
    path = tmp_path / "color.json"
    path.write_text(json.dumps({"schema": 50}), encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported"):
        ColorSettings.load(path)

def test_cancelled_color_transform():
    token = Cancellation()
    token.cancel()
    with pytest.raises(OperationCancelled):
        convert_output(swatches(), display_p3_profile(), cancel=token)
