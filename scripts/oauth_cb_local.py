"""Servidor local que recebe o redirect do OAuth e guarda o 'code' e o 'state'."""
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

PORTA = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
DESTINO = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(__file__), "..", "data", "_oauth_code.txt")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        partes = urlparse(self.path)
        qs = parse_qs(partes.query)
        if partes.path.startswith("/cb"):
            code = (qs.get("code") or [""])[0]
            state = (qs.get("state") or [""])[0]
            erro = (qs.get("error_description") or qs.get("error") or [""])[0]
            with open(DESTINO, "w", encoding="utf-8") as f:
                f.write("code=" + code + "\nstate=" + state + "\nerror=" + erro + "\n")
            corpo = ("<h2>Recebido</h2><p>code: " + (code[:20] + "..." if code else "(vazio)") +
                     "</p><p>error: " + (erro or "-") + "</p>").encode("utf-8")
        else:
            corpo = b"<h2>ok</h2>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, fmt, *args):
        print("cb:", fmt % args, flush=True)


if __name__ == "__main__":
    print("servidor de callback em http://localhost:%d/cb -> %s" % (PORTA, DESTINO), flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORTA), Handler).serve_forever()
