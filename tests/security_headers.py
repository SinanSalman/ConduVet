"""Run against a built frontend with BASE_URL=http://localhost python3 tests/security_headers.py."""
import os
import re
import unittest
from http.client import HTTPConnection, HTTPSConnection
from urllib.parse import urlsplit

CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; "
       "img-src 'self' data:; font-src 'self' data:; connect-src 'self'; "
       "object-src 'none'; base-uri 'self'; frame-ancestors 'self'; form-action 'self'")
PERMISSIONS = "camera=(), microphone=(), geolocation=()"


class BrowserPolicies(unittest.TestCase):
    def get(self, path):
        origin = urlsplit(os.environ.get("BASE_URL", "http://localhost"))
        client = {"http": HTTPConnection, "https": HTTPSConnection}[origin.scheme]
        conn = client(origin.hostname, origin.port, timeout=10)
        try:
            conn.request("GET", path)
            response = conn.getresponse()
            return response.status, response.headers, response.read()
        finally:
            conn.close()

    def test_response_policies(self):
        mode = os.environ.get("CSP_MODE", "enforce")
        self.assertIn(mode, ("report", "enforce"))
        active = "Content-Security-Policy"
        inactive = active + "-Report-Only"
        if mode == "report":
            active, inactive = inactive, active
        html = self.get("/")[2].decode()
        assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', html)
        cases = [(path, 200, "text/html") for path in
                 ("/", "/login", "/admin/login", "/spa-fallback-check")]
        cases.extend([("/api/admin/status", 200, "application/json"),
                      ("/api/missing-policy-test", 404, "application/json")])
        for extension, mime in [(".js", "application/javascript"), (".css", "text/css")]:
            paths = [path for path in assets if path.endswith(extension)]
            self.assertTrue(paths, f"No {extension} bundle found")
            cases.extend((path, 200, mime) for path in paths)
        for path, status, mime in cases:
            with self.subTest(path=path):
                actual, headers, _ = self.get(path)
                self.assertEqual(actual, status)
                self.assertEqual(headers.get_content_type(), mime)
                self.assertEqual(headers.get_all(active, []), [CSP])
                self.assertEqual(headers.get_all(inactive, []), [])
                self.assertEqual(headers.get_all("Permissions-Policy", []), [PERMISSIONS])


if __name__ == "__main__":
    unittest.main()
