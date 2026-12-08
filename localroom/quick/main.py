import argparse
import sys
from pathlib import Path
from PySide6.QtCore import QStandardPaths, QTimer, QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from ..operations import MemoryPolicy
from .bridge import Bridge


def create_engine(bridge):
    QQuickStyle.setStyle('Basic')
    engine = QQmlApplicationEngine()
    engine.addImageProvider('preview', bridge.provider)
    engine.rootContext().setContextProperty('editor', bridge)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name('qml') / 'Main.qml')))
    if engine.rootObjects():
        engine.rootObjects()[0].installEventFilter(bridge)
    return engine


def main():
    parser = argparse.ArgumentParser(description='Localroom Qt Quick desktop')
    parser.add_argument('photo', nargs='?')
    parser.add_argument('--catalog', type=Path)
    parser.add_argument('--memory-budget-mib', type=int, default=1024)
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    app.setApplicationName('Localroom')
    app.setOrganizationName('Localroom')
    app.setQuitOnLastWindowClosed(False)
    catalog = args.catalog or Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)) / 'catalog.sqlite3'
    try:
        policy = MemoryPolicy(args.memory_budget_mib)
    except ValueError as exc:
        parser.error(str(exc))
    bridge = Bridge(catalog, policy)
    engine = create_engine(bridge)
    if not engine.rootObjects():
        bridge.close()
        print('Localroom could not load its QML interface.', file=sys.stderr)
        return 1
    window = engine.rootObjects()[0]
    window.screenChanged.connect(lambda screen: bridge.host.activate_screen(bridge.host.screen_key(screen)))
    bridge.host.activate_screen(bridge.host.screen_key(window.screen()))
    bridge.closeReady.connect(app.quit)
    if args.photo:
        QTimer.singleShot(0, lambda: bridge.openPhoto(args.photo))
    result = app.exec()
    del engine
    return result


if __name__ == '__main__':
    sys.exit(main())
