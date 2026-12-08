"""CPU reference pipeline: linear-sRGB float32 -> versioned adjustments -> sRGB."""
from io import BytesIO
from pathlib import Path
import os
import tempfile
import numpy as np
from PIL import Image, ImageCms, ImageOps
from .state import Recipe
from .curves import IDENTITY, map_curve
from .hsl import mix_hsl
from .grading import apply_grading
from .detail import active as detail_active, halo as detail_halo, process_detail
from .effects import apply_effects
from .corrections import calibrate
from .operations import DEFAULT_POLICY, checkpoint
from .color import SRGB, SRGB_PROFILE, convert_output

RAW_EXTENSIONS = {".arw", ".cr2", ".cr3", ".nef", ".nrw", ".dng", ".raf", ".rw2", ".orf", ".pef", ".srw", ".kdc"}

def to_linear(rgb):
    rgb = np.asarray(rgb, dtype=np.float32)
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4).astype(np.float32)

def to_display(rgb):
    rgb = np.clip(rgb, 0, 1)
    return np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - 0.055)

def decode(path, *, cancel=None, policy=DEFAULT_POLICY):
    checkpoint(cancel)
    path = Path(path)
    if path.suffix.lower() in RAW_EXTENSIONS:
        import rawpy
        with rawpy.imread(str(path)) as raw:
            # LibRaw unpack precedes this check; native decoder memory is not bounded here.
            policy.check_image(raw.sizes.raw_width, raw.sizes.raw_height)
            checkpoint(cancel)
            pixels = raw.postprocess(output_bps=16, gamma=(1, 1), no_auto_bright=True,
                                     use_camera_wb=True, output_color=rawpy.ColorSpace.sRGB)
        checkpoint(cancel)
        policy.check_image(pixels.shape[1], pixels.shape[0])
        result = pixels.astype(np.float32)
        result /= 65535
        return result
    with Image.open(path) as original:
        policy.check_image(*original.size)
        checkpoint(cancel)
        if original.format == "PNG":
            with path.open("rb") as stream:
                header = stream.read(25)
            if len(header) >= 25 and header[24] > 8:
                raise ValueError("High-bit-depth PNG decode is not implemented yet. Use RAW or an 8-bit raster.")
        # Pillow's multichannel 16-bit conversion would silently lose precision.
        if path.suffix.lower() in {".tif", ".tiff"}:
            bits = original.tag_v2.get(258, (8,))
            if isinstance(bits, int):
                bits = (bits,)
            if max(bits) > 8:
                raise ValueError("High-bit-depth TIFF decode is not implemented yet. Use RAW or an 8-bit raster.")
        profile = original.info.get("icc_profile")
        im = ImageOps.exif_transpose(original)
        if im.mode in ("I", "F", "I;16"):
            raise ValueError("High-bit-depth raster decode is not implemented yet.")
        if profile:
            im = ImageCms.profileToProfile(im, BytesIO(profile), SRGB, outputMode="RGB")
        else:
            im = im.convert("RGB")
        checkpoint(cancel)
        # Linearize by strips to avoid multiple full-size float intermediates.
        encoded = np.asarray(im)
        result = np.empty(encoded.shape, dtype=np.float32)
        rows = max(1, policy.tile_pixels // im.width)
        for start in range(0, im.height, rows):
            checkpoint(cancel)
            result[start:start + rows] = to_linear(encoded[start:start + rows] / np.float32(255))
        return result

def preview_source(source, edge=1400):
    height, width = source.shape[:2]
    ratio = min(1, edge / max(height, width))
    if ratio == 1:
        return source
    size = (max(1, round(width * ratio)), max(1, round(height * ratio)))
    return np.stack([np.asarray(Image.fromarray(source[:, :, c]).resize(size, Image.Resampling.BILINEAR)) for c in range(3)], axis=2)

CLARITY_RADIUS = 24


def box_blur(values, radius):
    """Separable, edge-extended mean without an extra image-library dependency."""
    result = values
    for axis in (0, 1):
        padding = [(0, 0), (0, 0)]
        padding[axis] = (radius, radius)
        padded = np.pad(result, padding, mode='edge')
        cumulative = np.cumsum(padded, axis=axis, dtype=np.float64)
        zero_shape = list(cumulative.shape)
        zero_shape[axis] = 1
        cumulative = np.concatenate([np.zeros(zero_shape), cumulative], axis=axis)
        length = 2 * radius + 1
        high, low = [slice(None)] * 2, [slice(None)] * 2
        high[axis], low[axis] = slice(length, None), slice(None, -length)
        result = ((cumulative[tuple(high)] - cumulative[tuple(low)]) / length).astype(np.float32)
    return result


def process(source, recipe: Recipe, *, clarity_radius=CLARITY_RADIUS, detail_scale=1):
    if recipe.engine_version != 1:
        raise ValueError("Unsupported processing version")
    rgb = calibrate(source,recipe.calibration).copy()
    # Relative warming/cooling after camera WB; these are not Kelvin controls.
    rgb *= np.exp2(np.array([recipe.temperature / 200, -recipe.tint / 300, -recipe.temperature / 200], dtype=np.float32))
    rgb *= 2 ** recipe.exposure
    lum = np.maximum(rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32), 0)
    bounded = np.clip(lum, 0, 1)
    def tone(value):
        amount = value / 100
        return amount if recipe.tone_version == 1 else amount + 3 * amount ** 3
    delta = (tone(recipe.shadows) * (1 - bounded) ** 2
             + tone(recipe.highlights) * bounded ** 2
             + tone(recipe.whites) * bounded ** 4
             + tone(recipe.blacks) * (1 - bounded) ** 4)
    rgb *= np.exp2(delta[:, :, None])
    rgb = 0.18 * np.maximum(rgb / 0.18, 0) ** (2 ** (recipe.contrast / 150))
    gray = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    chroma = np.max(rgb, axis=2) - np.min(rgb, axis=2)
    strength = (1 + recipe.saturation / 100) * (1 + recipe.vibrance / 100 * (1 - np.clip(chroma, 0, 1)))
    rgb = gray[:, :, None] + (rgb - gray[:, :, None]) * strength[:, :, None]
    if recipe.clarity:
        # Midtone local contrast. A neutral setting bypasses this entirely,
        # preserving old recipes and exports bit-for-bit.
        luminance = np.maximum(gray, 0.0001)
        log_lum = np.log2(luminance)
        detail = log_lum - box_blur(log_lum, max(1, clarity_radius))
        midtones = 4 * luminance / (1 + luminance) ** 2
        gain = np.exp2(np.clip(detail, -1, 1) * (recipe.clarity / 100) * midtones)
        rgb *= gain[:, :, None]
    if any(curve != IDENTITY for curve in recipe.curves):
        rgb = to_display(rgb)
        if recipe.curves[0] != IDENTITY:
            rgb = map_curve(rgb, recipe.curves[0])
        for channel in range(3):
            if recipe.curves[channel+1] != IDENTITY:
                rgb[:,:,channel] = map_curve(rgb[:,:,channel], recipe.curves[channel+1])
        rgb = to_linear(rgb)
    if any(value for row in recipe.hsl for value in row):
        mixed, changed = mix_hsl(to_display(rgb), recipe.hsl)
        rgb = np.where(changed[:,:,None], to_linear(mixed), rgb)
    if any(recipe.grading[i] for i in (1,2,4,5,7,8,10,11)):
        tone=to_display(rgb) @ np.array([.2126,.7152,.0722],dtype=np.float32)
        rgb=apply_grading(rgb,tone,recipe.grading)
    if detail_active(recipe.detail):
        rgb=to_linear(process_detail(to_display(rgb),recipe.detail,detail_scale))
    return rgb.astype(np.float32)

