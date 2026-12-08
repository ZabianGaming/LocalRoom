from types import SimpleNamespace
from localroom.live_preview import LEVELS, LivePreviewQuality


def sources(native=3000):
    return {edge: SimpleNamespace(shape=(min(native, edge), min(native, edge), 3)) for edge in LEVELS}


def test_display_size_hidpi_and_zoom_bound_quality():
    quality = LivePreviewQuality()
    quality.set_display(600, 400, 1)
    assert quality.select(sources()) == 768
    quality.reset()
    quality.set_display(600, 400, 2)
    assert quality.select(sources()) == 1024
    for _ in range(3):
        quality.observe(20, (1024, 1024, 3))
    assert quality.select(sources()) == 1400
    quality.set_display(10000, 8000, 2)
    assert quality.select(sources()) == 1400
    quality.set_display(450, 300, 1)
    assert quality.select(sources()) == 512


def test_timing_adapts_without_oscillation_and_resets_per_photo():
    quality = LivePreviewQuality()
    quality.set_display(1400, 1000, 1)
    assert quality.select(sources()) == 1024
    quality.observe(150, (1024, 1024, 3))
    assert quality.select(sources()) == 768
    # One fast frame must not cause a sudden jump in clarity / workload.
    quality.observe(10, (768, 768, 3))
    assert quality.select(sources()) == 768
    for _ in range(15):
        edge = quality.select(sources())
        quality.observe(10, (edge, edge, 3))
    assert quality.select(sources()) > 512
    quality.reset()
    assert quality.ms_per_pixel is None
    assert quality.display_edge == 1400
    assert quality.select(sources()) == 1024


def test_invalid_display_and_small_sources_are_safe():
    quality = LivePreviewQuality()
    quality.set_display(float('nan'), 100, 1)
    assert quality.display_edge == 1024
    quality.observe(float('inf'), (512, 512, 3))
    assert quality.ms_per_pixel is None
    quality.set_display(1400, 900, 1)
    for _ in range(3):
        quality.observe(5, (200, 200, 3))
    assert quality.select(sources(200)) == 1400
