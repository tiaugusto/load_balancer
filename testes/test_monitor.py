# Queda, recuperação e limite de reinícios com processos reais.

import os
import signal
import socket
import unittest

from apoio import free_addresses, start_service, wait_until
from load_balance import LoadBalancer
from management.monitoramento import Monitor
from servers.Table import ServerTable
from servers.server_class import Server


class MonitorTests(unittest.TestCase):
    def start_monitor(self, table, **options):
        monitor = Monitor(table, **options)
        self.addCleanup(monitor.stop)
        monitor.start()
        return monitor

    def test_successful_recovery_renews_attempts_and_preserves_other_client(self):
        servers = [Server(id, *address, _enable="YES" if id < 2 else "NO")
                   for id, address in enumerate(free_addresses(3))]
        table = ServerTable(filename=None, servers=servers)
        monitor = self.start_monitor(table, interval=0.05, restart_delay=0.3, max_restarts=1)
        self.assertEqual(set(monitor.get_processes()), {0, 1})
        lb = start_service(self, LoadBalancer(("127.0.0.1", 0), table.select_server,
                                              table.release_server))
        with socket.create_connection(lb.address, timeout=5) as first, first.makefile("rb") as broken:
            first.sendall(b"primeiro\n")
            self.assertEqual(broken.readline(), b"OK server=0\n")
            with (socket.create_connection(lb.address, timeout=5) as other,
                  other.makefile("rb") as survivor):
                other.sendall(b"segundo\n")
                self.assertEqual(survivor.readline(), b"OK server=1\n")
                for _ in range(2):
                    pid = monitor.get_processes()[0]
                    os.kill(pid, signal.SIGKILL)
                    wait_until(lambda: table.get_server(0).status_server == "DOWN")
                    other.sendall(b"continua\n")
                    self.assertEqual(survivor.readline(), b"OK server=1\n")
                    wait_until(lambda: table.get_server(0).status_server == "UP")
                    self.assertNotEqual(monitor.get_processes()[0], pid)
                self.assertEqual(broken.read(), b"")
                with (socket.create_connection(lb.address, timeout=5) as incoming,
                      incoming.makefile("rb") as recovered):
                    incoming.sendall(b"apos recuperar\n")
                    self.assertEqual(recovered.readline(), b"OK server=0\n")
        wait_until(lambda: table.snapshot()["num_total_connections"] == 0)

    def test_disabled_server_is_checked_without_restart(self):
        table = ServerTable(filename=None, servers=[Server(0, *free_addresses(1)[0], _enable="YES")])
        monitor = self.start_monitor(table, interval=0.05, timeout=0.1, restart_delay=0)
        pid = monitor.get_processes()[0]
        monitor.execute("disable", 0)
        os.kill(pid, signal.SIGSTOP)
        try:
            wait_until(lambda: table.get_server(0).status_server == "DOWN")
            monitor.check_once()
            self.assertEqual(monitor.get_processes()[0], pid)
        finally:
            if monitor.get_processes().get(0) == pid:
                os.kill(pid, signal.SIGCONT)
        wait_until(lambda: table.get_server(0).status_server == "UP")
        self.assertEqual(table.get_server(0)._enable, "NO")
        self.assertIsNone(table.select_server())

    def test_consecutive_failed_restarts_stop_with_occupied_port(self):
        with socket.socket() as occupied:
            occupied.bind(("127.0.0.1", 0))
            occupied.listen()
            table = ServerTable(filename=None, servers=[Server(0, *occupied.getsockname(), _enable="YES")])
            with self.assertLogs("Monitor", level="WARNING") as logs:
                monitor = self.start_monitor(table, interval=60, restart_delay=0,
                                             max_restarts=2, startup_timeout=0.2)
                for _ in range(3):
                    monitor.check_once()
            self.assertEqual(sum("Reinício servidor=" in line for line in logs.output), 2)
            self.assertEqual(table.get_server(0).status_server, "DOWN")
            self.assertIsNone(table.select_server())
            monitor.stop()
            with socket.create_connection(occupied.getsockname(), timeout=5):
                pass
