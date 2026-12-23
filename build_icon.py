"""Generate a clean multi-size Windows app.ico for PyInstaller & Inno Setup."""
import struct
import sys
from pathlib import Path
from PyQt5 import QtCore, QtGui, QtWidgets


def render_icon_png(size: int) -> bytes:
    pixmap = QtGui.QPixmap(size, size)
    pixmap.fill(QtCore.Qt.transparent)
    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.Antialiasing)

    s = size / 64.0
    rect = QtCore.QRectF(6 * s, 6 * s, 52 * s, 52 * s)
    painter.setBrush(QtGui.QColor("#F59E0B"))
    painter.setPen(QtGui.QPen(QtGui.QColor("#D97706"), max(1.0, 2.0 * s)))
    painter.drawRoundedRect(rect, 12 * s, 12 * s)

    path = QtGui.QPainterPath()
    path.moveTo(42 * s, 58 * s)
    path.lineTo(58 * s, 42 * s)
    path.lineTo(42 * s, 42 * s)
    path.closeSubpath()
    painter.fillPath(path, QtGui.QColor("#FDE68A"))

    painter.setPen(
        QtGui.QPen(
            QtGui.QColor("#FFFFFF"),
            max(1.2, 3.2 * s),
            QtCore.Qt.SolidLine,
            QtCore.Qt.RoundCap,
        )
    )
    painter.drawLine(int(17 * s), int(22 * s), int(46 * s), int(22 * s))
    painter.drawLine(int(17 * s), int(33 * s), int(42 * s), int(33 * s))
    painter.drawLine(int(17 * s), int(44 * s), int(34 * s), int(44 * s))
    painter.end()

    ba = QtCore.QByteArray()
    buf = QtCore.QBuffer(ba)
    buf.open(QtCore.QIODevice.WriteOnly)
    pixmap.save(buf, "PNG")
    return bytes(ba)


def write_ico(out_path: Path) -> None:
    sizes = [16, 24, 32, 48, 64, 128, 256]
    images = [(sz, render_icon_png(sz)) for sz in sizes]

    header = struct.pack("<HHH", 0, 1, len(images))
    entries = bytearray()
    offset = 6 + 16 * len(images)
    body = bytearray()

    for sz, png in images:
        dim = 0 if sz >= 256 else sz
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png), offset)
        body += png
        offset += len(png)

    out_path.write_bytes(header + bytes(entries) + bytes(body))


if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    target = Path(__file__).resolve().parent / "app.ico"
    write_ico(target)
    print(f"Generated {target}")
