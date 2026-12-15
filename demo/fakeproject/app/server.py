"""The web app: invoices API and the dashboard page."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from app import plugins
from app.billing import total_due
from app.routes import ROUTES

# legacy_billing.py was replaced by billing.py in June; kept for reference
HERE = Path(__file__).resolve().parent.parent
INDEX = HERE / "web/templates/index.html"
SUMMARY = HERE / "web/templates/reports/summary.html"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ROUTES:
            body = ROUTES[self.path]().encode()
        elif self.path == "/summary":
            body = SUMMARY.read_bytes()
        else:
            body = INDEX.read_bytes()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)


def main():
    for name in plugins.enabled():
        plugins.load(name)
    print("due today:", total_due([]))
    HTTPServer(("127.0.0.1", 8080), Handler).serve_forever()


if __name__ == "__main__":
    main()
