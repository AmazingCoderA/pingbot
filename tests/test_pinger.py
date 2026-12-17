import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pinger import (
    TargetResult,
    format_added,
    format_report,
    measure_target,
    normalize_target,
)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802 - http.server API
        self.send_response(204)
        self.end_headers()

    def log_message(self, *_args):
        pass


class PingerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.server.daemon_threads = True
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}/"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_normalize_without_dns(self):
        self.assertEqual(normalize_target("example.com", check_dns=False), "https://example.com/")
        self.assertEqual(
            normalize_target("https://example.com:443/path?q=1#frag", check_dns=False),
            "https://example.com:443/path?q=1",
        )

    def test_rejects_unsafe_targets(self):
        for raw in (
            "http://127.0.0.1/",
            "http://localhost/",
            "https://10.0.0.1/",
            "https://169.254.169.254/",
            "https://example.com:22/",
            "ftp://example.com/",
            "https://user:pass@example.com/",
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                normalize_target(raw)

    def test_measure_local_server(self):
        result = measure_target(self.url, probes=2, timeout=2)
        self.assertEqual(result.ok, 2)
        self.assertEqual(result.status, "good")
        self.assertIsNotNone(result.median)
        self.assertEqual(len(result.samples), 2)
        self.assertEqual(result.loss, 0)

    def test_two_failures_short_circuit(self):
        result = measure_target("http://127.0.0.1:9/", probes=5, timeout=0.5)
        self.assertEqual(result.ok, 0)
        self.assertEqual(result.status, "down")
        self.assertLessEqual(len(result.samples), 2)
        self.assertIn(result.reason, {"network", "timeout", "error", "tls"})

    def test_report_and_added_text(self):
        result = measure_target(self.url, probes=1, timeout=2)
        report = format_report([result])
        self.assertIn("1/1 online", report)
        self.assertIn("HTTP round-trip from the bot host", report)
        self.assertIn("Google", format_added(
            TargetResult("https://google.com/", "Google", [12.0], 12.0, 12.0, 12.0, 0.0, 0.0, 1, "good")
        ))


if __name__ == "__main__":
    unittest.main()
