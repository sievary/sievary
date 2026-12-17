"""Serve the built site over loopback with a manual browser QA control."""

import argparse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import urlsplit


PREFIX = "/__sievary_qa__/"
SCRIPTS = b'<script src="/__sievary_qa__/axe.js"></script><script src="/__sievary_qa__/audit.js"></script>'


def handler(root, axe, results):
    class SiteQA(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=root, **kwargs)

        def send_bytes(self, body, media_type):
            self.send_response(200)
            self.send_header("Content-Type", media_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            route = urlsplit(self.path).path
            if route == PREFIX + "axe.js":
                return self.send_bytes(axe, "application/javascript")
            if route == PREFIX + "audit.js":
                return self.send_bytes(Path(__file__).with_name("audit.js").read_bytes(), "application/javascript")
            if not route.startswith("/sievary/"):
                return self.send_error(404)
            self.path = self.path.removeprefix("/sievary")
            page = Path(self.translate_path(self.path))
            if page.is_dir() and route.endswith("/"):
                page /= "index.html"
            if page.is_file() and page.suffix == ".html":
                content = page.read_bytes().replace(b"</body>", SCRIPTS + b"</body>", 1)
                return self.send_bytes(content, "text/html; charset=utf-8")
            return super().do_GET()

        def do_POST(self):
            if self.path != PREFIX + "results":
                return self.send_error(404)
            try:
                length = int(self.headers.get("Content-Length", ""))
                if not 0 < length <= 1024 * 1024:
                    raise ValueError("Invalid report length")
                report = json.loads(self.rfile.read(length))
                if not isinstance(report, dict):
                    raise ValueError("Expected a report object")
                with results.open("a", encoding="utf-8") as output:
                    output.write(json.dumps(report, ensure_ascii=True, allow_nan=False) + "\n")
            except (OSError, ValueError) as error:
                return self.send_error(400, str(error))
            self.send_response(204)
            self.end_headers()

    return SiteQA


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path)
    parser.add_argument("axe", type=Path)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    if not (args.dist / "index.html").is_file():
        parser.error("Build the site before opening the QA preview.")
    site = handler(args.dist.resolve(), args.axe.read_bytes(), args.results)
    with ThreadingHTTPServer(("127.0.0.1", 0), site) as server:
        print(f"Open http://127.0.0.1:{server.server_port}/sievary/ to run axe in a regular browser.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
