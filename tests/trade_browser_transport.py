"""Serve the real responses of an authenticated disposable Trade fixture."""

from contextlib import contextmanager
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
from urllib.parse import urlsplit


@contextmanager
def trade_http(client, static, *, capture=True, browser_strategy=False, before_send=None):
    """Keep response bodies on HTTP, outside Playwright's protocol heap."""
    records = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def serve(self):
            path = urlsplit(self.path).path
            body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            headers = {key: value for key, value in self.headers.items()
                       if key.lower() in {"content-type", "x-csrf-token"}}
            if browser_strategy:
                strategy = SimpleCookie(self.headers.get("Cookie", "")).get("dtos_strategy")
                if strategy:
                    client.cookies.set("dtos_strategy", strategy.value)
            response = client.request(
                self.command, self.path, content=body, headers=headers, follow_redirects=False,
            )
            if response.status_code == 404 and path.startswith("/static/"):
                response = static.get(path)
            if self.command == "POST" and path.startswith("/api/trades/"):
                if capture:
                    records.append(dict(path=path, payload=json.loads(body),
                                        status=response.status_code, body=response.json()))
                if before_send is not None:
                    before_send(path)
            self.send_response(response.status_code)
            for key, value in response.headers.items():
                if key.lower() not in {"connection", "content-encoding", "content-length", "transfer-encoding"}:
                    self.send_header(key, value)
            self.send_header("Content-Length", str(len(response.content)))
            self.end_headers()
            try:
                self.wfile.write(response.content)
            except (BrokenPipeError, ConnectionResetError):
                pass

        do_GET = do_POST = serve

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", records
        finally:
            server.shutdown()
            worker.join()


def trade_page(browser, origin, width, height, *, timeout=10000):
    page = browser.new_page(viewport={"width": width, "height": height})
    page.set_default_timeout(timeout)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.route(lambda url: urlsplit(url).netloc != urlsplit(origin).netloc,
               lambda route: route.fulfill(status=200, body=""))
    return page, errors
