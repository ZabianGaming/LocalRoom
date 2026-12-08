"""Small vector-drawn toolbar icons independent of installed symbol fonts."""
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QIcon, QPixmap, QPainter, QPen, QColor

def toolbar_icon(name):
    pixmap = QPixmap(40, 40)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#bcbcbc"), 1.4))
    if name == "add":
        painter.drawLine(4, 10, 16, 10)
        painter.drawLine(10, 4, 10, 16)
    elif name == "library":
        for x in (3, 11):
            for y in (3, 11):
                painter.drawRoundedRect(QRectF(x, y, 6, 6), 1, 1)
    elif name == "history":
        painter.drawEllipse(QRectF(3, 3, 14, 14))
        painter.drawLine(10, 6, 10, 10)
        painter.drawLine(10, 10, 14, 12)
    elif name == "settings":
        for y, x in ((5, 7), (10, 13), (15, 8)):
            painter.drawLine(3, y, 17, y)
            painter.setBrush(QColor("#222222"))
            painter.drawEllipse(QPointF(x, y), 2, 2)
    painter.end()
    return QIcon(pixmap)
