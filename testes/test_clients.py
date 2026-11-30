# Carga com durações diferentes, falha de conexão e interrupção.

import socket
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor

from apoio import start_service, wait_until
from clients import run_load
from load_balance import LoadBalancer
from servers.Server import TCPServer
from servers.Table import ServerTable
from servers.server_class import Server


class ClientsTests(unittest.TestCase):
    def test_clients_exchange_data_for_their_configured_duration(self):
        server = start_service(self, TCPServer(("127.0.0.1", 0)))
        table = ServerTable(filename=None, servers=[Server(0, *server.address, "UP", "YES")])
        lb = start_service(self, LoadBalancer(("127.0.0.1", 0), table.select_server,
                                              table.release_server))

        report = run_load(lb.address, 4, 0.3, duration_step=0.05)
        self.assertEqual(report["successful"], 4)
        for index, client in enumerate(report["results"]):
            self.assertAlmostEqual(client["requested_seconds"], 0.3 + index * 0.05)
            self.assertGreaterEqual(client["elapsed_seconds"], client["requested_seconds"] - 0.01)
            self.assertGreater(client["bytes_received"], 0)
        wait_until(lambda: table.snapshot()["num_total_connections"] == 0)

    def test_refused_lb_is_reported_for_all_clients(self):
        with socket.socket() as unavailable:
            unavailable.bind(("127.0.0.1", 0))
            report = run_load(unavailable.getsockname(), 3, 0.2)
        self.assertEqual(report["failed"], 3)
        self.assertEqual(report["bytes_received"], 0)

    def test_stop_interrupts_blocked_read(self):
        stop = threading.Event()
        with socket.socket() as listener, ThreadPoolExecutor(max_workers=1) as executor:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            listener.settimeout(5)
            load = executor.submit(run_load, listener.getsockname(), 1, 10,
                                   timeout=10, stop=stop)
            try:
                connection, _ = listener.accept()
                with connection:
                    connection.settimeout(5)
                    self.assertTrue(connection.recv(1024))
                    stop.set()
                    report = load.result(timeout=3)
            finally:
                stop.set()
        self.assertEqual(report["failed"], 1)
