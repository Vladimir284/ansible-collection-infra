"""Fake Cloudflare DNS API for tests: puts TXT records into pebble-challtestsrv."""
import json
import re
import sys
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

PORT, CHALLTESTSRV, TOKEN, ZONE = int(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
RECORDS = {}


def challtestsrv(path, data):
    urllib.request.urlopen(f"{CHALLTESTSRV}/{path}", json.dumps(data).encode()).read()


class Handler(BaseHTTPRequestHandler):
    def reply(self, result, status=200):
        ok = status == 200
        errors = [] if ok else [{"code": 9109, "message": "Invalid access token"}]
        body = json.dumps({"success": ok, "errors": errors, "messages": [], "result": result}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def handle_api(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            return self.reply(None, 403)
        url = urlparse(self.path)
        query = parse_qs(url.query)
        if re.search(r"/zones/?$", url.path):
            return self.reply([{"id": "zone1", "name": ZONE}] if query.get("name") == [ZONE] else [])
        if self.command == "POST":
            record = json.loads(body)
            record_id = f"rec{len(RECORDS) + 1}"
            RECORDS[record_id] = record
            challtestsrv("set-txt", {"host": record["name"] + ".", "value": record["content"].strip('"')})
            return self.reply({"id": record_id, **record})
        if self.command == "DELETE":
            return self.reply({"id": url.path.rsplit("/", 1)[1]})
        content = query.get("content", [""])[0].strip('"')
        return self.reply([{"id": i, **r} for i, r in RECORDS.items() if r["content"].strip('"') == content])

    do_GET = do_POST = do_DELETE = handle_api


HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
