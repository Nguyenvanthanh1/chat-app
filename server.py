import sys
import os
import base64
from PySide6.QtWidgets import QApplication, QMainWindow, QTextEdit, QVBoxLayout, QWidget, QLabel
from PySide6.QtNetwork import QTcpServer, QTcpSocket
from PySide6.QtCore import Qt, Signal, QObject, QDataStream
from Socket.widgetPopup import NotificationManager
from PySide6.QtWebSockets import QWebSocketServer, QWebSocket
import json
import time


class ServerCommunicate(QObject):
    new_message = Signal(str)
    client_connected = Signal()
    client_disconnected = Signal(str)


class ChatServer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Chat Server - Emoji & File")
        self.setGeometry(100, 100, 500, 400)
        self.managerInfor = NotificationManager()
        self.currentExtension = None
        self.currentType = None
        self.clients = {}  # {socket: username}
        self.communicate = ServerCommunicate()
        self.communicate.new_message.connect(self.append_log)
        self.communicate.client_connected.connect(self.update_client_count)
        self.communicate.client_disconnected.connect(self.update_client_count)
        # Tạo thư mục lưu file
        self.file_dir = "received_files"
        if not os.path.exists(self.file_dir):
            os.makedirs(self.file_dir)

        # UI
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout()

        self.status_label = QLabel("Server chưa chạy")
        layout.addWidget(self.status_label)

        self.client_count_label = QLabel("Số client: 0")
        layout.addWidget(self.client_count_label)

        self.log_display = QTextEdit()
        self.log_display.setReadOnly(True)
        layout.addWidget(self.log_display)

        central_widget.setLayout(layout)

        # Khởi động server
        self.server = QWebSocketServer("ChatServer", QWebSocketServer.SslMode.NonSecureMode)
        self.server.newConnection.connect(self.handle_new_connection)

        if self.server.listen(port=12345):
            self.status_label.setText(f"Server đang chạy tại port 12345")
            self.communicate.new_message.emit("Server đã khởi động")
        else:
            self.status_label.setText(f"Lỗi khởi động server: {self.server.errorString()}")

    def handle_new_connection(self):
        client_socket = self.server.nextPendingConnection()
        client_socket.textMessageReceived.connect(lambda msg: self.handleText(client_socket, msg))
        client_socket.binaryMessageReceived.connect(lambda file: self.handleFile(client_socket, file))
        client_socket.disconnected.connect(lambda: self.handle_client_disconnect(client_socket))

        self.clients[client_socket] = "Ẩn danh"
        self.communicate.new_message.emit(f"Client mới đã kết nối từ {client_socket.peerAddress().toString()}")

    def handleText(self, client, data):
        client_ip = client.peerAddress().toString()
        if data.startswith("META:"):
            dataJson = data.replace("META:", " ").strip()
            dataJsonLoad = json.loads(dataJson)
            if dataJsonLoad['type'] in ('image', 'file'):
                self.currentExtension = dataJsonLoad['ext']
                self.currentType = dataJsonLoad['type']
        if data.startswith("USERNAME:"):
            username = data[9:]
            self.clients[client] = username
            welcome_msg = f"SYSTEM:{username} đã tham gia phòng chat"
            self.broadcast_message(welcome_msg, None)
            self.communicate.new_message.emit(f"{client_ip} đăng ký tên: {username}")
            self.communicate.client_connected.emit()
        # Xử lý emoji
        elif data.startswith("EMOJI:"):
            username = self.clients.get(client, "Ẩn danh")
            emoji_data = data[6:]  # Bỏ phần "EMOJI:"
            full_message = f"{username}: {emoji_data}"
            self.broadcast_message(full_message, client)
            self.communicate.new_message.emit(f"[{username}] gửi emoji: {emoji_data}")
        else:
            username = self.clients.get(client, "Ẩn danh")
            full_message = f"{username}: {data}"
            self.broadcast_message(full_message, client)
            self.communicate.new_message.emit(f"[{username}] {data}")

    def handleFile(self, client, fileData):
        self.broadcast_file(fileData)
        # print(fileData)
        # userName = self.clients[client]
        # pathSave = 'uploads'
        # os.makedirs(pathSave, exist_ok=True)
        # pathData = os.path.join(pathSave, f"{userName}_{time.time()}.{self.currentExtension}")
        # if self.currentExtension:
        #     with open(pathData, 'wb') as fileNew:
        #         fileNew.write(fileData.data())
        #     client.sendTextMessage(f"FILE:{pathData}")

    def save_and_broadcast_file(self, username, filename, file_data_base64, sender_socket):
        """Lưu file và gửi thông báo đến tất cả client"""
        try:
            # Tạo tên file an toàn
            safe_filename = f"{username}_{filename}"
            filepath = os.path.join(self.file_dir, safe_filename)

            # Giải mã base64 thành bytes và lưu file
            file_bytes = base64.b64decode(file_data_base64)
            with open(filepath, 'wb') as f:
                f.write(file_bytes)

            # Gửi thông báo file đến tất cả client
            file_msg = f"FILE_NOTIFICATION:{username}:{safe_filename}:{filename}"
            self.broadcast_message(file_msg, None)
            self.communicate.new_message.emit(f"[{username}] đã gửi file: {filename}")

        except Exception as e:
            self.communicate.new_message.emit(f"Lỗi xử lý file từ {username}: {str(e)}")

    def handle_client_disconnect(self, client_socket):
        if client_socket in self.clients:
            username = self.clients[client_socket]
            del self.clients[client_socket]

            if username != "Ẩn danh":
                leave_msg = f"SYSTEM:{username} đã rời khỏi phòng chat"
                self.broadcast_message(leave_msg, None)

            self.communicate.new_message.emit(f"Client {username} đã ngắt kết nối")
            self.send_user_list()

    def broadcast_message(self, message, sender_socket: QWebSocket or None):
        """Gửi tin nhắn đến tất cả client (trừ sender nếu có)"""
        for client_socket in list(self.clients.keys()):
            if client_socket != sender_socket:
                try:
                    client_socket.sendTextMessage(message)
                    self.send_user_list()
                except:
                    pass

    def broadcast_file(self, fileData):
        for client_socket in list(self.clients.keys()):
                try:
                    client_socket.sendBinaryMessage(fileData)
                except:
                    pass

    def send_user_list(self):
        """Gửi danh sách người dùng hiện tại đến tất cả client"""
        usernames = [name for name in self.clients.values() if name != "Ẩn danh"]
        user_list_msg = "USER_LIST:" + "|".join(usernames)

        for client_socket in self.clients:
            try:
                client_socket.sendTextMessage(user_list_msg)
            except:
                pass

    def append_log(self, message):
        self.log_display.append(message)

    def update_client_count(self):
        count = len([name for name in self.clients.values() if name != "Ẩn danh"])
        self.client_count_label.setText(f"Số client: {count}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    server = ChatServer()
    server.show()
    sys.exit(app.exec())
