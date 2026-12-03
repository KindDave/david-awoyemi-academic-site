"""Local preview server that resolves clean URLs the way GitHub Pages does.

The site links to pages without the .html extension (/about, /portfolio).
GitHub Pages serves about.html for /about automatically; Python's stock
http.server does not, so use this instead when previewing locally:

    python scripts/serve.py          # http://127.0.0.1:8766/
    python scripts/serve.py 8080     # another port
"""
from __future__ import annotations

import os
import re
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PORT = 8766


class CleanURLHandler(SimpleHTTPRequestHandler):
    """Serve path.html for an extensionless path when that file exists."""

    def translate_path(self, path: str) -> str:
        full = super().translate_path(path)
        bare = path.split("?", 1)[0].split("#", 1)[0]
        if not os.path.exists(full) and not bare.endswith("/") and not os.path.splitext(bare)[1]:
            candidate = full + ".html"
            if os.path.isfile(candidate):
                return candidate
        return full

    def send_head(self):
        """Honour single byte-range requests, as GitHub Pages does. Browsers need this to
        seek inside audio and video; without it a seek restarts the file from zero."""
        header = self.headers.get("Range", "")
        match = re.fullmatch(r"bytes=(\d*)-(\d*)", header.strip())
        path = self.translate_path(self.path)
        if not match or not os.path.isfile(path) or not (match.group(1) or match.group(2)):
            return super().send_head()
        size = os.path.getsize(path)
        if match.group(1):
            start = int(match.group(1))
            end = min(int(match.group(2)), size - 1) if match.group(2) else size - 1
        else:                                   # "bytes=-N": the last N bytes
            start, end = max(0, size - int(match.group(2))), size - 1
        if start >= size or start > end:
            self.send_error(416, "Requested Range Not Satisfiable")
            return None
        handle = open(path, "rb")
        handle.seek(start)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Last-Modified", self.date_time_string(os.path.getmtime(path)))
        self.end_headers()
        self._remaining = end - start + 1
        return handle

    def copyfile(self, source, outputfile) -> None:
        remaining = getattr(self, "_remaining", None)
        if remaining is None:
            super().copyfile(source, outputfile)
            return
        self._remaining = None
        while remaining > 0:
            chunk = source.read(min(64 * 1024, remaining))
            if not chunk:
                break
            outputfile.write(chunk)
            remaining -= len(chunk)

    def end_headers(self) -> None:
        # Always revalidate so edits show up on the next reload.
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Accept-Ranges", "bytes")
        super().end_headers()


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PORT
    handler = partial(CleanURLHandler, directory=str(ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    print(f"Serving {ROOT.name} at http://127.0.0.1:{port}/  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
