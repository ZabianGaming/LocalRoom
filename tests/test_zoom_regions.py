import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import numpy as np
from PIL import Image
from PySide6.QtWidgets import QApplication
from localroom.quick.bridge import Bridge
from localroom.operations import DEFAULT_POLICY
from localroom.imaging import render
from localroom.color import convert_output
from localroom.state import Recipe
from test_ui import wait_for


def test_native_region_pixels_histogram_reuse_and_edit_invalidation(tmp_path, monkeypatch):
    import localroom.app as module
    app = QApplication.instance() or QApplication([])
    source = tmp_path / 'detail.png'
    rng = np.random.default_rng(17)
    Image.fromarray(rng.integers(0, 256, (900, 1500, 3), dtype=np.uint8)).save(source)
    bridge = Bridge(tmp_path / 'catalog.db', DEFAULT_POLICY)
    errors = []
    bridge.errorRaised.connect(errors.append)
    idle = lambda: not bridge.host.loading and not bridge.host.rendering and not bridge.host.render_pending
    try:
        bridge.openPhoto(str(source))
        wait_for(app, idle)
        histogram = [list(b) for b in bridge.histogram]
        rendered_shapes = []
        original_render = module.render_region
        def recorded(pixels, *args, **kwargs):
            rendered_shapes.append((args[1][3], args[1][2]))
            return original_render(pixels, *args, **kwargs)
        monkeypatch.setattr(module, 'render_region', recorded)
        bridge.setFit(False)
        bridge.setZoomRegion(350, 220, 500, 350)
        wait_for(app, lambda: bool(bridge.detail) and idle())
        d = bridge.detail
        assert rendered_shapes == [(d['height'], d['width'])]
        assert d['width'] == 628 and d['height'] == 478
        assert bridge.histogram == histogram  # Global histogram must not become crop-only.
        def assert_pixels(recipe):
            d = bridge.detail
            # Compare against the same part of a full-image reference render.
            expected = convert_output(render(bridge.host.native_source, recipe), bridge.host.monitor_profile)
            expected = expected[d['y']:d['y'] + d['height'], d['x']:d['x'] + d['width']]
            frame = bridge.provider.detail
            actual = np.frombuffer(frame.bits(), dtype=np.uint8).reshape(frame.height(), frame.bytesPerLine())[:, :frame.width() * 3].reshape(frame.height(), frame.width(), 3)
            np.testing.assert_array_equal(actual, expected)
        assert_pixels(bridge.host.recipe)
        generation = bridge.host.generation
        bridge.setZoomRegion(370, 230, 480, 330)
        assert bridge.host.generation == generation  # Inside overscan: no new render.
        bridge.adjust('exposure', .5)
        assert bridge.detail  # Keep the last patch until the new zoom preview arrives.
        bridge.setPreviewDisplay(1500, 900, 1)
        bridge.dragging('clarity', True)
        revision = bridge.detail_revision
        bridge.adjust('clarity', 50)
        wait_for(app, lambda: bridge.detail_revision > revision and idle())
        assert bridge.provider.detail.width() >= bridge.detail['width'] * .84
        assert bridge.provider.detail.width() < bridge.detail['width']
        bridge.setPreviewDisplay(3000, 1800, 1)  # 200%: live region stays native.
        revision = bridge.detail_revision
        bridge.adjust('clarity', 55)
        wait_for(app, lambda: bridge.detail_revision > revision and idle())
        assert bridge.provider.detail.width() == bridge.detail['width']
        bridge.dragging('clarity', False)
        bridge.host.finish_adjustment()
        wait_for(app, lambda: bool(bridge.detail) and idle())
        assert_pixels(bridge.host.recipe)
        bridge.action('before')
        assert not bridge.detail
        wait_for(app, lambda: bool(bridge.detail) and idle())
        assert_pixels(Recipe())
        bridge.setZoomRegion(1490, 890, 400, 300)
        wait_for(app, lambda: bool(bridge.detail) and idle())
        assert bridge.detail['x'] + bridge.detail['width'] == 1500
        assert bridge.detail['y'] + bridge.detail['height'] == 900
        bridge.setFit(True)
        assert not bridge.detail
        wait_for(app, idle)
        assert not errors
    finally:
        bridge.close()
        wait_for(app, lambda: bridge.host.closed)


def test_new_zoom_region_cancels_inflight_detail(tmp_path, monkeypatch):
    from threading import Event
    import localroom.app as module
    app = QApplication.instance() or QApplication([])
    source = tmp_path / 'pan.png'
    Image.new('RGB', (1800, 1200), 'navy').save(source)
    bridge = Bridge(tmp_path / 'catalog.db', DEFAULT_POLICY)
    entered, release = Event(), Event()
    errors, regions = [], []
    bridge.errorRaised.connect(errors.append)
    bridge.detailChanged.connect(lambda: regions.append(bridge.detail.copy()) if bridge.detail else None)
    try:
        bridge.openPhoto(str(source))
        wait_for(app, lambda: not bridge.host.loading and not bridge.host.rendering and not bridge.host.render_pending)
        original_render = module.render_region
        def delayed(pixels, *args, **kwargs):
            if not entered.is_set():
                entered.set()
                assert release.wait(5)
            return original_render(pixels, *args, **kwargs)
        monkeypatch.setattr(module, 'render_region', delayed)
        bridge.setFit(False)
        bridge.setZoomRegion(100, 100, 400, 300)
        wait_for(app, entered.is_set)
        bridge.setZoomRegion(1100, 600, 400, 300)
        release.set()
        wait_for(app, lambda: bool(bridge.detail) and not bridge.host.rendering and not bridge.host.render_pending)
        assert len(regions) == 1
        assert regions[0]['x'] == 1036 and regions[0]['y'] == 536
        assert not errors
    finally:
        release.set()
        bridge.close()
        wait_for(app, lambda: bridge.host.closed)
