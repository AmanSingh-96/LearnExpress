"""A pretend AI provider: a tiny web server that speaks the OpenAI chat format.

The app cannot tell the difference, so the tests cover the real path: HTTP, JSON, audio, errors.
Set server.answer to a function that gets the request as a dictionary and returns the reply text
(or an HTTP status number to fail with).
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class FakeLLM:
    def __init__(self):
        fake = self
        self.requests = []
        self.answer = lambda request: "{}"

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                fake.requests.append(request)
                result = fake.answer(request)
                failed = isinstance(result, int)
                body = json.dumps({"error": {"message": "pretend problem"}} if failed else
                                  {"choices": [{"message": {"role": "assistant", "content": result}}]}).encode()
                self.send_response(result if failed else 200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_):
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_port}/v1/"
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def close(self):
        self._server.shutdown()
        self._server.server_close()


def is_audio(request):
    return isinstance(request["messages"][-1]["content"], list)
