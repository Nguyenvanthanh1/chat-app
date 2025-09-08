import sys
import json
import os
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QTextEdit, QLineEdit, QPushButton,
    QVBoxLayout, QWidget, QLabel, QHBoxLayout, QInputDialog, QMessageBox,
    QFileDialog, QDialog, QGridLayout, QScrollArea,
)
from PySide6.QtGui import QPixmap, QTextCursor
from PySide6.QtCore import Signal, QObject, QFileInfo, QByteArray, QDataStream, QIODevice, QUrl
from Socket.widgetPopup import NotificationManager
from PySide6.QtWebSockets import QWebSocket
import re
import time
import html


class EmojiDialog(QDialog):
    """Dialog chọn emoji"""
    emoji_selected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Chọn Emoji")
        self.setModal(True)
        self.setup_ui()
        self.setStyleSheet(self.get_dark_style())

    def get_dark_style(self):
        return """
            QDialog {
                background-color: #2d2d2d;
                color: white;
            }
            QPushButton {
                background-color: #3d3d3d;
                color: white;
                border: 1px solid #555555;
                border-radius: 5px;
                padding: 5px;
                font-size: 18px;
            }
            QPushButton:hover {
                background-color: #4d4d4d;
            }
            QInputDialog QPushButton {
                background-color: #5e81ac;
                color: #eceff4;
                padding: 6px 12px;
                border: none;
                border-radius: 4px;
            }    
            QInputDialog QPushButton:hover {
                background-color: #81a1c1;
            } 
            QInputDialog QPushButton:pressed {
                background-color: #4c566a;
   
            }
        """

    def setup_ui(self):
        layout = QVBoxLayout()

        # Các emoji phổ biến
        emojis = [
            "😀", "😂", "🥰", "😎", "🤩", "😍", "🤗", "🤑",
            "🤔", "😴", "😱", "🤯", "🥶", "🤠", "😈", "👻",
            "👍", "👎", "👏", "🙌", "👌", "💪", "👀", "❤️",
            "🎉", "🔥", "💯", "✨", "💥", "⭐", "🌟", "💫"
        ]

        grid_layout = QGridLayout()
        grid_layout.setSpacing(5)

        row, col = 0, 0
        for i, emoji in enumerate(emojis):
            btn = QPushButton(emoji)
            btn.setFixedSize(40, 40)
            btn.setStyleSheet("font-size: 18px; background-color: transparent; border: none;")
            btn.clicked.connect(lambda checked, e=emoji: self.select_emoji(e))
            grid_layout.addWidget(btn, row, col)
            col += 1
            if col > 7:
                col = 0
                row += 1

        scroll_area = QScrollArea()
        scroll_widget = QWidget()
        scroll_widget.setLayout(grid_layout)
        scroll_area.setWidget(scroll_widget)
        scroll_area.setWidgetResizable(True)
        scroll_area.setMaximumHeight(200)
        scroll_area.setStyleSheet("background-color: #2d2d2d; border: none;")

        layout.addWidget(scroll_area)
        self.setLayout(layout)

    def select_emoji(self, emoji):
        self.emoji_selected.emit(emoji)
        self.accept()


class Communicate(QObject):
    received = Signal(str)
    user_list_updated = Signal(list)
    file_received = Signal(str, str, str)  # safe_filename, original_filename, username


