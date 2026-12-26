import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
import server


class TestCollector(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            server.DB = folder + "/test.db"
            key = "a" * 32
            with server.create("127.0.0.1", 0, key) as app:
                threading.Thread(target=app.serve_forever, daemon=True).start()
                try:
                    def call(data=None, auth=True):
                        conn = HTTPConnection(*app.server_address, timeout=3)
                        conn.request("POST" if data else "GET", "/api/readings",
                                     json.dumps(data) if data else None,
                                     {"Authorization": "Bearer " + key} if auth else {})
                        response = conn.getresponse()
                        return response.status, json.loads(response.read())
                    self.assertEqual(call(auth=False)[0], 401)
                    for bad in [True, "23", None, float("nan")]:
                        self.assertEqual(call({"device":"a","metrics":{"temp":bad}})[0], 400)
                    self.assertEqual(call({"device":"a","metrics":{"temp":23}})[0], 201)
                    self.assertEqual(call()[1][0]["metrics"]["temp"], 23)
                finally:
                    app.shutdown()
