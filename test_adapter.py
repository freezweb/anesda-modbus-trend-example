import json
import socket
import struct
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from pathlib import Path

import adapter


def config():
    return dict(host='127.0.0.1', port=502, unit_id=1, function=4, address=100,
                scale_factor=0.1, signal_unit='mm/s', poll_interval_s=0.1,
                samples=3, jitter_fraction=0.2, timeout_s=2,
                asset_id='P-101', measurement_point_id='motor_de_h', output_directory='signals')


class Clock:
    def __init__(self): self.t = 0.0
    def now(self): return self.t
    def sleep(self, seconds): self.t += seconds


class AdapterTests(unittest.TestCase):
    def simulator(self, responses):
        client, server = socket.socketpair()
        client.settimeout(2); server.settimeout(2)
        requests = []
        def serve():
            with server:
                for response in responses:
                    try:
                        header = adapter.read_exact(server, 7)
                    except (OSError, TimeoutError):
                        return
                    tid, proto, length, unit = struct.unpack('>HHHB', header)
                    pdu = adapter.read_exact(server, length - 1)
                    requests.append((tid, proto, unit, pdu))
                    if response is None: return
                    function, value = response
                    body = struct.pack('>BBh', function, 2, value)
                    server.sendall(struct.pack('>HHHB', tid, 0, len(body)+1, unit) + body)
        thread = threading.Thread(target=serve, daemon=True); thread.start()
        return client, thread, requests

    def test_capture_and_atomic_pair(self):
        c = adapter.validate(config()); clock = Clock()
        sock, thread, requests = self.simulator([(4, 12), (4, -3), (4, 21)])
        with sock:
            values, metadata = adapter.capture(c, sock, clock.now, clock.sleep,
                lambda: datetime(2026, 12, 27, tzinfo=timezone.utc))
        thread.join(2)
        self.assertEqual(len(requests), 3)
        self.assertTrue(all(r[3] == struct.pack('>BHH', 4, 100, 1) for r in requests))
        self.assertEqual(values, [1.2000000000000002, -0.30000000000000004, 2.1])
        self.assertAlmostEqual(metadata['sampling_rate'], 10)
        with tempfile.TemporaryDirectory() as td:
            path = adapter.publish(td, values, metadata)
            self.assertTrue(path.is_file())
            self.assertEqual(len(path.read_text().splitlines()), 3)
            self.assertEqual(json.loads(path.with_name(path.stem+'_metadata.json').read_text()), metadata)
            self.assertEqual(len(list(Path(td).iterdir())), 1)

    def test_disconnect_discards_window(self):
        sock, thread, _ = self.simulator([(4, 12), None])
        clock = Clock()
        with sock, self.assertRaises(OSError):
            adapter.capture(config(), sock, clock.now, clock.sleep)
        thread.join(2)

    def test_wrong_function_rejected(self):
        sock, thread, _ = self.simulator([(3, 12)])
        with sock, self.assertRaises(ValueError):
            adapter.read_register(sock, 0, 1, 4, 100)
        thread.join(2)

    def test_write_functions_rejected_before_io(self):
        with self.assertRaises(ValueError): adapter.read_register(None, 0, 1, 6, 100)

    def test_tcp_loopback_read(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind(('127.0.0.1', 0)); listener.listen(1); listener.settimeout(3)
            received = []
            def serve():
                with listener.accept()[0] as peer:
                    peer.settimeout(3)
                    tid, proto, length, unit = struct.unpack('>HHHB', adapter.read_exact(peer, 7))
                    received.append(adapter.read_exact(peer, length - 1))
                    peer.sendall(struct.pack('>HHHBBBh', tid, proto, 5, unit, 3, 2, -42))
            thread = threading.Thread(target=serve, daemon=True); thread.start()
            with socket.create_connection(listener.getsockname(), timeout=3) as client:
                self.assertEqual(adapter.read_register(client, 12, 1, 3, 42), -42)
            thread.join(3)
            self.assertEqual(received, [struct.pack('>BHH', 3, 42, 1)])

    def test_invalid_configuration(self):
        for key, value in [('function', 6), ('address', -1), ('samples', 2),
                           ('scale_factor', float('nan')), ('asset_id', '../x'),
                           ('measurement_point_id', 'CON'), ('unit_id', 0),
                           ('poll_interval_s', True), ('signal_unit', 'unknown')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                adapter.validate(dict(config(), **{key: value}))

    def test_excess_jitter_rejected(self):
        sock, thread, _ = self.simulator([(4, 1), (4, 2), (4, 3)])
        clock = Clock()
        with sock, self.assertRaises(ValueError):
            adapter.capture(config(), sock, clock.now, lambda s: clock.sleep(s * 2))
        thread.join(2)


if __name__ == '__main__': unittest.main()
