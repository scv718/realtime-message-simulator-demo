import json
import random
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse


HOST = "127.0.0.1"
PORT = 4011
STREAM_COUNT = 5

OBJECT_START_PATH = "/api/object-feed/start"
OBJECT_STOP_PATH = "/api/object-feed/stop"
EVENT_START_PATH = "/api/event-feed/start"
EVENT_STOP_PATH = "/api/event-feed/stop"
OBJECT_HISTORY_PATH = "/api/monitor/object-feed/history"
OBJECT_STREAM_PATH = "/api/monitor/object-feed/stream"
EVENT_HISTORY_PATH = "/api/monitor/event-feed/history"
EVENT_STREAM_PATH = "/api/monitor/event-feed/stream"
FRAME_INSPECT_PATH = "/api/frame/inspect"

STATE = {
    "object_running": False,
    "event_running": False,
    "object_sequence": 1000,
    "event_sequence": 5000,
}


def _timestamp() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _object_frame() -> dict[str, object]:
    STATE["object_sequence"] += 1
    sequence = STATE["object_sequence"]
    return {
        "id": sequence,
        "timestamp": _timestamp(),
        "type": "object-update",
        "payload": {
            "objectId": f"OBJ-{sequence}",
            "lat": round(37.30 + (sequence % 9) * 0.02, 6),
            "lon": round(127.00 + (sequence % 7) * 0.03, 6),
            "alt": 1000.0 + (sequence % 6) * 180.0,
            "speed": 200.0 + (sequence % 5) * 12.0,
            "heading": (sequence * 20) % 360,
            "status": "active" if STATE["object_running"] else "idle",
        },
    }


def _event_frame() -> dict[str, object]:
    STATE["event_sequence"] += 1
    sequence = STATE["event_sequence"]
    return {
        "id": sequence,
        "timestamp": _timestamp(),
        "type": "event-notification",
        "payload": {
            "eventId": f"EVT-{sequence}",
            "category": random.choice(["system-alert", "network", "scheduler"]),
            "severity": random.choice(["info", "warning"]),
            "summary": "Synthetic event emitted by the mock server",
            "active": STATE["event_running"],
        },
    }


def _history(feed_type: str, limit: int) -> list[dict[str, object]]:
    frames = []
    safe_limit = max(1, min(limit, 20))
    for _ in range(safe_limit):
        frames.append(_object_frame() if feed_type == "object-feed" else _event_frame())
    return frames


class MockHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        return

    def _send_json(self, payload: object, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, object]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        limit = int(query.get("limit", ["20"])[0])

        if parsed.path == OBJECT_HISTORY_PATH:
            self._send_json(_history("object-feed", limit))
            return

        if parsed.path == EVENT_HISTORY_PATH:
            self._send_json(_history("event-feed", limit))
            return

        if parsed.path == OBJECT_STREAM_PATH:
            self._send_stream("object-feed")
            return

        if parsed.path == EVENT_STREAM_PATH:
            self._send_stream("event-feed")
            return

        self._send_json({"error": "not found", "path": parsed.path}, status=404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        payload = self._read_json()

        if parsed.path == OBJECT_START_PATH:
            STATE["object_running"] = True
            self._send_json({"feedType": "object-feed", "running": True, "message": "Object feed started", "payload": payload})
            return

        if parsed.path == OBJECT_STOP_PATH:
            STATE["object_running"] = False
            self._send_json({"feedType": "object-feed", "running": False, "message": "Object feed stopped", "payload": payload})
            return

        if parsed.path == EVENT_START_PATH:
            STATE["event_running"] = True
            self._send_json({"feedType": "event-feed", "running": True, "message": "Event feed started", "payload": payload})
            return

        if parsed.path == EVENT_STOP_PATH:
            STATE["event_running"] = False
            self._send_json({"feedType": "event-feed", "running": False, "message": "Event feed stopped", "payload": payload})
            return

        if parsed.path == FRAME_INSPECT_PATH:
            frame_type = str(payload.get("frameType", "object-feed"))
            frame = _event_frame() if frame_type == "event-feed" else _object_frame()
            self._send_json(frame)
            return

        self._send_json({"error": "not found", "path": parsed.path}, status=404)

    def _send_stream(self, feed_type: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        try:
            for _ in range(STREAM_COUNT):
                frame = _object_frame() if feed_type == "object-feed" else _event_frame()
                self.wfile.write(f"event: {feed_type}\n".encode("utf-8"))
                self.wfile.write(f"id: {frame['id']}\n".encode("utf-8"))
                self.wfile.write(f"data: {json.dumps(frame, ensure_ascii=False)}\n\n".encode("utf-8"))
                self.wfile.flush()
                time.sleep(0.8)
        except BrokenPipeError:
            return


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), MockHandler)
    print(f"mock server listening on http://{HOST}:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
