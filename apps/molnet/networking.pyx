import socket


class ManagedProducer:
    def __init__(self, name, port=3525):
        self.name = name
        self.port: int = port
        self.socket_instance = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.buffer_size: int = 8192

        self.connect()

    def connect(self):
        self.socket_instance.connect(("127.0.0.1", self.port))

    def send_data(self, data_string):
        data_string = data_string.replace("\n", "")

        if "\n" in data_string:
            print(f"Received a string containing newlines, ignoring message.")
        else:
            data_string = f"MOL*BEG*{data_string}*END*\n"
            data_bytes = bytes(data_string, encoding="utf-8")

            print(f"Sending data {data_string}")

            self.socket_instance.sendall(data_bytes)


def listener_update(
    _buffer_size: int, _socket_instance: socket.socket, _callback: callable
):
    callback_proceed = False

    _socket_instance.listen()

    print(f"Created listener.")

    connection, address = _socket_instance.accept()

    while True:
        print("Awaiting new connection.", end="\r")

        data = connection.recv(_buffer_size)

        if data:
            data_string = data.decode("utf-8")

            print(f"Received data \n\n```\n{data_string}\n```\n")

            for data_chunk in data_string.split("\n"):
                if data_chunk.startswith("MOL*BEG*"):
                    data_chunk = data_chunk[len("MOL*BEG*") :]
                    callback_proceed = True
                else:
                    callback_proceed = False

                if data_chunk.endswith("*END*"):
                    data_chunk = data_chunk[: -len("*END*")]
                    callback_proceed = True
                else:
                    callback_proceed = False

                if data_chunk and callback_proceed:
                    _callback(data_chunk)

        data = ""
        callback_proceed = False


class ManagedConsumer:
    def __init__(self, name, port=3525):
        self.name = name
        self.port: int = port
        self.socket_instance = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.buffer_size: int = 8192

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