class ChatClient(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Messenger - Chat Nội Bộ")
        self.setGeometry(100, 100, 800, 600)
        self.managerInfor = NotificationManager()

        self.username = ""
        self.HOST = '127.0.0.1'  # Thay bằng IP của máy server
        self.PORT = 12345
        self.serverName = f"ws://{self.HOST}:{self.PORT}"
        # Tạo thư mục lưu file nhận được
        self.file_dir = "received_files"
        if not os.path.exists(self.file_dir):
            os.makedirs(self.file_dir)

        self.signal = Communicate()
        self.signal.received.connect(self.display_message)
        self.signal.user_list_updated.connect(self.update_user_list)
        self.signal.file_received.connect(self.handle_file_received)

        self.setup_ui()
        self.apply_messenger_style()
        self.get_username()

    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar (danh sách người dùng)
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar_layout = QVBoxLayout()
        sidebar_layout.setContentsMargins(15, 15, 15, 15)

        sidebar_title = QLabel("Người dùng online")
        sidebar_title.setObjectName("sidebarTitle")
        sidebar_layout.addWidget(sidebar_title)

        self.user_list_display = QTextEdit()
        self.user_list_display.setReadOnly(True)
        self.user_list_display.setObjectName("userList")
        sidebar_layout.addWidget(self.user_list_display)

        sidebar.setLayout(sidebar_layout)
        sidebar.setFixedWidth(200)

        # Main chat area
        chat_container = QWidget()
        chat_layout = QVBoxLayout()
        chat_layout.setContentsMargins(15, 15, 15, 15)
        chat_layout.setSpacing(10)

        # Header
        header = QWidget()
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        self.status_label = QLabel("Đang kết nối...")
        self.status_label.setObjectName("statusLabel")
        header_layout.addWidget(self.status_label)
        header.setLayout(header_layout)
        chat_layout.addWidget(header)

        # Chat display
        self.chat_display = QTextEdit()
        self.chat_display.setReadOnly(True)
        self.chat_display.setObjectName("chatDisplay")
        chat_layout.addWidget(self.chat_display)

        # Input area
        input_container = QWidget()
        input_container.setObjectName("inputContainer")
        input_layout = QHBoxLayout()
        input_layout.setContentsMargins(10, 10, 10, 10)

        self.message_input = QLineEdit()
        self.message_input.setPlaceholderText("Aa")
        self.message_input.setObjectName("messageInput")

        self.emoji_button = QPushButton("😊")
        self.emoji_button.setObjectName("emojiButton")
        self.emoji_button.setFixedSize(35, 35)

        self.file_button = QPushButton("📎")
        self.file_button.setObjectName("fileButton")
        self.file_button.setFixedSize(35, 35)

        self.send_button = QPushButton("➤")
        self.send_button.setObjectName("sendButton")
        self.send_button.setFixedSize(35, 35)

        input_layout.addWidget(self.message_input)
        input_layout.addWidget(self.emoji_button)
        input_layout.addWidget(self.file_button)
        input_layout.addWidget(self.send_button)

        input_container.setLayout(input_layout)
        chat_layout.addWidget(input_container)

        chat_container.setLayout(chat_layout)

        main_layout.addWidget(sidebar)
        main_layout.addWidget(chat_container)

        central_widget.setLayout(main_layout)

        # Kết nối sự kiện
        self.send_button.clicked.connect(self.send_message)
        self.message_input.returnPressed.connect(self.send_message)
        self.emoji_button.clicked.connect(self.show_emoji_picker)
        self.file_button.clicked.connect(self.send_file)

    def apply_messenger_style(self):
        """Áp dụng style giống Messenger với nền đen chữ trắng"""
        style = """
            QMainWindow {
                background-color: #1e1e1e;
            }

            #sidebar {
                background-color: #2d2d2d;
                border-right: 1px solid #3d3d3d;
            }

            #sidebarTitle {
                color: #e4e6eb;
                font-size: 16px;
                font-weight: bold;
                margin-bottom: 10px;
            }

            #userList {
                background-color: #2d2d2d;
                color: #e4e6eb;
                border: none;
                font-size: 14px;
                font-family: 'Segoe UI', Helvetica, Arial, sans-serif;
            }

            #statusLabel {
                color: #b0b3b8;
                font-size: 14px;
                font-family: 'Segoe UI', Helvetica, Arial, sans-serif;
            }

            #chatDisplay {
                background-color: #1e1e1e;
                color: #e4e6eb;
                border: none;
                font-size: 15px;
                font-family: 'Montserrat','Segoe UI', Helvetica, Arial, sans-serif;
                line-height: 1.4;
            }

            #inputContainer {
                background-color: #2d2d2d;
                border-radius: 18px;
                border: 1px solid #3d3d3d;
            }

            #messageInput {
                background-color: transparent;
                color: #e4e6eb;
                border: none;
                font-size: 15px;
                font-family: 'Segoe UI', Helvetica, Arial, sans-serif;
                padding: 8px;
            }

            #messageInput:focus {
                outline: none;
            }

            QPushButton {
                background-color: transparent;
                color: #e4e6eb;
                border: none;
                font-size: 16px;
                border-radius: 17px;
            }

            QPushButton:hover {
                background-color: #3d3d3d;
            }

            #sendButton {
                background-color: #0084ff;
                color: white;
                font-size: 18px;
                font-weight: bold;
            }

            #sendButton:hover {
                background-color: #1877f2;
            }

            QTextEdit {
                selection-background-color: #0084ff;
                selection-color: white;
            }

            QScrollBar:vertical {
                background-color: #1e1e1e;
                width: 8px;
                border: none;
            }

            QScrollBar::handle:vertical {
                background-color: #3d3d3d;
                border-radius: 4px;
                min-height: 20px;
            }

            QScrollBar::handle:vertical:hover {
                background-color: #555555;
            }
        """
        self.setStyleSheet(style)

    def get_username(self):
        """Yêu cầu người dùng nhập tên"""
        text, ok = QInputDialog.getText(self, 'Tên người dùng', 'Nhập tên của bạn:')
        if ok and text.strip():
            self.username = text.strip()
            self.status_label.setText(f"Đã kết nối với tên: {self.username}")
            self.connect_to_server()
        else:
            QMessageBox.warning(self, "Lỗi", "Bạn phải nhập tên để tiếp tục!")
            self.get_username()

    def connect_to_server(self):
        self.socket = QWebSocket()
        self.socket.connected.connect(self.on_connected)
        self.socket.textMessageReceived.connect(self.on_ready_read)
        self.socket.binaryMessageReceived.connect(self.onReadFile)
        self.socket.disconnected.connect(self.on_disconnected)
        self.socket.errorOccurred.connect(self.on_error)
        self.socket.open(QUrl(self.serverName))
        # self.socket.connectToHost(self.HOST, self.PORT)

    def on_connected(self):
        self.status_label.setText(f"Đã kết nối - {self.username}")
        self.socket.sendTextMessage(f"USERNAME:{self.username}")

    def send_system_message(self, message):
        """Gửi tin nhắn hệ thống đến server"""
        self.socket.sendTextMessage(message)

    def onReadFile(self, data):
        pixmapImage = QPixmap()
        pixmapImage.loadFromData(data)
        cursor = self.chat_display.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.chat_display.setTextCursor(cursor)
        imageId = f'image_id_{time.time()}'
        url = QUrl(imageId)
        self.chat_display.document().addResource(2, url, pixmapImage)
        cursor.insertHtml(f"<br><img src='{imageId}:{url.toString()}'><br>")
        self.chat_display.append("")

    def on_ready_read(self, data):
        indexList = data.find('USER_LIST:')
        dataUser = data[indexList:].split(":")
        # Xử lý danh sách người dùng
        if data.find('USER_LIST:') != -1:
            if 'USER_LIST' in dataUser:
                user_list_str = dataUser[1]
                users = user_list_str.split("|") if user_list_str else []
                self.signal.user_list_updated.emit(users)

        # Xử lý tin nhắn hệ thống
        elif data.startswith("SYSTEM:"):
            system_msg = data
            self.signal.received.emit(f"📢 {system_msg}")
        # elif data.startswith("FILE:"):
        #     code, fileName = data.split(":")
        #     if fileName:
        #         imagePath = os.path.join(self.serverName, fileName)
        #         self.displayImage(imagePath)
        else:
            self.signal.received.emit(data)

    def on_disconnected(self):
        self.status_label.setText("Đã ngắt kết nối!")
        QMessageBox.warning(self, "Ngắt kết nối", "Mất kết nối với server!")

    def on_error(self, socket_error):
        error_msg = self.socket.errorString()
        self.status_label.setText(f"Lỗi: {error_msg}")
        QMessageBox.critical(self, "Lỗi kết nối", f"Lỗi: {error_msg}")

    def streamContent(self, message, typeContent: int, ext=None):
        pass
        # byteArray = QByteArray()
        # stream = QDataStream(byteArray, QIODevice.OpenModeFlag.WriteOnly)
        # stream.writeInt32(len(message) + 1)
        # stream.writeInt8(typeContent)
        # if ext:
        #     stream.writeString(ext)
        # byteArray.append(message)

    def streamFile(self, data):
        byteArray = QByteArray()
        stream = QDataStream(byteArray, QIODevice.OpenModeFlag.WriteOnly)
        stream.writeInt32(len(data) + 1)
        stream.writeInt8(1)
        byteArray.append(data)
        return byteArray

    def send_message(self):
        message = self.message_input.text().strip()
        if message:
            self.socket.sendTextMessage(message)
            self.display_message(f"{self.username}: {message}")
            self.message_input.clear()

    def show_emoji_picker(self):
        """Hiển thị dialog chọn emoji"""
        dialog = EmojiDialog(self)
        dialog.emoji_selected.connect(self.insert_emoji)
        dialog.exec()

    def insert_emoji(self, emoji):
        """Chèn emoji vào ô nhập liệu"""
        current_text = self.message_input.text()
        self.message_input.setText(current_text + emoji)

    def send_file(self):
        """Chọn và gửi file"""
        file_path, _ = QFileDialog.getOpenFileName(self, "Chọn file để gửi", "",
                                                   "Text Files (*.txt *.pdf);;Images (*.png *.jpg *.gif)")

        if file_path:
            try:
                fileInfor = QFileInfo(file_path)
                fileSize = fileInfor.size()
                fileName = fileInfor.fileName()
                extension = fileInfor.suffix()
                mbSize = fileSize / 1024 / 1024
                if mbSize <= 2:
                    if extension in ('txt', 'pdf', 'png', 'jpg', 'gif'):
                        pass

                    # Đọc file và chuyển sang base64
                    if extension in ('png', 'jpg', 'gif'):
                        meta = {'type': 'image', 'ext': extension}
                        # self.socket.sendTextMessage(f"META:{json.dumps(meta)}")
                        with open(file_path, 'rb') as f:
                            file_data = f.read()
                        self.socket.sendBinaryMessage(QByteArray(file_data))
                        # Gửi đến server
                        self.status_label.setText(f"Đang gửi file: {fileName}")
                else:
                    QMessageBox.warning(self, "Cảnh báo", f"File được gửi không được quá 2MB",
                                        QMessageBox.StandardButton.NoButton, QMessageBox.StandardButton.NoButton)
            except Exception as e:
                QMessageBox.critical(self, "Lỗi", f"Không thể gửi file: {str(e)}", QMessageBox.StandardButton.NoButton,
                                     QMessageBox.StandardButton.NoButton)

    def display_message(self, message):
        # Tạo định dạng tin nhắn giống Messenger
        contentMessage = re.sub(r'<[^>]+>', '', ':'.join(message.split(':')[1:]))
        contentMessage = html.unescape(contentMessage)
        formatted_message = f"<div style='margin: 5px 0;'><span style='color: #0084ff; font-weight: bold;'>{message.split(':')[0]}</span>: <span style='color: #e4e6eb;'>{contentMessage}</span></div>"
        self.chat_display.append(formatted_message)
        print(message.split(':')[1:])
        if self.username not in message.split(':')[0]:
            self.managerInfor.show(f"Tin nhan tu {self.username}", message, 2500)

    def displayImage(self, image):
        message = f"<br><img src='{image}' width=100><br>"
        self.chat_display.insertHtml(message)

    def handle_file_received(self, safe_filename, original_filename, username):
        """Xử lý khi nhận được file"""
        try:
            # Hiển thị thông báo file với style đẹp
            file_html = f"""
            <div style='margin: 10px 0; padding: 10px; background-color: #2d2d2d; border-radius: 8px; border-left: 3px solid #0084ff;'>
                <div style='color: #0084ff; font-weight: bold;'>{username}</div>
                <div style='color: #e4e6eb; margin: 5px 0;'>📁 Đã gửi file: <b>{original_filename}</b></div>
                <div style='color: #b0b3b8; font-size: 12px;'>(File đã được lưu trên server)</div>
            </div>
            """
            self.chat_display.insertHtml(file_html)

        except Exception as e:
            self.chat_display.append(f"<div style='color: #ff6b6b;'>Lỗi xử lý file: {str(e)}</div>")

    def update_user_list(self, users):
        """Cập nhật danh sách người dùng đang online"""
        self.user_list_display.clear()
        for user in users:
            if user:
                self.user_list_display.append(f"🟢 {user}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ChatClient()
    window.show()
    sys.exit(app.exec())
