"""Local CORS & MIME-type-aware static server for desktop and mobile font testing."""

from __future__ import annotations

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import socket


class _CorsFontHandler(SimpleHTTPRequestHandler):
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".woff2": "font/woff2",
        ".woff": "font/woff",
        ".ttf": "font/ttf",
        ".otf": "font/otf",
        ".css": "text/css; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".html": "text/html; charset=utf-8",
    }

    def end_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.end_headers()


def detect_lan_ip() -> str:
    """Return best-effort local LAN IPv4 address for mobile testing on Wi-Fi."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return str(sock.getsockname()[0])
    except OSError:
        return "127.0.0.1"


def serve_kit(directory: str | Path = "dist", *, host: str = "0.0.0.0", port: int = 8765) -> None:
    """Serve a built Web Font Kit directory with CORS and proper font MIME headers."""
    root = Path(directory).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Directory does not exist: {root}")

    handler = partial(_CorsFontHandler, directory=str(root))
    server = ThreadingHTTPServer((host, port), handler)
    lan_ip = detect_lan_ip()
    print(f"Serving Web Font Kit from: {root}")
    print(f"  Desktop: http://localhost:{port}/")
    print(f"  Mobile : http://{lan_ip}:{port}/  (same Wi-Fi network)")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()