def render(source, recipe, *, cancel=None, policy=DEFAULT_POLICY, progress=None, clarity_radius=CLARITY_RADIUS, detail_scale=1, effect_frame=None):
    """Strip rendering includes neighborhood halos for local contrast."""
    checkpoint(cancel)
    height, width = source.shape[:2]
    effect_frame = effect_frame or (width,height,0,0,1,1)
    policy.check_image(width, height)
    output = np.empty((height, width, 3), dtype=np.uint8)
    rows = max(1, policy.tile_pixels // width)
    for start in range(0, height, rows):
        checkpoint(cancel)
        stop = min(start + rows, height)
        halo = (max(1, clarity_radius) if recipe.clarity else 0) + detail_halo(recipe.detail,detail_scale)
        top, bottom = max(0, start - halo), min(height, stop + halo)
        processed = process(source[top:bottom], recipe, clarity_radius=clarity_radius,detail_scale=detail_scale)[start - top:stop - top]
        display=apply_effects(to_display(processed),recipe.effects,recipe.vignette_style,effect_frame,start)
        output[start:stop] = np.rint(display * 255).astype(np.uint8)
        if progress:
            progress(stop / height)
    checkpoint(cancel)
    return output


def render_region(source, recipe, region, *, scale=1.0, cancel=None, policy=DEFAULT_POLICY):
    """Render a source rectangle with a clarity halo, optionally at live scale."""
    x, y, width, height = region
    halo = (CLARITY_RADIUS if recipe.clarity else 0) + detail_halo(recipe.detail)
    left, top = max(0, x - halo), max(0, y - halo)
    right, bottom = min(source.shape[1], x + width + halo), min(source.shape[0], y + height + halo)
    patch = source[top:bottom, left:right]
    checkpoint(cancel)
    if scale < 1:
        patch = preview_source(patch, edge=max(1, round(max(patch.shape[:2]) * scale)))
    sx, sy = patch.shape[1] / (right - left), patch.shape[0] / (bottom - top)
    pixels = render(patch, recipe, cancel=cancel, policy=policy,
                    clarity_radius=max(1, round(CLARITY_RADIUS * min(sx, sy))),detail_scale=min(sx,sy),
                    effect_frame=(source.shape[1],source.shape[0],left,top,1/sx,1/sy))
    return pixels[round((y-top)*sy):round((y+height-top)*sy),
                  round((x-left)*sx):round((x+width-left)*sx)].copy()

def export_image(source_path, destination, recipe, protected_paths=(), *, cancel=None, policy=DEFAULT_POLICY, progress=None,
                 output_profile=SRGB_PROFILE, output_intent=1):
    checkpoint(cancel)
    destination = Path(destination).resolve()
    protected = [Path(source_path).resolve(), *(Path(p).resolve() for p in protected_paths)]
    if destination in protected or (destination.exists() and any(p.exists() and os.path.samefile(destination, p) for p in protected)):
        raise ValueError("Export cannot overwrite an original photo.")
    if destination.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
        raise ValueError("Choose a JPEG or PNG destination.")
    # No overwrite, including races: publish a complete temp file by exclusive hard link.
    if destination.exists():
        raise FileExistsError("Choose a new filename; existing files are never overwritten.")
    if progress:
        progress("Decoding original")
    source = decode(source_path, cancel=cancel, policy=policy)
    from .geometry import apply_geometry
    source = apply_geometry(source, recipe, cancel=cancel)
    pixels = render(source, recipe, cancel=cancel, policy=policy,
                    progress=(lambda fraction: progress(f"Rendering {fraction:.0%}")) if progress else None)
    del source
    if progress:
        progress(f"Converting to {output_profile.description}")
    pixels = convert_output(pixels, output_profile, intent=output_intent, cancel=cancel, policy=policy)
    checkpoint(cancel)
    fd, temporary = tempfile.mkstemp(prefix=".localroom-", suffix=".tmp", dir=destination.parent)
    os.close(fd)
    try:
        fmt = "PNG" if destination.suffix.lower() == ".png" else "JPEG"
        if progress:
            progress("Encoding output")
        Image.fromarray(pixels).save(temporary, format=fmt, quality=95, icc_profile=output_profile.data)
        checkpoint(cancel)
        # Hard-link publishes the complete file atomically and fails if target exists.
        os.link(temporary, destination)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return str(destination)
