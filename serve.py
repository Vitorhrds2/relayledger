"""Read-only loopback demo. Accepts synthetic event names only."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from agent import replay

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get("Host")!="127.0.0.1:%d"%self.server.server_port:
            return self.send_error(403)
        u=urlsplit(self.path)
        if u.path=="/" and not u.query:
            data=Path(__file__).with_name("index.html").read_bytes()
            mime="text/html"
        elif u.path=="/decision" and len(u.query)<500:
            try:
                params=parse_qs(u.query,strict_parsing=True,max_num_fields=30)
                if set(params)-{"step"}:raise ValueError
                data=json.dumps(replay(params.get("step",[]))).encode()
            except ValueError:
                return self.send_error(400)
            mime="application/json"
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)
    def log_message(self,*args):pass

if __name__=="__main__":
    with HTTPServer(("127.0.0.1",8765),Handler) as server:
        print("Open http://127.0.0.1:8765/ · Ctrl-C to stop",flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
