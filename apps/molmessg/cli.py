import argparse
import sys
import json
import os
import threading

import molaccesspy
import molnet.networking

from molcommon import communication


def message_create(method: str, argument_dictionary: dict) -> dict:
    print(argument_dictionary)
    new_message = {"message": {"method": str(method), "arguments": argument_dictionary}}

    return new_message


class ConsumerThread(threading.Thread):
    def __init__(
        self,
        channel_instance_route,
        application_channel_instance,
        networking_port,
        application_interface_mode,
        args=(),
        kwargs=None,
    ):
        threading.Thread.__init__(self, args=(), kwargs=None)

        self.channel_instance_route = channel_instance_route
        self.networking_port = networking_port
        self.application_interface_mode = application_interface_mode

    def on_update(self, data: str):
        print("Updated thread.")
        print(data)

    def run(self):
        print(
            f":: Creating new consumer thread on route `{self.channel_instance_route}`."
        )

        if self.application_interface_mode == communication.INTERFACE_IPC:
            ipc_instance = molaccesspy.ManagedConsumer(self.channel_instance_route)
        elif (
            self.application_interface_mode == communication.INTERFACE_SOCKET_NETWORKING
        ):
            ipc_instance = molnet.networking.ManagedConsumer(
                self.channel_instance_route, self.networking_port
            )

        ipc_instance.subscribe_update(self.on_update)


class CommandManager:
    commands: list = ["HELP", "SEND", "JSEND", "EXIT"]
    is_announced: bool = False
    announced_route = ""

    application_channel_instance = None

    def __init__(
        self,
        messaging_channel_instance,
        networking_port,
        networking_port_consumer,
        application_interface_mode,
    ):
        self.application_channel_instance = messaging_channel_instance
        self.networking_port = networking_port
        self.networking_port_consumer = networking_port_consumer
        self.application_interface_mode = application_interface_mode

    def command_help(self):
        help_message = """
        Syntax: [COMMAND] [ARGUMENTS]
        Commands:
            'HELP' : Display this message.
            'SEND' : Send a message to `molaccessd`. Space-seperated arguments will be concatenated into a JSON string.
            'JSEND' : Send a raw JSON string to `molaccessd`. Expects JSON-formatted string as argument.
            'EXIT' : Safely exits this program."""

        print(help_message)

    def command_send(self, method_argument_string, argument_dictionary):
        message = message_create(method_argument_string, argument_dictionary)
        message_json = json.dumps(message)

        create_consumer = False
        is_announcing: bool = False
        procedure = message["message"]["method"]

        # Check if the procedure call to be sent out requires a ManagedConsumer
        match procedure:
            case "READ":
                create_consumer = True
            case "STAT":
                create_consumer = True
            case "ANNOUNCE":
                self.announced_route = message["message"]["arguments"][
                    "connection_route"
                ]
                is_announcing = True
            case _:
                pass

        # If it does, create one in a new thread with the route passed in the message
        # The route specified should never equal `molaccessd`, and `molaccessd`'s
        # newly created ManagedProducer should send data back to the route specified
        # by the message sent from `molmessg`.
        if is_announcing and self.is_announced:
            print(
                ":: Error: `ANNOUNCE` procedure may not be called, this instance has already been announced."
            )
        elif is_announcing:
            print(f":: Announcing this instance as {self.announced_route}")
            self.is_announced = True

        if create_consumer:
            if not self.is_announced:
                print(
                    ":: Error: The `READ` or `STAT` procedures may not be called without having announced."
                )

                return

            print(
                f":: Procedure `{procedure}` requires a consumer, creating one in a new thread."
            )

            consumer_thread = ConsumerThread(
                self.announced_route,
                self.application_channel_instance,
                self.networking_port_consumer,
                application_interface_mode=self.application_interface_mode,
            )
            consumer_thread.start()

        print(self.application_channel_instance)
        self.application_channel_instance.send_data(str(message_json))

        if create_consumer:
            consumer_thread.join()

    def command_send_json(self, json_string):
        self.application_channel_instance.send_data(str(json_string))

    def command_exit(self):
        sys.exit(0)


