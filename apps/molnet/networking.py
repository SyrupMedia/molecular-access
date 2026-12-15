import socket


class ManagedProducer:
    def __init__(self, name, port=3525):
        self.name = name
        self.port: int = port
        self.socket_instance = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.buffer_size: int = 1024

        self.connect()

    def connect(self):
        self.socket_instance.connect(("127.0.0.1", self.port))

    def send_data(self, data_string):
        print(f"Sending data {data_string}")
        self.socket_instance.sendall(bytes(data_string, encoding="utf-8"))


def listener_update(
    _buffer_size: int, _socket_instance: socket.socket, _callback: callable
):
    _socket_instance.listen()

    print(f"Created listener.")

    while True:
        print("Awaiting new connection.\r")

        connection, address = _socket_instance.accept()

        data = connection.recv(_buffer_size)

        if data:
            data_string = data.decode("utf-8")
            print(f"Received data {data_string}")
            _callback(data_string)
            data = None


class ManagedConsumer:
    def __init__(self, name, port=3525):
        self.name = name
        self.port: int = port
        self.socket_instance = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.buffer_size: int = 1024

        self.host()

    def host(self):
        print(f"Connecting on port {self.port}")
        self.socket_instance.bind(("127.0.0.1", self.port))

    def subscribe_update(self, callback: callable):
        listener_update(
            _buffer_size=self.buffer_size,
            _socket_instance=self.socket_instance,
            _callback=callback,
        )
