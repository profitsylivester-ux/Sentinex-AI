"""Animated voice visualizer (QPainter). States: off, idle, listening, speaking."""

from __future__ import annotations

import math
import random

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget

from interface import theme


class VoiceVisualizer(QWidget):
    BARS = 48

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(120)
        self.state = "off"
        self.level = 0.0  # 0..1 external audio level (Phase 2)
        self._t = 0.0
        self._heights = [0.05] * self.BARS
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)  # ~30 fps; light on CPU

    def set_state(self, state: str) -> None:
        self.state = state
        self.update()

    def _tick(self) -> None:
        self._t += 0.033
        for i in range(self.BARS):
            phase = self._t * 2.2 + i * 0.35
            if self.state == "off":
                target = 0.04 + 0.02 * math.sin(phase * 0.5)
            elif self.state == "idle":
                target = 0.08 + 0.06 * (0.5 + 0.5 * math.sin(phase))
            elif self.state == "listening":
                target = 0.15 + 0.6 * self.level * (0.5 + 0.5 * math.sin(phase * 1.7)) + random.random() * 0.05
            else:  # speaking
                target = 0.2 + 0.55 * abs(math.sin(phase * 1.3)) * (0.6 + 0.4 * random.random())
            self._heights[i] += (target - self._heights[i]) * 0.25
        self.update()

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        mid = h / 2
        gap = w / self.BARS
        bw = max(2.0, gap * 0.45)
        grad = QLinearGradient(0, 0, w, 0)
        dim = self.state == "off"
        c1, c2 = QColor(theme.BLUE), QColor(theme.CYAN)
        if dim:
            c1.setAlpha(90); c2.setAlpha(90)
        grad.setColorAt(0, c1); grad.setColorAt(0.5, c2); grad.setColorAt(1, c1)
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        for i, v in enumerate(self._heights):
            env = 0.35 + 0.65 * math.sin(math.pi * (i + 0.5) / self.BARS)  # taper at the ends
            bh = max(2.0, v * env * (h - 10))
            x = i * gap + (gap - bw) / 2
            p.drawRoundedRect(QRectF(x, mid - bh / 2, bw, bh), bw / 2, bw / 2)
        if dim:
            p.setPen(QPen(QColor(theme.BORDER), 1))
            p.drawLine(0, int(mid), w, int(mid))
        p.end()
