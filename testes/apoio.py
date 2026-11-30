import socket
import threading
import time


def free_addresses(number):
    reservations = [socket.socket() for _ in range(number)]
    try:
        for reservation in reservations:
            reservation.bind(("127.0.0.1", 0))
        return [reservation.getsockname() for reservation in reservations]
    finally:
        for reservation in reservations:
            reservation.close()


def wait_until(predicate, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.01)
    raise AssertionError("Estado esperado não foi observado")


def start_service(test, service):
    errors = []

    def serve():
        try:
            service.serve_forever()
        except Exception as error:
            errors.append(error)

    thread = threading.Thread(target=serve)
    thread.start()

    def close():
        service.shutdown()
        thread.join(5)
        test.assertFalse(thread.is_alive())
        test.assertEqual(errors, [])

    test.addCleanup(close)
    return service
