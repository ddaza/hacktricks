#!/usr/bin/env python3
"""Serve markdown files from the repo, rendered in the browser.

Usage: python scripts/view-md.py <relative/path/to/file.md> [port]

- Any /path/to/file.md URL renders as HTML; internal links between .md files
  are navigable, images and relative paths resolve natively (no <base> tricks)
- ?raw=1 returns the raw markdown (used by the viewer's live-reload poller)
- Everything else (images, etc.) is served as static files from the repo root
- Polls the file every 1.5s and re-renders on change
- Auto-opens the browser at the requested file's URL
"""

import http.server
import os
import socketserver
import sys
import threading
import urllib.parse
import webbrowser

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PORT = 8419

PAGE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>__TITLE__</title>
<script src="/__marked.js"></script>
<style>
  body { max-width: 900px; margin: 2rem auto; padding: 0 1rem;
         font: 16px/1.6 -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif;
         color: #1f2328; background: #fff; }
  img { max-width: 100%; }
  pre, code { background: #f6f8fa; border-radius: 6px;
              font-family: Consolas, 'Courier New', monospace; }
  pre { padding: 1rem; overflow-x: auto; }
  code { padding: .15em .35em; }
  pre code { padding: 0; }
  table { border-collapse: collapse; }
  th, td { border: 1px solid #d1d9e0; padding: .4rem .8rem; }
  a { color: #0969da; }
  blockquote { border-left: 4px solid #d1d9e0; margin: 0; padding: 0 1rem; color: #59636e; }
</style>
</head>
<body>
<div id="content"></div>
<script>
  let last = null;
  async function refresh() {
    try {
      const r = await fetch(location.pathname + '?raw=1', { cache: 'no-store' });
      const text = await r.text();
      if (text !== last) {
        const hadHash = last === null && location.hash;
        last = text;
        document.getElementById('content').innerHTML = marked.parse(text);
        if (hadHash) {
          const el = document.getElementById(
            decodeURIComponent(location.hash.slice(1)).toLowerCase());
          if (el) el.scrollIntoView();
        }
      }
    } catch (e) { /* file temporarily unreadable */ }
  }
  refresh();
  setInterval(refresh, 1500);
</script>
</body>
</html>
"""


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        # Serve static files (images etc.) relative to the repo root
        super().__init__(*args, directory=REPO_ROOT, **kwargs)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)
        query = urllib.parse.parse_qs(parsed.query)

        if path == "/__marked.js":
            with open(os.path.join(SCRIPTS_DIR, "marked.min.js"), "rb") as f:
                self._send(200, f.read(), "application/javascript")
            return

        fs_path = os.path.normpath(os.path.join(REPO_ROOT, path.lstrip("/")))
        # Stay inside the repo root
        if not fs_path.startswith(REPO_ROOT):
            self._send(403, b"", "text/plain")
            return

        if path.endswith(".md") and os.path.isfile(fs_path):
            if "raw" in query:
                with open(fs_path, "rb") as f:
                    self._send(200, f.read(), "text/plain; charset=utf-8")
            else:
                title = os.path.splitext(os.path.basename(path))[0]
                self._send(
                    200,
                    PAGE.replace("__TITLE__", title).encode("utf-8"),
                    "text/html; charset=utf-8",
                )
            return

        # Directories and static files: default behavior (listing / download)
        super().do_GET()

    def _send(self, code, body, content_type):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass  # keep the terminal quiet


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    md_rel = sys.argv[1].replace("\\", "/").lstrip("/")
    md_path = os.path.join(REPO_ROOT, md_rel)
    if not os.path.isfile(md_path):
        print(f"File not found: {md_path}")
        sys.exit(1)

    port = int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_PORT

    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", port), Handler) as httpd:
        url = f"http://localhost:{port}/{urllib.parse.quote(md_rel)}"
        print(f"Serving repo root at http://localhost:{port}/")
        print(f"-> {url}  (Ctrl+C to stop)")
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
