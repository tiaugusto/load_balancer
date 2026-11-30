# Alterações pelo menu, recarga do JSON e execução pelo terminal.

import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from apoio import free_addresses, start_service, wait_until
from load_balance import LoadBalancer
from management.monitoramento import Monitor
from menu import respostas
from servers.Table import ServerTable


class MenuTests(unittest.TestCase):
    def configuration(self, address=None):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "servers.json"
        ip, port = address if address is not None else free_addresses(1)[0]
        record = {"id": 0, "ip": ip, "port": port, "_enable": "YES"}
        path.write_text(json.dumps({"servers": [record]}), encoding="utf-8")
        return path, record

    def start_system(self, path):
        table = ServerTable(path)
        monitor = Monitor(table, interval=0.05, restart_delay=0.2)
        self.addCleanup(monitor.stop)
        monitor.start()
        lb = start_service(self, LoadBalancer(("127.0.0.1", 0), table.select_server,
                                              table.release_server))
        return table, monitor, lb

    def test_menu_reload_preserves_active_connection_and_exposes_new_server(self):
        path, record = self.configuration()
        table, monitor, lb = self.start_system(path)
        with socket.create_connection(lb.address, timeout=5) as client:
            with client.makefile("rb") as response:
                client.sendall(b"antes\n")
                self.assertEqual(response.readline(), b"OK server=0\n")
                pid = monitor.get_processes()[0]
                ip, port = free_addresses(1)[0]
                extra = {"id": 1, "ip": ip, "port": port, "_enable": "YES"}
                record["_enable"] = "NO"
                path.write_text(json.dumps({"servers": [record, extra]}), encoding="utf-8")
                with redirect_stdout(StringIO()) as output:
                    respostas("6", table, monitor, lambda _: "3")
                self.assertIn("Cadastro recarregado", output.getvalue())
                self.assertEqual(monitor.get_processes()[0], pid)
                self.assertEqual(table.snapshot()["num_total_connections"], 1)
                client.sendall(b"depois\n")
                self.assertEqual(response.readline(), b"OK server=0\n")
                with socket.create_connection(lb.address, timeout=5) as incoming:
                    with incoming.makefile("rb") as new_response:
                        incoming.sendall(b"novo\n")
                        self.assertEqual(new_response.readline(), b"OK server=1\n")
        wait_until(lambda: table.snapshot()["num_total_connections"] == 0)

    def test_reload_rejects_invalid_json_and_changes_to_in_use_server(self):
        path, record = self.configuration()
        table, monitor, lb = self.start_system(path)
        with socket.create_connection(lb.address, timeout=5) as client:
            with client.makefile("rb") as response:
                client.sendall(b"ativo\n")
                self.assertEqual(response.readline(), b"OK server=0\n")
                state = table.snapshot()
                _, new_port = free_addresses(1)[0]
                for data in ("{", '{"servers": []}',
                             json.dumps({"servers": [dict(record, port=new_port)]})):
                    path.write_text(data, encoding="utf-8")
                    with self.assertRaises(ValueError):
                        monitor.execute("reload")
                    self.assertEqual(table.snapshot(), state)
                client.sendall(b"continua\n")
                self.assertEqual(response.readline(), b"OK server=0\n")

    def test_menu_adds_enables_stops_and_deletes_a_server(self):
        path, _ = self.configuration()
        table, monitor, lb = self.start_system(path)
        ip, port = free_addresses(1)[0]

        def choose(option, *answers):
            entries = iter(answers)
            with redirect_stdout(StringIO()) as output:
                respostas(option, table, monitor, lambda _: next(entries))
            self.assertNotIn("Operação recusada", output.getvalue())

        choose("4", "1", ip, str(port))
        self.assertEqual(table.get_server(1)._enable, "NO")
        choose("3", "1", "1")
        choose("2", "1", "1")
        choose("2", "2", "0")
        wait_until(lambda: table.get_server(1).status_server == "UP")
        with socket.create_connection(lb.address, timeout=5) as client:
            with client.makefile("rb") as response:
                client.sendall(b"novo\n")
                self.assertEqual(response.readline(), b"OK server=1\n")
                with self.assertRaises(ValueError):
                    monitor.execute("stop", 1)
        wait_until(lambda: table.snapshot()["num_total_connections"] == 0)
        choose("3", "2", "1")
        choose("4", "2", "1")
        self.assertEqual([s["id"] for s in json.loads(path.read_text())["servers"]], [0])
        self.assertEqual(set(monitor.get_processes()), {0})

    def test_menu_and_clients_run_and_exit_from_the_terminal(self):
        server_address, (ip, port) = free_addresses(2)
        path, _ = self.configuration(server_address)
        folder = Path(__file__).resolve().parents[1]
        command = [sys.executable, str(folder / "menu.py"), "--servers-file", path.name,
                   "--port", str(port), "--policy", "least-connections"]
        with subprocess.Popen(command, cwd=path.parent, text=True, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as system:
            try:
                log = path.parent / "logs/Load_balance.log"
                wait_until(lambda: system.poll() is not None or (
                    log.exists() and "LB ouvindo" in log.read_text(encoding="utf-8")
                ), timeout=8)
                if system.poll() is not None:
                    _, stderr = system.communicate()
                    self.fail(stderr)
                load = subprocess.run([sys.executable, str(folder / "clients.py"),
                                       "--port", str(port), "-M", "3", "-K", "0.2"], cwd=path.parent,
                                      text=True, capture_output=True, timeout=5)
                self.assertEqual(load.returncode, 0, load.stderr)
                self.assertEqual(json.loads(load.stdout)["successful"], 3)
                with socket.create_connection((ip, port), timeout=5) as client:
                    with client.makefile("rb") as response:
                        client.sendall(b"ativo\n")
                        self.assertEqual(response.readline(), b"OK server=0\n")
                        stdout, stderr = system.communicate("7\n", timeout=8)
                        self.assertEqual(response.read(), b"")
                self.assertEqual(system.returncode, 0, stderr)
                self.assertIn("--- Load Balancer ---", stdout)
                self.assertEqual(re.findall(r"^(\d+) - ", stdout, re.MULTILINE),
                                 ["1", "2", "3", "4", "5", "6", "7"])
                pids = re.findall(r"PID=(\d+)", stderr)
                self.assertTrue(pids)
                for pid in pids:
                    with self.assertRaises(ProcessLookupError):
                        os.kill(int(pid), 0)
            finally:
                if system.poll() is None:
                    system.terminate()
                    try:
                        system.communicate(timeout=8)
                    except subprocess.TimeoutExpired:
                        system.kill()
                        system.communicate(timeout=5)
