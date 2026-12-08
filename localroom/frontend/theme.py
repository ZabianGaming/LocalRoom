STYLE = """
QWidget { background: #272727; color: #c7c7c7; font-family: 'Segoe UI'; font-size: 12px; }
QFrame#topbar { background: #202020; border-bottom: 1px solid #383838; }
QLabel#brand { background: transparent; font-size: 13px; font-weight: 600; letter-spacing: 2px; color: #ddd; }
QLineEdit#librarySearch { background: #2e2e2e; color: #ddd; border: 1px solid #373737; border-radius: 4px; padding: 7px 12px; }
QLabel#photoCaption { background: #191919; color: #969696; padding: 5px; font-size: 11px; }
QFrame#toolRail, QWidget#historyDrawer { background: #222; border-right: 1px solid #383838; }
QToolButton { background: transparent; border: 1px solid transparent; border-radius: 3px; padding: 6px; }
QToolButton:hover, QToolButton:checked { background: #414141; color: white; }
QToolButton#exportAction { background: #414141; color: #eee; padding: 7px 14px; }
QWidget#editPanel { background: #303030; }
QWidget#adjustmentGroup, QWidget#adjustmentBody, QWidget#adjustmentRow { background: transparent; }
QWidget#editPanel QLabel { background: transparent; font-size: 11px; }
QLabel#mutedText { color: #929292; }
QFrame#viewbar { background: #252525; border-top: 1px solid #3c3c3c; }
QListWidget#filmstrip { background: #202020; border: 0; border-top: 1px solid #404040; }
QListWidget#filmstrip::item { border: 1px solid transparent; padding: 3px; color: #aaa; }
QListWidget#filmstrip::item:selected { border: 1px solid #b5b5b5; background: #383838; color: white; }
QScrollBar:vertical { background: #282828; width: 7px; margin: 0; }
QScrollBar:horizontal { background: #282828; height: 7px; margin: 0; }
QScrollBar::handle { background: #5c5c5c; border-radius: 3px; min-height: 22px; min-width: 22px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QMenuBar { background: #222222; padding: 2px; } QMenuBar::item { padding: 4px 9px; }
QMenuBar::item:selected, QMenu::item:selected { background: #4b4b4b; }
QMenu { border: 1px solid #555; padding: 4px; } QMenu::item { padding: 6px 25px; }
QPushButton#workspaceTab { background: transparent; color: #999; border: 0; border-bottom: 2px solid transparent; border-radius: 0; padding: 10px 18px; font-size: 15px; }
QPushButton#workspaceTab:hover { color: #ddd; }
QPushButton#workspaceTab:checked { color: #fff; border-bottom: 2px solid #ddd; font-weight: 600; }
QToolButton#adjustmentHeader, QToolButton#adjustmentHeader:checked { background: transparent; border: 0; border-top: 1px solid #3b3b3b; text-align: left; padding: 3px 4px; color: #ccc; font-size: 10px; font-weight: 600; letter-spacing: 1px; }
QToolButton#adjustmentHeader:hover { background: #333; }
QGraphicsView { background: #191919; border: 0; } QListWidget { background: #232323; border: 0; }
QPushButton { background: #383838; border: 1px solid #484848; border-radius: 3px; padding: 6px 10px; }
QPushButton:hover { background: #494949; } QPushButton:checked { background: #535353; }
QPushButton:disabled { color: #747b85; }
QGroupBox { border: 0; border-top: 1px solid #393939; margin-top: 16px; padding-top: 18px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; }
QDoubleSpinBox { background: transparent; border: 1px solid transparent; padding: 5px 2px; }
QDoubleSpinBox:hover, QDoubleSpinBox:focus { background: #222; border: 1px solid #555; }
QSlider::groove:horizontal { height: 2px; background: #707070; }
QSlider::handle:horizontal { background: #292929; border: 2px solid #dddddd; width: 6px; height: 6px; margin: -3px 0; border-radius: 5px; }
QListWidget::item { padding: 7px; } QListWidget::item:selected { background: #3e536c; }
QStatusBar { color: #98a1ad; } QSplitter::handle { background: #343941; width: 2px; }
"""