class MolecularMesssagingBase:
    application_channel_instance = None
    command_manager = None
    command_dictionary: dict[str, callable] = None
    should_loop = True
    arguments = None
    channel_instance_route: str = "molaccessd"
    networking_port: int = 3525
    networking_port_consumer: int = 3626

    def __init__(self):
        self.arguments = self.arguments_create()

        if self.arguments.ipc:
            self.application_interface_mode = communication.INTERFACE_IPC
        else:
            self.application_interface_mode = communication.INTERFACE_SOCKET_NETWORKING

        if self.application_interface_mode == communication.INTERFACE_IPC:
            self.application_channel_instance = molaccesspy.ManagedProducer(
                self.channel_instance_route
            )
        elif (
            self.application_interface_mode == communication.INTERFACE_SOCKET_NETWORKING
        ):
            self.application_channel_instance = molnet.networking.ManagedProducer(
                self.channel_instance_route, self.networking_port
            )

        self.command_manager = CommandManager(
            self.application_channel_instance,
            networking_port=self.networking_port,
            networking_port_consumer=self.networking_port_consumer,
            application_interface_mode=self.application_interface_mode,
        )

        self.command_dictionary: dict[str, callable] = {
            "HELP": self.command_manager.command_help,
            "SEND": self.command_manager.command_send,
            "JSEND": self.command_manager.command_send_json,
            "EXIT": self.command_manager.command_exit,
        }

    def call_command(self, data_input_raw: str):
        if not data_input_raw or len(data_input_raw) < 1:
            return

        data_input = data_input_raw.split()
        command = data_input[0]
        command_arguments = data_input[2:]
        command_arguments_dictionary = {}

        print(f"Calling command {command}")

        for argument in command_arguments:
            argument = argument.split("=")
            command_arguments_dictionary[argument[0]] = argument[1]

        if command not in self.command_manager.commands:
            self.command_manager.command_help()
        else:
            if command == "HELP":
                self.command_manager.command_help()
            elif command == "EXIT":
                self.command_manager.command_exit()
            elif command == "SEND":
                self.command_manager.command_send(
                    data_input[1], command_arguments_dictionary
                )
            else:
                # Match first element of list to command dictionary, and provide the rest of the list as arguments.
                self.command_dictionary[command](command_arguments)

    def arguments_create(self):
        argument_parser = argparse.ArgumentParser(
            prog="molmessg",
            description="An interactive interpreter shell (REPL) for Molecular, allowing you to send IPC messages to processes connected to molaccessd.",
        )
        argument_parser.add_argument(
            "-c",
            "--command",
            help="Pass a string to be interpreted; similar to `bash -c`, `python -c`, etc.",
        )
        argument_parser.add_argument(
            "-r",
            "--route",
            default="molaccessd",
            help="The IPC route which should be used for communications. This value must be the same across any process using Molecular! Changing this value is NOT recommended.",
        )
        argument_parser.add_argument(
            "script",
            help="A `molmsg` script to parse commands from.",
        )
        argument_parser.add_argument(
            "-p",
            "--consumer-port",
            help="The TCP/IP port for incoming traffic from `molaccessd` to `molmessg`'s consumer thread.",
            default=3626,
        )
        argument_parser.add_argument(
            "-i",
            "--ipc",
            help="Use the experimental `libipc` back-end rather than TCP networking.",
            action="store_true",
        )

        arguments = argument_parser.parse_args()

        self.networking_port_consumer = arguments.consumer_port
        self.channel_instance_route = arguments.route

        return arguments

    def message(self):
        if self.should_loop:
            while self.should_loop:
                data_input_raw: str = str(input("molmessg shell: "))

                self.call_command(data_input_raw)
        elif self.arguments.command:
            self.call_command(str(self.arguments.command))
        elif self.arguments.script:
            line_count: int = 0

            with open(
                file=f"{self.arguments.script}", mode="r", encoding="utf-8"
            ) as script_file:
                script_string: str = script_file.readlines()

                for line in script_string:
                    line_count += 1

                    print(f"Parsing line {line_count}:   \n{line}")

                    # ignore comments
                    if line.startswith("#"):
                        pass
                    elif not line:
                        pass
                    else:
                        # To do: Support semicolons.
                        # if ';' in line
                        # # Check if semicolon is in between qoutes or not.
                        # # If it isn't then treat it as a delimiter between commands.
                        # pass

                        command = str(line).split()

                        if command:
                            command = command[0]

                            # Check if the first word of the line is a valid command
                            if command in CommandManager.commands:
                                self.call_command(str(line))
                            else:
                                # To do: Unified way to safely throw errors.
                                raise Exception(
                                    f"Command `{command}` is not a valid command."
                                )


def main():
    print(f":: Running `molmessg` with PID `{os.getpid()}`.")

    molecular_messaging_base_instance = MolecularMesssagingBase()

    if molecular_messaging_base_instance.arguments.command:
        molecular_messaging_base_instance.should_loop = False
    elif molecular_messaging_base_instance.arguments.script:
        molecular_messaging_base_instance.should_loop = False

    try:
        molecular_messaging_base_instance.message()
    except KeyboardInterrupt:
        molecular_messaging_base_instance.should_loop = False


if __name__ == "__main__":
    main()
