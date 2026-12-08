"""Manual monitor assignment and export defaults, applied as one validated change."""
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QDialogButtonBox, QFileDialog, QMessageBox, QComboBox, QGroupBox)
from .color import ColorSettings, Profile, SRGB_PROFILE, display_p3_profile

class ColorDialog(QDialog):
    def __init__(self, settings, screen_key, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Color management")
        self.setMinimumWidth(540)
        self.settings = settings
        self.screen_key = screen_key
        self.monitor = settings.monitors.get(screen_key, SRGB_PROFILE)
        self.output = settings.output
        layout = QVBoxLayout(self)
        intro = QLabel("Assign your calibrated monitor's RGB ICC profile and choose an export color space.\nProfiles are stored locally with these settings; no internet connection is required.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.labels = {}
        for attr, title in (("monitor", "Current display"), ("output", "Export default")):
            box = QGroupBox(title)
            group = QVBoxLayout(box)
            if attr == "monitor":
                screen = QLabel(screen_key)
                screen.setWordWrap(True)
                group.addWidget(screen)
            label = QLabel()
            label.setWordWrap(True)
            self.labels[attr] = label
            group.addWidget(label)
            buttons = QHBoxLayout()
            choose = QPushButton("Choose RGB ICC profile…")
            choose.clicked.connect(lambda checked=False, name=attr: self.choose(name))
            buttons.addWidget(choose)
            reset = QPushButton("Use sRGB")
            reset.clicked.connect(lambda checked=False, name=attr: self.set_profile(name, SRGB_PROFILE))
            buttons.addWidget(reset)
            if attr == "output":
                p3 = QPushButton("Display P3")
                p3.clicked.connect(lambda: self.set_profile("output", display_p3_profile()))
                buttons.addWidget(p3)
            group.addLayout(buttons)
            layout.addWidget(box)
        layout.addWidget(QLabel("Export rendering intent"))
        self.intent = QComboBox()
        self.intent.addItem("Relative colorimetric · preserve in-gamut colors", 1)
        self.intent.addItem("Perceptual · use the profile's gamut mapping", 0)
        self.intent.setCurrentIndex(self.intent.findData(settings.intent))
        layout.addWidget(self.intent)
        note = QLabel("Black-point compensation is enabled. Monitor conversion uses relative colorimetric.\nThis build uses an sRGB working space and 8-bit output. Selecting a wider output profile\ndoes not recover colors already outside the working gamut. HDR and soft proofing are not available.")
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.refresh()

    def refresh(self):
        for name, label in self.labels.items():
            label.setText(getattr(self, name).description)

    def set_profile(self, name, profile):
        setattr(self, name, profile)
        self.refresh()

    def choose(self, name):
        path, _ = QFileDialog.getOpenFileName(self, "Choose RGB ICC profile", "", "ICC profiles (*.icc *.icm)")
        if path:
            try:
                self.set_profile(name, Profile.from_file(path))
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Invalid color profile", str(exc))

    def result_settings(self):
        monitors = dict(self.settings.monitors)
        if self.monitor == SRGB_PROFILE:
            monitors.pop(self.screen_key, None)
        else:
            monitors[self.screen_key] = self.monitor
        return ColorSettings(monitors, self.output, self.intent.currentData())
