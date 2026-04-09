"""Public-safe REST/SSE client for object-feed and event-feed."""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Callable, Dict, Iterator, List, Optional


@dataclass(slots=True)
class FeedRecord:
    id: int
    timestamp: str
    record_type: str
    payload: Dict[str, object]

    @classmethod
    def from_dict(cls, data: Dict[str, object]) -> "FeedRecord":
        return cls(
            id=int(data["id"]),
            timestamp=str(data["timestamp"]),
            record_type=str(data["type"]),
            payload=dict(data.get("payload", {})),
        )


@dataclass(slots=True)
class StreamFilter:
    limit: int = 20

    def to_query(self) -> str:
        return urllib.parse.urlencode({"limit": str(self.limit)})


class SSEClient:
    def __init__(self, url: str, last_event_id: Optional[int] = None):
        self.url = url
        self.last_event_id = last_event_id

    def _build_request(self) -> urllib.request.Request:
        request = urllib.request.Request(self.url)
        request.add_header("Accept", "text/event-stream")
        request.add_header("Cache-Control", "no-cache")
        if self.last_event_id is not None:
            request.add_header("Last-Event-ID", str(self.last_event_id))
        return request

    def events(self) -> Iterator[Dict[str, object]]:
        with urllib.request.urlopen(self._build_request(), timeout=15) as response:
            event: Dict[str, object] = {"data": ""}
            for raw_line in response:
                line = raw_line.decode("utf-8").rstrip("\r\n")
                if not line:
                    if event.get("data"):
                        event["data"] = str(event["data"]).rstrip("\n")
                        yield event
                    event = {"data": ""}
                    continue
                if ":" in line:
                    field, value = line.split(":", 1)
                    value = value.lstrip()
                else:
                    field, value = line, ""
                if field == "id":
                    event["id"] = value
                elif field == "event":
                    event["event"] = value
                elif field == "data":
                    event["data"] = str(event.get("data", "")) + value + "\n"


class FeedClient:
    def __init__(
        self,
        base_url: str,
        feed_type: str,
        filter: Optional[StreamFilter] = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.feed_type = feed_type
        self.filter = filter or StreamFilter()
        self._listeners: List[Callable[[FeedRecord, str], None]] = []
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._last_event_id: Optional[int] = None

    def add_listener(self, callback: Callable[[FeedRecord, str], None]) -> None:
        self._listeners.append(callback)

    def remove_listener(self, callback: Callable[[FeedRecord, str], None]) -> None:
        if callback in self._listeners:
            self._listeners.remove(callback)

    def fetch_history(self) -> List[FeedRecord]:
        query = self.filter.to_query()
        url = f"{self.base_url}/api/monitor/{self.feed_type}/history?{query}"
        try:
            with urllib.request.urlopen(url, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise ConnectionError(f"history request failed: {exc}") from exc
        records = [FeedRecord.from_dict(item) for item in data]
        if records:
            self._last_event_id = records[-1].id
        return records

    def start_stream(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_stream, daemon=True)
        self._thread.start()

    def stop_stream(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)

    def _build_stream_url(self) -> str:
        query = self.filter.to_query()
        return f"{self.base_url}/api/monitor/{self.feed_type}/stream?{query}"

    def _notify(self, record: FeedRecord, source: str) -> None:
        for listener in list(self._listeners):
            try:
                listener(record, source)
            except Exception:
                continue

    def _run_stream(self) -> None:
        while not self._stop_event.is_set():
            try:
                client = SSEClient(self._build_stream_url(), self._last_event_id)
                for event in client.events():
                    if self._stop_event.is_set():
                        break
                    raw_payload = event.get("data")
                    if not raw_payload:
                        continue
                    try:
                        record = FeedRecord.from_dict(json.loads(str(raw_payload)))
                    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                        continue
                    self._last_event_id = record.id
                    self._notify(record, str(event.get("event", self.feed_type)))
            except urllib.error.URLError:
                time.sleep(1.0)


def post_json(base_url: str, path: str, payload: Dict[str, object]) -> Dict[str, object]:
    encoded = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}{path}",
        data=encoded,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))
