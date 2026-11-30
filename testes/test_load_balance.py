# Encaminhamento TCP e contadores com conexões reais.

import socket
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack

from apoio import start_service, wait_until
from load_balance import LoadBalancer
from servers.Server import TCPServer
from servers.Table import ServerTable
from servers.server_class import Server


class LoadBalancerTests(unittest.TestCase):
    def test_large_stream_preserves_bytes_and_half_close(self):
        with socket.socket() as listener, ThreadPoolExecutor(max_workers=1) as executor:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            listener.settimeout(5)
            address = listener.getsockname()

            def respond():
                connection, _ = listener.accept()
                with connection, connection.makefile("rb") as request:
                    connection.settimeout(5)
                    connection.sendall(b"ola\n")
                    connection.sendall(request.read())

            reply = executor.submit(respond)
            lb = start_service(self, LoadBalancer(("127.0.0.1", 0), lambda: address))
            payload = bytes(range(256)) * 1024
            with socket.create_connection(lb.address, timeout=5) as client:
                with client.makefile("rb") as response:
                    self.assertEqual(response.readline(), b"ola\n")
                    for offset in range(0, len(payload), 997):
                        client.sendall(payload[offset:offset + 997])
                    client.shutdown(socket.SHUT_WR)
                    self.assertEqual(response.read(), payload)
            reply.result(timeout=5)

    def test_concurrent_sessions_through_real_tcp_servers(self):
        servers = [start_service(self, TCPServer(("127.0.0.1", 0), id)) for id in range(2)]
        table = ServerTable(filename=None, servers=[Server(s.id, *s.address, "UP", "YES")
                                                    for s in servers])
        lb = start_service(self, LoadBalancer(("127.0.0.1", 0), table.select_server,
                                              table.release_server))
        sessions = []
        with ExitStack() as connections:
            for id in (0, 1, 0, 1):
                client = connections.enter_context(socket.create_connection(lb.address, timeout=5))
                response = connections.enter_context(client.makefile("rb"))
                client.sendall(b"pedido\n")
                self.assertEqual(response.readline(), f"OK server={id}\n".encode())
                sessions.append((client, response))
            state = table.snapshot()
            self.assertEqual(state["num_total_connections"], 4)
            self.assertEqual([s["num_connections"] for s in state["servers"]], [2, 2])
            client, response = sessions[0]
            client.sendall(b"mesma conexao\n")
            self.assertEqual(response.readline(), b"OK server=0\n")
            lb.shutdown()
            for _, response in sessions:
                self.assertEqual(response.read(), b"")
        self.assertEqual(table.snapshot()["num_total_connections"], 0)

    def test_failed_backend_releases_only_its_own_reservation(self):
        healthy = start_service(self, TCPServer(("127.0.0.1", 0)))
        with socket.socket() as unavailable:
            unavailable.bind(("127.0.0.1", 0))
            table = ServerTable(filename=None, servers=[
                Server(0, *healthy.address, "UP", "YES"),
                Server(1, *unavailable.getsockname(), "UP", "YES")
            ])
            lb = start_service(self, LoadBalancer(("127.0.0.1", 0), table.select_server,
                                                  table.release_server))
            with socket.create_connection(lb.address, timeout=5) as active:
                with active.makefile("rb") as response:
                    active.sendall(b"pedido\n")
                    self.assertEqual(response.readline(), b"OK server=0\n")
                    with socket.create_connection(lb.address, timeout=5) as rejected:
                        self.assertEqual(rejected.recv(1), b"")
                    wait_until(lambda: table.get_server(1).num_connections == 0)
                    self.assertEqual(table.snapshot()["num_total_connections"], 1)
                    active.sendall(b"continua\n")
                    self.assertEqual(response.readline(), b"OK server=0\n")
            wait_until(lambda: table.snapshot()["num_total_connections"] == 0)
