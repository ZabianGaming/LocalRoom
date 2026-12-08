import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path
from PIL import Image
from PySide6.QtWidgets import QApplication
from localroom.app import Window, STYLE
from localroom.frontend.shell import PANEL_GROUPS
from test_ui import wait_for

def test_frontend_filmstrip_search_drawer_and_cached_reopen(tmp_path):
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(STYLE)
    catalog = tmp_path / "catalog.db"
    window = Window(catalog)
    errors = []
    window.error = errors.append
    window.show()
    for filename, color in (("mountains.png", "navy"), ("forest.png", "green")):
        source = tmp_path / filename
        Image.new("RGB", (300, 200), color).save(source)
        window.open_photo(str(source))
        wait_for(app, lambda: not window.loading and not window.render_pending and not window.rendering)
    assert window.filmstrip.count() == 2
    assert len(list(window.thumbnail_cache.glob("*.png"))) == 2
    assert all(not window.filmstrip.item(i).icon().isNull() for i in range(2))
    window.search.setText("mountain")
    assert sum(not window.filmstrip.item(i).isHidden() for i in range(2)) == 1
    assert sum(not window.library_list.item(i).isHidden() for i in range(2)) == 1
    assert window.photo_count.text() == "1 photo"
    window.search.clear()
    window.history_toggle.click()
    assert window.history_drawer.isVisible()
    window.history_toggle.click()
    assert window.history_drawer.isHidden()
    item = next(window.filmstrip.item(i) for i in range(2) if window.filmstrip.item(i).text() == "mountains.png")
    window.filmstrip.itemClicked.emit(item)
    wait_for(app, lambda: not window.loading and not window.render_pending and not window.rendering)
    assert Path(window.path).name == "mountains.png"
    assert window.workspace_buttons["Develop"].isChecked()
    wait_for(app, lambda: window.pool.activeThreadCount() == 0)
    window.close()
    reopened = Window(catalog)
    assert reopened.library_list.count() == 2
    assert all(not reopened.library_list.item(i).icon().isNull() for i in range(2))
    reopened.close()
    assert not errors
    assert {key for key, _, _ in PANEL_GROUPS} == {"light", "white_balance", "presence"}
