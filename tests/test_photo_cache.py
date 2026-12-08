import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import numpy as np
from PIL import Image
from PySide6.QtWidgets import QApplication
from localroom.photo_cache import PhotoCache, fingerprint
from localroom.app import Window
import localroom.app as app_module
from test_ui import wait_for


def test_cache_budget_and_invalidation():
    cache = PhotoCache(100)
    a = np.zeros((2, 2, 3), dtype=np.uint8)
    bundle = (a, a, {512: a}, 0, a)
    cache.put(('a', 1, 1), bundle)
    assert cache.bytes == a.nbytes  # Shared levels are not counted twice.
    assert cache.take(('a', 1, 2)) is None
    assert cache.bytes == 0
    for i in range(12):
        cache.put((str(i), 1, 1), bundle)
    assert cache.bytes <= cache.budget
    assert cache.take(('0', 1, 1)) is None


def test_revisiting_uses_decode_cache_but_reloads_edits_and_changed_files(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    paths = [tmp_path / name for name in ('a.png', 'b.png')]
    for path in paths:
        Image.new('RGB', (300, 200), 'navy').save(path)
    decoded = []
    decode = app_module.decode
    def counted(path, **kwargs):
        decoded.append(str(path))
        return decode(path, **kwargs)
    monkeypatch.setattr(app_module, 'decode', counted)
    window = Window(tmp_path / 'catalog.db')
    def open_photo(path):
        window.open_photo(str(path))
        wait_for(app, lambda: not window.loading and not window.rendering and not window.render_pending)
    try:
        open_photo(paths[0])
        window.change('exposure', 1)
        window.finish_adjustment()
        open_photo(paths[1])
        open_photo(paths[0])
        assert len(decoded) == 2
        assert window.recipe.exposure == 1
        assert window.decode_ms == 0
        open_photo(paths[1])
        Image.new('RGB', (320, 220), 'red').save(paths[0])
        open_photo(paths[0])
        assert len(decoded) == 3
        assert window.native_source.shape[:2] == (220, 320)
    finally:
        window.close()
        wait_for(app, lambda: window.closed)
