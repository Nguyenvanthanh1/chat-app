from PySide6.QtWidgets import (
    QApplication, QWidget, QLabel, QVBoxLayout, QGraphicsOpacityEffect, QFrame
)
from PySide6.QtCore import Qt, QTimer, QPoint, QPropertyAnimation, Signal
from PySide6.QtGui import QFont
from collections import deque
import sys


class NotificationPopup(QWidget):
    closed = Signal()
    WIDTH, HEIGHT, MARGIN = 300, 80, 10
    ANIM_MS = 150

    def __init__(self, title, message, pos: QPoint, duration=2000):
        super().__init__(None, Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self.move(pos)

        # Khung nền có border
        frame = QFrame(self)
        frame.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border: 2px solid #0078d7;
                border-radius: 10px;
                
            }
            QFrame QWidget{
                border:None;
            }
        """)
        frame.setGeometry(0, 0, self.WIDTH, self.HEIGHT)

        # Nội dung
        title_lbl = QLabel(f"<b>{title}</b>", frame)
        title_lbl.setFont(QFont("Sans", 10))
        msg_lbl = QLabel(message, frame)
        msg_lbl.setFont(QFont("Sans", 9))

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(15, 10, 15, 10)
        layout.addWidget(title_lbl)
        layout.addWidget(msg_lbl)

        # Hiệu ứng mờ dần
        self.effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.effect)

        self.anim_in = QPropertyAnimation(self.effect, b"opacity", self)
        self.anim_in.setDuration(self.ANIM_MS)
        self.anim_in.setStartValue(0.0)
        self.anim_in.setEndValue(1.0)
        self.anim_in.start()

        QTimer.singleShot(duration, self._start_fade_out)
        self.show()

    def _start_fade_out(self):
        self.anim_out = QPropertyAnimation(self.effect, b"opacity", self)
        self.anim_out.setDuration(self.ANIM_MS)
        self.anim_out.setStartValue(1.0)
        self.anim_out.setEndValue(0.0)
        self.anim_out.finished.connect(self._on_fade_out_done)
        self.anim_out.start()

    def _on_fade_out_done(self):
        self.close()
        self.closed.emit()


class NotificationManager:
    def __init__(self):
        self.queue = deque()
        self.is_showing = False
        self.current_popup = None

    def show(self, title, message, duration=2000):
        self.queue.append((title, message, duration))
        if not self.is_showing:
            self._show_next()

    def _show_next(self):
        if not self.queue:
            self.is_showing = False
            self.current_popup = None
            return

        title, message, duration = self.queue.popleft()
        self.is_showing = True

        screen = QApplication.primaryScreen().availableGeometry()
        x = screen.right() - NotificationPopup.WIDTH - NotificationPopup.MARGIN
        y = screen.bottom() - NotificationPopup.HEIGHT - NotificationPopup.MARGIN

        self.current_popup = NotificationPopup(title, message, QPoint(x, y), duration)
        self.current_popup.closed.connect(self._on_popup_closed)

    def _on_popup_closed(self):
        QTimer.singleShot(0, self._show_next)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    mgr = NotificationManager()

    # Giả lập tin nhắn đến liên tiếp
    mgr.show("Tin nhắn 1", "Bạn có tin nhắn mới", 2500)
    mgr.show("Tin nhắn 2", "Một tin nữa vừa đến", 2500)
    mgr.show("Tin nhắn 3", "Kiểm tra ngay!", 2500)

    sys.exit(app.exec())
