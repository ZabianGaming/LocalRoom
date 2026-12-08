"""ICC output transforms and locally persisted profile snapshots.

The v1 renderer supplies encoded 8-bit sRGB. ICC conversion is an output stage;
it does not change recipes, working-space gamut, or processing-version behavior.
"""
from base64 import b64decode, b64encode
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from collections import OrderedDict
from threading import local
import json
import os
import tempfile
import numpy as np
from PIL import Image, ImageCms
from .operations import checkpoint, DEFAULT_POLICY

MAX_PROFILE_BYTES = 4 * 1024 * 1024
SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
_cache = local()

@dataclass(frozen=True)
class Profile:
    data: bytes
    description: str = field(init=False)

    def __post_init__(self):
        if not isinstance(self.data, bytes) or not 128 <= len(self.data) <= MAX_PROFILE_BYTES:
            raise ValueError("ICC profile must be between 128 bytes and 4 MiB.")
        try:
            profile = ImageCms.ImageCmsProfile(BytesIO(self.data))
            if profile.profile.xcolor_space.strip() != "RGB":
                raise ValueError("Select an RGB ICC profile; CMYK, Lab, and XYZ output are not supported.")
            if profile.profile.device_class.strip() not in {"mntr", "prtr", "scnr", "spac"}:
                raise ValueError("Device-link and abstract ICC profiles are not supported.")
            description = profile.profile.profile_description.strip() or "RGB ICC profile"
            if description == "sP3C":
                description = "Display P3 (compatibility)"
            object.__setattr__(self, "description", description)
            # Validate that this profile can actually be used as an RGB destination.
            ImageCms.buildTransformFromOpenProfiles(SRGB, profile, "RGB", "RGB", renderingIntent=1,
                                                    flags=ImageCms.Flags.BLACKPOINTCOMPENSATION)
        except (ImageCms.PyCMSError, OSError, TypeError) as exc:
            raise ValueError(f"Cannot use this ICC profile: {exc}") from exc

    @classmethod
    def from_file(cls, path):
        with Path(path).open("rb") as stream:
            return cls(stream.read(MAX_PROFILE_BYTES + 1))

SRGB_PROFILE = Profile(SRGB.tobytes())

def display_p3_profile():
    return Profile.from_file(Path(__file__).parent / "profiles" / "DisplayP3Compat-v4.icc")

def convert_output(pixels, profile=SRGB_PROFILE, *, intent=1, cancel=None, policy=DEFAULT_POLICY):
    checkpoint(cancel)
    if intent not in (0, 1):
        raise ValueError("Use perceptual or relative colorimetric rendering intent.")
    if pixels.dtype != np.uint8 or pixels.ndim != 3 or pixels.shape[2] != 3:
        raise ValueError("ICC output conversion requires encoded uint8 RGB pixels.")
    if profile.data == SRGB_PROFILE.data:
        return pixels
    # Transform objects remain thread-local; workers do not share LittleCMS state.
    cache = getattr(_cache, "transforms", None)
    if cache is None:
        cache = _cache.transforms = OrderedDict()
    key = (profile.data, intent)
    if key not in cache:
        cache[key] = ImageCms.buildTransformFromOpenProfiles(
            ImageCms.ImageCmsProfile(BytesIO(SRGB_PROFILE.data)),
            ImageCms.ImageCmsProfile(BytesIO(profile.data)), "RGB", "RGB",
            renderingIntent=intent, flags=ImageCms.Flags.BLACKPOINTCOMPENSATION)
        if len(cache) > 8:
            cache.popitem(last=False)
    cache.move_to_end(key)
    transform = cache[key]
    height, width = pixels.shape[:2]
    policy.check_image(width, height)
    result = np.empty_like(pixels)
    rows = max(1, policy.tile_pixels // width)
    for start in range(0, height, rows):
        checkpoint(cancel)
        strip = Image.fromarray(pixels[start:start + rows])
        result[start:start + rows] = np.asarray(ImageCms.applyTransform(strip, transform))
    checkpoint(cancel)
    return result

@dataclass(frozen=True)
class ColorSettings:
    monitors: dict[str, Profile] = field(default_factory=dict)
    output: Profile = SRGB_PROFILE
    intent: int = 1

    def __post_init__(self):
        if self.intent not in (0, 1):
            raise ValueError("Unsupported output rendering intent.")

    @classmethod
    def load(cls, path):
        path = Path(path)
        if not path.exists():
            return cls()
        if path.stat().st_size > 32 * 1024 * 1024:
            raise ValueError("Color settings file is too large.")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data["schema"] != 1:
                raise ValueError("Unsupported color settings version.")
            def unpack(value):
                return SRGB_PROFILE if value is None else Profile(b64decode(value, validate=True))
            monitors = {key: unpack(value) for key, value in data["monitors"].items()}
            return cls(monitors, unpack(data["output"]), data["intent"])
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            raise ValueError(f"Cannot load color settings: {exc}") from exc

    def save(self, path):
        def pack(profile):
            return None if profile == SRGB_PROFILE else b64encode(profile.data).decode("ascii")
        data = {"schema": 1, "monitors": {key: pack(value) for key, value in self.monitors.items()},
                "output": pack(self.output), "intent": self.intent}
        payload = json.dumps(data, indent=2)
        if len(payload.encode("utf-8")) > 32 * 1024 * 1024:
            raise ValueError("Too many large profiles to store in color settings.")
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".color-", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            Path(temporary).unlink(missing_ok=True)
