# Políticas, contadores concorrentes e leitura do cadastro.

import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from management.politcs import LeastConnections, RoundRobin
from servers.Table import ServerTable
from servers.server_class import Server


def server(id, status="UP", enabled="YES"):
    return Server(id, "127.0.0.1", 9001 + id, status, enabled)


class ServerTableTests(unittest.TestCase):
    def test_round_robin_wraps_and_skips_unavailable_servers(self):
        first, last = server(0), server(3)
        table = ServerTable(filename=None, servers=[first, server(1, "DOWN"),
                                                    server(2, enabled="NO"), last])
        sequence = [table.select_server() for _ in range(4)]
        self.assertEqual(sequence, [first.get_address(), last.get_address()] * 2)

    def test_least_connections_uses_current_counts_and_registration_order(self):
        first, second = server(7), server(2)
        table = ServerTable(filename=None, servers=[first, server(0, "DOWN"),
                                                    server(1, enabled="NO"), second],
                            policy_class=LeastConnections)
        choices = [table.select_server() for _ in range(3)]
        self.assertEqual(choices, [first.get_address(), second.get_address(), first.get_address()])
        table.release_server(second.get_address())
        self.assertEqual(table.select_server(), second.get_address())

    def test_policies_return_none_without_eligible_servers(self):
        for policy in (RoundRobin, LeastConnections):
            with self.subTest(policy=policy.__name__):
                table = ServerTable(filename=None, servers=[server(0, "DOWN"),
                                                            server(1, enabled="NO")],
                                    policy_class=policy)
                self.assertIsNone(table.select_server())
                self.assertEqual(table.snapshot()["num_total_connections"], 0)

    def test_reservations_and_releases_under_concurrency(self):
        for policy in (RoundRobin, LeastConnections):
            with self.subTest(policy=policy.__name__):
                table = ServerTable(filename=None, servers=[server(0), server(1)],
                                    policy_class=policy)
                start = threading.Barrier(8)

                def reserve(_):
                    start.wait(timeout=5)
                    return table.select_server()

                with ThreadPoolExecutor(max_workers=8) as executor:
                    addresses = list(executor.map(reserve, range(8)))
                    state = table.snapshot()
                    self.assertEqual(state["num_total_connections"], 8)
                    self.assertEqual([s["num_connections"] for s in state["servers"]], [4, 4])
                    list(executor.map(table.release_server, addresses))
                state = table.snapshot()
                self.assertEqual(state["num_total_connections"], 0)
                self.assertEqual([s["num_connections"] for s in state["servers"]], [0, 0])

    def test_json_is_read_without_reusing_saved_health_or_counts(self):
        data = {"num_total_connections": 8, "servers": [
            {"id": 0, "ip": "127.0.0.1", "port": 9001, "_enable": "YES",
             "status_server": "UP", "num_connections": 8}
        ]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "servers.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            table = ServerTable(path)
            self.assertEqual(table.snapshot()["num_total_connections"], 0)
            self.assertEqual(table.get_server(0).num_connections, 0)
            self.assertEqual(table.get_server(0).status_server, "DOWN")
            self.assertEqual(table.get_server(0)._enable, "YES")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), data)

    def test_rejects_duplicate_ids_and_addresses(self):
        for servers in ([server(0), Server(0, "127.0.0.1", 9002)],
                        [server(0), Server(1, "127.0.0.1", 9001)]):
            with self.subTest(servers=servers), self.assertRaises(ValueError):
                ServerTable(filename=None, servers=servers)
