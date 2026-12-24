"""Run the existing HTTP application through a WSGI host such as Passenger."""
import io
import sys
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote_from_bytes

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import Handler
from seed import seed

seed()


class MemoryConnection:
    def __init__(self, request):
        self.request = request
        self.response = io.BytesIO()

    def makefile(self, mode, *args):
        return io.BytesIO(self.request)

    def sendall(self, data):
        self.response.write(data)


def application(environ, start_response):
    path = quote_from_bytes(environ.get("PATH_INFO", "/").encode("latin-1"), safe="/")
    query = environ.get("QUERY_STRING", "")
    target = path + ("?" + query if query else "")
    headers = []
    for key, value in environ.items():
        if key.startswith("HTTP_") and key != "HTTP_CONNECTION":
            headers.append((key[5:].replace("_", "-"), value))
    for key in ("CONTENT_TYPE", "CONTENT_LENGTH"):
        if environ.get(key):
            headers.append((key.replace("_", "-"), environ[key]))
    headers.append(("Connection", "close"))
    length = int(environ.get("CONTENT_LENGTH") or 0)
    body = environ["wsgi.input"].read(length) if length else b""
    head = f'{environ.get("REQUEST_METHOD", "GET")} {target} HTTP/1.1\r\n'
    head += "".join(f"{key}: {value}\r\n" for key, value in headers) + "\r\n"
    connection = MemoryConnection(head.encode("latin-1") + body)
    address = (environ.get("REMOTE_ADDR", "127.0.0.1"), 0)
    server = SimpleNamespace(server_name=environ.get("SERVER_NAME", "localhost"),
                             server_port=int(environ.get("SERVER_PORT") or 80))
    Handler(connection, address, server)
    response_head, separator, response_body = connection.response.getvalue().partition(b"\r\n\r\n")
    if not separator:
        raise RuntimeError("The application did not return an HTTP response.")
    lines = response_head.decode("latin-1").split("\r\n")
    status = lines[0].split(" ", 1)[1]
    response_headers = [tuple(line.split(":", 1)) for line in lines[1:] if ":" in line]
    start_response(status, [(key, value.strip()) for key, value in response_headers])
    return [response_body]
