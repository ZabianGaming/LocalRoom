"""Reusable presentation widgets; no decoding, catalog, or filesystem access."""
import numpy as np
from PySide6.QtCore import Qt, Signal, QPointF, QEvent
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPixmap, QTransform, QPen
from PySide6.QtWidgets import (QApplication, QGraphicsView, QGraphicsScene, QWidget,
    QSlider, QStyle, QStyleOptionSlider, QDoubleSpinBox, QScrollArea,
    QHBoxLayout, QVBoxLayout, QLabel, QAbstractSpinBox, QToolButton, QSizePolicy)
from ..state import CONTROLS

class Viewer(QGraphicsView):
    view_changed = Signal()
    def __init__(self):
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.item = self.scene().addPixmap(QPixmap())
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.fitted = True
        self.original_display = QImage()

    def resample_display(self):
        if self.original_display.isNull():
            return
        rect = self.sceneRect()
        scale = min(1.0, self.transform().m11() * self.devicePixelRatioF())
        width = max(1, min(self.original_display.width(), round(rect.width() * scale)))
        height = max(1, min(self.original_display.height(), round(rect.height() * scale)))
        # Qt's smooth downscale averages covered pixels instead of point sampling.
        image = self.original_display.scaled(width, height, Qt.AspectRatioMode.IgnoreAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation)
        self.item.setPixmap(QPixmap.fromImage(image))
        self.item.setTransform(QTransform.fromScale(rect.width() / width, rect.height() / height))

    def show_pixels(self, pixels, native_shape=None):
        h, w = pixels.shape[:2]
        native_h, native_w = native_shape[:2] if native_shape is not None else (h, w)
        center = self.mapToScene(self.viewport().rect().center())
        img = QImage(pixels.data, w, h, pixels.strides[0], QImage.Format.Format_RGB888).copy()
        self.original_display = img
        self.item.setPixmap(QPixmap.fromImage(img))
        self.item.setTransform(QTransform.fromScale(native_w / w, native_h / h))
        self.scene().setSceneRect(0, 0, native_w, native_h)
        if self.fitted:
            self.fitInView(self.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
        else:
            self.centerOn(center)
        self.resample_display()

    def fit(self):
        changed = not self.fitted
        self.fitted = True
        self.fitInView(self.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
        self.resample_display()
        if changed:
            self.view_changed.emit()

    def actual_size(self):
        self.fitted = False
        self.resetTransform()
        # One source pixel per physical display pixel, including high-DPI monitors.
        self.scale(1 / self.devicePixelRatioF(), 1 / self.devicePixelRatioF())
        self.resample_display()
        self.view_changed.emit()

    def wheelEvent(self, event):
        was_fitted = self.fitted
        self.fitted = False
        factor = 1.2 if event.angleDelta().y() > 0 else 1 / 1.2
        if 0.02 < self.transform().m11() * factor < 32:
            self.scale(factor, factor)
            self.resample_display()
            if was_fitted:
                self.view_changed.emit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.fitted:
            self.fit()

class Histogram(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(115)
        self.bins = None

    def update_pixels(self, pixels):
        self.bins = [np.bincount(pixels[:, :, c].ravel(), minlength=256) for c in range(3)]
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#191c20"))
        if self.bins is None:
            return
        maximum = max(1, max(np.percentile(b, 99) for b in self.bins))
        for bins, color in zip(self.bins, ["#bb6666", "#6cac8a", "#6c92c2"]):
            painter.setPen(QColor(color))
            path = QPainterPath()
            for i, count in enumerate(bins):
                x = i / 255 * self.width()
                y = self.height() - min(1, count / maximum) * (self.height() - 5)
                if i == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)
            painter.drawPath(path)

def scroll_adjustment_panel(widget, event):
    parent = widget.parentWidget()
    while parent is not None:
        if isinstance(parent, QScrollArea):
            QApplication.sendEvent(parent.viewport(), event)
            return
        parent = parent.parentWidget()
    event.ignore()

class ResetSlider(QSlider):
    wheel_enabled = False

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        center_y = self.height() / 2
        painter.setPen(QPen(QColor("#727272"), 1.5))
        painter.drawLine(QPointF(5, center_y), QPointF(self.width() - 5, center_y))
        position = QStyle.sliderPositionFromValue(self.minimum(), self.maximum(), self.value(), self.width() - 10)
        zero = QStyle.sliderPositionFromValue(self.minimum(), self.maximum(), 0, self.width() - 10)
        painter.setPen(QPen(QColor("#c9c9c9" if self.isEnabled() else "#858585"), 3))
        if position != zero:
            painter.drawLine(QPointF(zero + 5, center_y), QPointF(position + 5, center_y))
        painter.setBrush(QColor("#292929"))
        painter.setPen(QPen(QColor("#dddddd" if self.isEnabled() else "#777777"), 1.7))
        painter.drawEllipse(QPointF(position + 5, center_y), 3.5, 3.5)

    def wheelEvent(self, event):
        if self.wheel_enabled:
            super().wheelEvent(event)
        else:
            scroll_adjustment_panel(self, event)

    def value_at(self, point):
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        handle = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, option,
                                             QStyle.SubControl.SC_SliderHandle, self)
        return QStyle.sliderValueFromPosition(self.minimum(), self.maximum(),
            round(point.x() - handle.width() / 2), max(1, self.width() - handle.width()), option.upsideDown)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            self.setSliderDown(True)
            self.setValue(self.value_at(event.position()))
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.isSliderDown():
            self.setValue(self.value_at(event.position()))
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setSliderDown(False)
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        self.setValue(0)

class AdjustmentNumber(QDoubleSpinBox):
    wheel_enabled = False

    def __init__(self):
        super().__init__()
        self.lineEdit().installEventFilter(self)

    def eventFilter(self, watched, event):
        if watched is self.lineEdit() and event.type() == QEvent.Type.Wheel:
            self.wheelEvent(event)
            return True
        return super().eventFilter(watched, event)

    def wheelEvent(self, event):
        if self.wheel_enabled:
            super().wheelEvent(event)
        else:
            scroll_adjustment_panel(self, event)

    def textFromValue(self, value):
        return f"{value:+.{self.decimals()}f}" if value else f"{value:.{self.decimals()}f}"

class Adjustment(QWidget):
    changed = Signal(str, float)
    def __init__(self, name):
        super().__init__()
        self.setObjectName("adjustmentRow")
        self.name = name
        low, high, self.step = CONTROLS[name]
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        label = QLabel(name.title())
        label.setFixedWidth(72)
        layout.addWidget(label)
        self.number = AdjustmentNumber()
        self.number.setRange(low, high)
        self.number.setSingleStep(self.step)
        self.number.setDecimals(2 if self.step < 1 else 0)
        self.number.setFixedWidth(59)
        self.number.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.number.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.slider = ResetSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(round(low / self.step), round(high / self.step))
        self.slider.setPageStep(10)
        self.slider.setMinimumHeight(32)
        self.slider.setMinimumWidth(100)
        layout.addWidget(self.slider, 1)
        layout.addWidget(self.number)
        self.slider.valueChanged.connect(lambda value: self.number.setValue(value * self.step))
        self.number.valueChanged.connect(self.on_value)

    def on_value(self, value):
        self.slider.blockSignals(True)
        self.slider.setValue(round(value / self.step))
        self.slider.blockSignals(False)
        self.changed.emit(self.name, value)

    def set_value(self, value):
        self.number.blockSignals(True)
        self.number.setValue(value)
        self.number.blockSignals(False)
        self.slider.blockSignals(True)
        self.slider.setValue(round(value / self.step))
        self.slider.blockSignals(False)

class AdjustmentGroup(QWidget):
    expanded_changed = Signal(bool)

    def __init__(self, title, expanded=True):
        super().__init__()
        self.setObjectName("adjustmentGroup")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 4)
        layout.setSpacing(4)
        self.header = QToolButton()
        self.header.setObjectName("adjustmentHeader")
        self.header.setText(title)
        self.header.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.header.setCheckable(True)
        self.header.setChecked(expanded)
        self.header.setMinimumHeight(30)
        self.header.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.header)
        self.body = QWidget()
        self.body.setObjectName("adjustmentBody")
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(8, 0, 0, 0)
        self.body_layout.setSpacing(2)
        layout.addWidget(self.body)
        self.set_expanded(expanded)
        self.header.toggled.connect(self.toggle)

    def set_expanded(self, expanded):
        self.header.blockSignals(True)
        self.header.setChecked(expanded)
        self.header.blockSignals(False)
        self.header.setArrowType(Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow)
        self.body.setVisible(expanded)
        self.header.setAccessibleName(f"{self.header.text()}, {'expanded' if expanded else 'collapsed'}")

    def toggle(self, expanded):
        self.set_expanded(expanded)
        self.expanded_changed.emit(expanded)
