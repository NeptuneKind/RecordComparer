from PyQt6.QtCore import Qt, QRectF, QTimer
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import (
    QGraphicsDropShadowEffect, QLabel, QVBoxLayout, QWidget,
)

C_LIGHT_BLUE  = "#B8DBD9"
C_GHOST_WHITE = "#F4F4F9"
C_GREEN       = "#04724D"
_TRACK        = "#2A3A47"


class _Spinner(QWidget):
    def __init__(self, size: int = 56, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setAutoFillBackground(False)
        self._angle = 0
        self._timer = QTimer(self)
        self._timer.setInterval(25)        # ~40 fps
        self._timer.timeout.connect(self._tick)

    def _tick(self):
        self._angle = (self._angle + 12) % 360
        self.update()

    def start(self): self._timer.start()
    def stop(self):  self._timer.stop()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        m    = 5
        rect = QRectF(m, m, self.width() - 2*m, self.height() - 2*m)

        pen = QPen(QColor(_TRACK))
        pen.setWidthF(5.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawEllipse(rect)

        pen.setColor(QColor(C_GREEN))
        p.setPen(pen)
        p.drawArc(rect, int((90 - self._angle) * 16), int(-110 * 16))
        p.end()


class LoadingOverlay(QWidget):
    """Overlay semitransparente con spinner centrado. Parente = WorkspaceWidget."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAutoFillBackground(False)
        self.hide()

        # ── Card ──────────────────────────────────────────────────────────────
        self._card = QWidget(self)
        self._card.setFixedSize(220, 190)
        self._card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._card.setStyleSheet(
            "background-color: #1B2A35; border-radius: 14px;"
        )

        shadow = QGraphicsDropShadowEffect(self._card)
        shadow.setBlurRadius(32)
        shadow.setOffset(0, 6)
        shadow.setColor(QColor(0, 0, 0, 130))
        self._card.setGraphicsEffect(shadow)

        layout = QVBoxLayout(self._card)
        layout.setContentsMargins(20, 26, 20, 26)
        layout.setSpacing(20)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._spinner = _Spinner(60, self._card)

        self._lbl = QLabel("Cargando...")
        self._lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl.setWordWrap(True)
        self._lbl.setStyleSheet(
            f"color: {C_GHOST_WHITE}; font-size: 13px; font-weight: 500;"
            " background: transparent;"
        )

        layout.addWidget(self._spinner, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._lbl)

    # ── API pública ───────────────────────────────────────────────────────────

    def show_with_message(self, msg: str) -> None:
        self._lbl.setText(msg)
        self.resize(self.parent().size())
        self._center_card()
        self._spinner.start()
        self.show()
        self.raise_()

    def hide_overlay(self) -> None:
        self._spinner.stop()
        self.hide()

    # ── overrides ─────────────────────────────────────────────────────────────

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._center_card()

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 150))
        p.end()

    # ── privado ───────────────────────────────────────────────────────────────

    def _center_card(self) -> None:
        self._card.move(
            (self.width()  - self._card.width())  // 2,
            (self.height() - self._card.height()) // 2,
        )
