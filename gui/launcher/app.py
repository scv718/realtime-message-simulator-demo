"""Minimal tkinter launcher for the public-safe simulator demo."""

from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText
from typing import Dict, List, Optional

from client import FeedClient, FeedRecord, StreamFilter, post_json


DEFAULT_SERVER_URL = "http://127.0.0.1:4010"
DEFAULT_MOCK_URL = "http://127.0.0.1:4011"
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
SERVER_DIR = REPO_ROOT / "server"
MOCK_SERVER_PATH = REPO_ROOT / "mock-server" / "server.py"


class ProcessController:
    def __init__(self, name: str, command: List[str], cwd: Path):
        self.name = name
        self.command = command
        self.cwd = cwd
        self.process: Optional[subprocess.Popen[str]] = None
        self._reader_thread: Optional[threading.Thread] = None

    def start(self, output_queue: "queue.Queue[tuple[str, str]]") -> bool:
        if self.is_running():
            output_queue.put(("system", f"[{self.name}] already running"))
            return False

        env = os.environ.copy()
        if self.name == "server":
            env.setdefault("GRADLE_USER_HOME", str(Path("/tmp/gradle-home")))

        self.process = subprocess.Popen(
            self.command,
            cwd=str(self.cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=env,
        )
        output_queue.put(("status", f"{self.name}:starting"))
        output_queue.put(("system", f"[{self.name}] started: {' '.join(self.command)}"))
        self._reader_thread = threading.Thread(
            target=self._read_output,
            args=(output_queue,),
            daemon=True,
        )
        self._reader_thread.start()
        return True

    def stop(self, output_queue: "queue.Queue[tuple[str, str]]") -> bool:
        if not self.is_running():
            output_queue.put(("system", f"[{self.name}] not running"))
            return False
        assert self.process is not None
        self.process.terminate()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=2)
        output_queue.put(("status", f"{self.name}:stopped"))
        output_queue.put(("system", f"[{self.name}] stopped"))
        self.process = None
        return True

    def is_running(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def _read_output(self, output_queue: "queue.Queue[tuple[str, str]]") -> None:
        assert self.process is not None
        assert self.process.stdout is not None
        for line in self.process.stdout:
            output_queue.put(("system", f"[{self.name}] {line.rstrip()}"))
        return_code = self.process.wait()
        output_queue.put(("status", f"{self.name}:exited:{return_code}"))
        output_queue.put(("system", f"[{self.name}] exited with code {return_code}"))
        self.process = None


class FeedPane(ttk.LabelFrame):
    def __init__(
        self,
        master: tk.Misc,
        title: str,
        feed_type: str,
        base_url_getter,
        stream_queue: "queue.Queue[tuple[str, str, FeedRecord]]",
        system_queue: "queue.Queue[tuple[str, str]]",
    ):
        super().__init__(master, text=title, padding=12)
        self.feed_type = feed_type
        self.base_url_getter = base_url_getter
        self.stream_queue = stream_queue
        self.system_queue = system_queue

        self.client = FeedClient(self.base_url_getter(), feed_type, StreamFilter(limit=10))
        self.client.add_listener(self._on_stream_record)

        self.targets_var = tk.StringVar(value="239.10.10.10:10023")
        self.local_ip_var = tk.StringVar(value="10.0.0.10")
        self.run_seconds_var = tk.StringVar(value="120")
        self.batch_size_var = tk.StringVar(value="10")
        self.max_objects_var = tk.StringVar(value="50")
        self.profile_var = tk.StringVar(value="demo")
        self.transport_var = tk.StringVar(value="udp")
        self.history_limit_var = tk.StringVar(value="10")
        self.stream_enabled = False
        self.records: List[FeedRecord] = []

        self._build()

    def refresh_base_url(self) -> None:
        self.client.base_url = self.base_url_getter().rstrip("/")

    def shutdown(self) -> None:
        self.client.stop_stream()

    def _build(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        form = ttk.Frame(self)
        form.grid(row=0, column=0, sticky="ew")
        form.columnconfigure(1, weight=1)

        rows = [
            ("Targets", self.targets_var),
            ("Local IP", self.local_ip_var),
            ("Run Seconds", self.run_seconds_var),
            ("Batch Size", self.batch_size_var),
            ("Max Objects", self.max_objects_var),
            ("Profile", self.profile_var),
            ("Transport", self.transport_var),
            ("History Limit", self.history_limit_var),
        ]

        for row_index, (label, variable) in enumerate(rows):
            ttk.Label(form, text=label).grid(row=row_index, column=0, sticky="w", padx=(0, 10), pady=3)
            ttk.Entry(form, textvariable=variable).grid(row=row_index, column=1, sticky="ew", pady=3)

        actions = ttk.Frame(self)
        actions.grid(row=1, column=0, sticky="ew", pady=(10, 8))
        for column in range(5):
            actions.columnconfigure(column, weight=1)

        ttk.Button(actions, text="Start", command=self.start_feed).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        ttk.Button(actions, text="Stop", command=self.stop_feed).grid(row=0, column=1, sticky="ew", padx=4)
        ttk.Button(actions, text="History", command=self.load_history).grid(row=0, column=2, sticky="ew", padx=4)
        self.stream_button = ttk.Button(actions, text="Start Stream", command=self.toggle_stream)
        self.stream_button.grid(row=0, column=3, sticky="ew", padx=4)
        ttk.Button(actions, text="Inspect", command=self.inspect_frame).grid(row=0, column=4, sticky="ew", padx=(4, 0))

        self.status_label = ttk.Label(self, text="Idle", foreground="#555555")
        self.status_label.grid(row=3, column=0, sticky="w", pady=(0, 8))

        content = ttk.Panedwindow(self, orient=tk.VERTICAL)
        content.grid(row=2, column=0, sticky="nsew")

        upper = ttk.Frame(content)
        lower = ttk.Frame(content)
        upper.columnconfigure(0, weight=3)
        upper.columnconfigure(1, weight=2)
        upper.rowconfigure(0, weight=1)
        lower.columnconfigure(0, weight=1)
        lower.rowconfigure(0, weight=1)
        content.add(upper, weight=3)
        content.add(lower, weight=2)

        table_frame = ttk.LabelFrame(upper, text="Records", padding=8)
        table_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)

        columns = ("id", "type", "timestamp", "summary")
        self.table = ttk.Treeview(table_frame, columns=columns, show="headings", height=10)
        for column, width in (("id", 80), ("type", 140), ("timestamp", 180), ("summary", 260)):
            self.table.heading(column, text=column.title())
            self.table.column(column, width=width, anchor="w")
        self.table.grid(row=0, column=0, sticky="nsew")
        self.table.bind("<<TreeviewSelect>>", self._on_table_select)

        scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.table.configure(yscrollcommand=scroll.set)

        viz_frame = ttk.LabelFrame(upper, text="Visualizer", padding=8)
        viz_frame.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        viz_frame.columnconfigure(0, weight=1)
        viz_frame.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(viz_frame, background="#f4f7fb", highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")

        details_frame = ttk.LabelFrame(lower, text="Details / Logs", padding=8)
        details_frame.grid(row=0, column=0, sticky="nsew")
        details_frame.columnconfigure(0, weight=1)
        details_frame.rowconfigure(0, weight=1)

        self.details_text = ScrolledText(details_frame, height=10, wrap="word")
        self.details_text.grid(row=0, column=0, sticky="nsew")

    def start_feed(self) -> None:
        self.refresh_base_url()
        try:
            response = post_json(self.client.base_url, f"/api/{self.feed_type}/start", self._build_start_payload())
        except Exception as exc:
            self._set_status(f"Start failed: {exc}")
            self._append_log(f"[start:error] {exc}")
            return
        self._set_status(str(response.get("message", "started")))
        self._append_log(json.dumps(response, ensure_ascii=False, indent=2))

    def stop_feed(self) -> None:
        self.refresh_base_url()
        try:
            response = post_json(
                self.client.base_url,
                f"/api/{self.feed_type}/stop",
                {"targets": self._build_targets()},
            )
        except Exception as exc:
            self._set_status(f"Stop failed: {exc}")
            self._append_log(f"[stop:error] {exc}")
            return
        self._set_status(str(response.get("message", "stopped")))
        self._append_log(json.dumps(response, ensure_ascii=False, indent=2))

    def load_history(self) -> None:
        self.refresh_base_url()
        self.client.filter.limit = self._safe_int(self.history_limit_var.get(), 10)
        try:
            records = self.client.fetch_history()
        except Exception as exc:
            self._set_status(f"History failed: {exc}")
            self._append_log(f"[history:error] {exc}")
            return
        self._replace_records(records)
        self._set_status(f"Loaded {len(records)} records")

    def toggle_stream(self) -> None:
        self.refresh_base_url()
        self.client.filter.limit = self._safe_int(self.history_limit_var.get(), 10)
        if self.stream_enabled:
            self.client.stop_stream()
            self.stream_enabled = False
            self.stream_button.configure(text="Start Stream")
            self._set_status("Stream stopped")
            return
        self.client.start_stream()
        self.stream_enabled = True
        self.stream_button.configure(text="Stop Stream")
        self._set_status("Stream started")

    def inspect_frame(self) -> None:
        self.refresh_base_url()
        try:
            response = post_json(self.client.base_url, "/api/frame/inspect", {"frameType": self.feed_type})
            record = FeedRecord.from_dict(response)
        except Exception as exc:
            self._set_status(f"Inspect failed: {exc}")
            self._append_log(f"[inspect:error] {exc}")
            return
        self._append_record(record, prepend=True)
        self._set_status("Frame inspected")

    def append_stream_records(self, messages: List[str], records: List[FeedRecord]) -> None:
        for record in records:
            self._append_record(record, prepend=True)
        for message in messages:
            self._append_log(message)

    def _on_stream_record(self, record: FeedRecord, source: str) -> None:
        self.stream_queue.put((self.feed_type, f"[stream:{source}] record={record.id}", record))

    def _replace_records(self, records: List[FeedRecord]) -> None:
        self.records = records[-50:]
        self.table.delete(*self.table.get_children())
        for record in self.records:
            self.table.insert("", tk.END, iid=str(record.id), values=self._row_values(record))
        if self.records:
            self.table.selection_set(str(self.records[-1].id))
            self._show_record(self.records[-1])
        else:
            self._clear_visuals()

    def _append_record(self, record: FeedRecord, prepend: bool = False) -> None:
        self.records = ([record] + self.records) if prepend else (self.records + [record])
        self.records = self.records[:50]
        self.table.delete(*self.table.get_children())
        for row_record in self.records:
            self.table.insert("", tk.END, iid=str(row_record.id), values=self._row_values(row_record))
        self.table.selection_set(str(record.id))
        self._show_record(record)

    def _row_values(self, record: FeedRecord) -> tuple[object, ...]:
        return (
            record.id,
            record.record_type,
            record.timestamp,
            self._summary(record),
        )

    def _summary(self, record: FeedRecord) -> str:
        payload = record.payload
        if self.feed_type == "object-feed":
            return str(payload.get("objectId", "object"))
        return str(payload.get("eventId", payload.get("category", "event")))

    def _on_table_select(self, _event) -> None:
        selection = self.table.selection()
        if not selection:
            return
        record_id = selection[0]
        for record in self.records:
            if str(record.id) == record_id:
                self._show_record(record)
                break

    def _show_record(self, record: FeedRecord) -> None:
        self.details_text.delete("1.0", tk.END)
        self.details_text.insert(
            tk.END,
            f"id={record.id}\ntype={record.record_type}\ntimestamp={record.timestamp}\n\n",
        )
        self.details_text.insert(tk.END, json.dumps(record.payload, ensure_ascii=False, indent=2))
        self.details_text.see(tk.END)
        self._draw_record(record)

    def _append_log(self, text: str) -> None:
        self.details_text.insert(tk.END, f"\n\n{text}")
        self.details_text.see(tk.END)

    def _draw_record(self, record: FeedRecord) -> None:
        self.canvas.delete("all")
        width = max(self.canvas.winfo_width(), 320)
        height = max(self.canvas.winfo_height(), 220)
        self.canvas.create_rectangle(10, 10, width - 10, height - 10, fill="#eef5fb", outline="#d0d7e2", width=1)

        if self.feed_type == "object-feed":
            self._draw_object_record(record, width, height)
        else:
            self._draw_event_record(record, width, height)

    def _draw_object_record(self, record: FeedRecord, width: int, height: int) -> None:
        payload = record.payload
        lat = float(payload.get("lat", 37.4))
        lon = float(payload.get("lon", 127.1))
        left = 36
        top = 36
        right = width - 28
        bottom = height - 34
        map_width = max(right - left, 1)
        map_height = max(bottom - top, 1)

        self.canvas.create_text(24, 24, text="Object Map", anchor="w", fill="#2f4f6f", font=("TkDefaultFont", 10, "bold"))
        self.canvas.create_rectangle(left, top, right, bottom, fill="#dceefe", outline="#bdd3e6")
        coast = [
            left + 20, top + 30,
            left + 90, top + 10,
            left + 160, top + 22,
            left + 210, top + 58,
            left + 190, top + 110,
            left + 120, top + 150,
            left + 70, top + 145,
            left + 38, top + 105,
        ]
        self.canvas.create_polygon(coast, fill="#cfe7bf", outline="#9eb98f", smooth=True)
        for index in range(6):
            x_line = left + int(index * map_width / 5)
            y_line = top + int(index * map_height / 5)
            self.canvas.create_line(x_line, top, x_line, bottom, fill="#c7dceb", dash=(2, 4))
            self.canvas.create_line(left, y_line, right, y_line, fill="#c7dceb", dash=(2, 4))
        for index in range(6):
            lon_tick = 126.8 + (0.7 * index / 5)
            lat_tick = 37.2 + (0.5 * (5 - index) / 5)
            self.canvas.create_text(left + int(index * map_width / 5), bottom + 12, text=f"{lon_tick:.2f}", fill="#5b7086", font=("TkDefaultFont", 8))
            self.canvas.create_text(left - 18, top + int(index * map_height / 5), text=f"{lat_tick:.2f}", fill="#5b7086", font=("TkDefaultFont", 8))

        x = left + ((lon - 126.8) / 0.7) * map_width
        y = bottom - ((lat - 37.2) / 0.5) * map_height
        self.canvas.create_line(x - 48, y + 28, x - 30, y + 18, x - 12, y + 8, x, y, fill="#4f88c6", width=2, smooth=True)
        self.canvas.create_oval(x - 8, y - 8, x + 8, y + 8, fill="#1f77b4", outline="#0d3b66")
        self.canvas.create_text(x + 12, y - 12, text=str(payload.get("objectId", "OBJ")), anchor="w", fill="#16324f")
        self.canvas.create_text(
            left,
            height - 14,
            text=f"lat={lat:.3f} lon={lon:.3f} alt={float(payload.get('alt', 0.0)):.1f}",
            anchor="w",
            fill="#4d5d70",
        )

    def _draw_event_record(self, record: FeedRecord, width: int, height: int) -> None:
        payload = record.payload
        severity = str(payload.get("severity", "info"))
        fill = "#ffb347" if severity == "warning" else "#7cc6fe"
        self.canvas.create_text(24, 24, text="Event Snapshot", anchor="w", fill="#6c3f00", font=("TkDefaultFont", 10, "bold"))
        self.canvas.create_rectangle(40, 60, width - 40, height - 70, fill="#fff7e8", outline="#f0d7a8")
        self.canvas.create_oval(width / 2 - 36, 90, width / 2 + 36, 162, fill=fill, outline="")
        self.canvas.create_text(width / 2, 126, text=severity.upper(), fill="#2b2b2b", font=("TkDefaultFont", 11, "bold"))
        self.canvas.create_text(50, height - 56, text=str(payload.get("category", "event")), anchor="w", fill="#5b4b34")
        self.canvas.create_text(
            50,
            height - 34,
            text=str(payload.get("summary", "Synthetic event emitted by the simulator")),
            anchor="w",
            fill="#5b4b34",
            width=width - 100,
        )

    def _clear_visuals(self) -> None:
        self.canvas.delete("all")
        self.details_text.delete("1.0", tk.END)

    def _set_status(self, message: str) -> None:
        self.status_label.configure(text=message)

    def _build_start_payload(self) -> Dict[str, object]:
        return {
            "targets": self._build_targets(),
            "runSeconds": self._safe_int(self.run_seconds_var.get(), 120),
            "batchSize": self._safe_int(self.batch_size_var.get(), 10),
            "maxObjects": self._safe_int(self.max_objects_var.get(), 50),
            "profile": self.profile_var.get().strip() or "demo",
            "transport": self.transport_var.get().strip() or "udp",
        }

    def _build_targets(self) -> List[Dict[str, object]]:
        targets: List[Dict[str, object]] = []
        local_ip = self.local_ip_var.get().strip() or "127.0.0.1"
        raw_targets = [chunk.strip() for chunk in self.targets_var.get().split(",") if chunk.strip()]
        for item in raw_targets:
            if ":" in item:
                destination_host, port_text = item.rsplit(":", 1)
                port = self._safe_int(port_text, 10023)
            else:
                destination_host = item
                port = 10023
            targets.append(
                {
                    "destinationHost": destination_host.strip(),
                    "localIp": local_ip,
                    "port": port,
                }
            )
        if not targets:
            targets.append({"destinationHost": "127.0.0.1", "localIp": local_ip, "port": 10023})
        return targets

    @staticmethod
    def _safe_int(value: str, fallback: int) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return fallback


class LauncherApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Realtime Message Simulator Launcher")
        self.root.geometry("1480x920")
        self.root.minsize(1200, 780)

        self.stream_queue: "queue.Queue[tuple[str, str, FeedRecord]]" = queue.Queue()
        self.system_queue: "queue.Queue[tuple[str, str]]" = queue.Queue()

        self.server_url_var = tk.StringVar(value=DEFAULT_SERVER_URL)
        self.mock_url_var = tk.StringVar(value=DEFAULT_MOCK_URL)
        self.mode_var = tk.StringVar(value="server")
        self.server_runtime_var = tk.StringVar(value="server: idle")
        self.mock_runtime_var = tk.StringVar(value="mock: idle")
        self.active_target_var = tk.StringVar(value="active endpoint: server")

        server_command = ["./gradlew", "bootRun"] if os.name != "nt" else ["cmd", "/c", "gradlew.bat", "bootRun"]
        mock_command = [sys.executable, str(MOCK_SERVER_PATH)]
        self.server_process = ProcessController("server", server_command, SERVER_DIR)
        self.mock_process = ProcessController("mock", mock_command, REPO_ROOT)

        self._build()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._poll_messages()

    def _build(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(2, weight=1)

        header = ttk.Frame(self.root, padding=12)
        header.grid(row=0, column=0, sticky="ew")
        for column in range(5):
            header.columnconfigure(column, weight=1 if column in (1, 3) else 0)

        ttk.Label(header, text="Server URL").grid(row=0, column=0, sticky="w")
        ttk.Entry(header, textvariable=self.server_url_var).grid(row=0, column=1, sticky="ew", padx=(8, 16))
        ttk.Label(header, text="Mock URL").grid(row=0, column=2, sticky="w")
        ttk.Entry(header, textvariable=self.mock_url_var).grid(row=0, column=3, sticky="ew", padx=(8, 16))

        mode_frame = ttk.Frame(header)
        mode_frame.grid(row=0, column=4, sticky="e")
        ttk.Radiobutton(mode_frame, text="Server", value="server", variable=self.mode_var, command=self._sync_clients).pack(side="left")
        ttk.Radiobutton(mode_frame, text="Mock", value="mock", variable=self.mode_var, command=self._sync_clients).pack(side="left", padx=(8, 0))

        process_bar = ttk.LabelFrame(self.root, text="Runtime Control", padding=12)
        process_bar.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 8))
        for column in range(6):
            process_bar.columnconfigure(column, weight=1)

        ttk.Button(process_bar, text="Start Server", command=self._start_server).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        ttk.Button(process_bar, text="Stop Server", command=self._stop_server).grid(row=0, column=1, sticky="ew", padx=4)
        ttk.Button(process_bar, text="Start Mock", command=self._start_mock).grid(row=0, column=2, sticky="ew", padx=4)
        ttk.Button(process_bar, text="Stop Mock", command=self._stop_mock).grid(row=0, column=3, sticky="ew", padx=4)
        ttk.Button(process_bar, text="Use Server", command=lambda: self._switch_mode("server")).grid(row=0, column=4, sticky="ew", padx=4)
        ttk.Button(process_bar, text="Use Mock", command=lambda: self._switch_mode("mock")).grid(row=0, column=5, sticky="ew", padx=(4, 0))

        status_bar = ttk.Frame(process_bar)
        status_bar.grid(row=1, column=0, columnspan=6, sticky="ew", pady=(10, 0))
        status_bar.columnconfigure(0, weight=1)
        status_bar.columnconfigure(1, weight=1)
        status_bar.columnconfigure(2, weight=1)
        ttk.Label(status_bar, textvariable=self.server_runtime_var).grid(row=0, column=0, sticky="w")
        ttk.Label(status_bar, textvariable=self.mock_runtime_var).grid(row=0, column=1, sticky="w")
        ttk.Label(status_bar, textvariable=self.active_target_var).grid(row=0, column=2, sticky="e")

        content = ttk.Panedwindow(self.root, orient=tk.HORIZONTAL)
        content.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 12))

        left = ttk.Frame(content)
        right = ttk.Frame(content)
        logs = ttk.Frame(content)
        for frame in (left, right, logs):
            frame.columnconfigure(0, weight=1)
            frame.rowconfigure(0, weight=1)
        content.add(left, weight=4)
        content.add(right, weight=4)
        content.add(logs, weight=3)

        self.object_pane = FeedPane(left, "Object Feed", "object-feed", self._base_url, self.stream_queue, self.system_queue)
        self.object_pane.grid(row=0, column=0, sticky="nsew", padx=(0, 4))

        self.event_pane = FeedPane(right, "Event Feed", "event-feed", self._base_url, self.stream_queue, self.system_queue)
        self.event_pane.grid(row=0, column=0, sticky="nsew", padx=(4, 4))

        system_frame = ttk.LabelFrame(logs, text="Runtime Logs", padding=8)
        system_frame.grid(row=0, column=0, sticky="nsew", padx=(4, 0))
        system_frame.columnconfigure(0, weight=1)
        system_frame.rowconfigure(0, weight=1)
        self.system_log = ScrolledText(system_frame, wrap="word")
        self.system_log.grid(row=0, column=0, sticky="nsew")

    def _base_url(self) -> str:
        if self.mode_var.get() == "mock":
            return self.mock_url_var.get().strip() or DEFAULT_MOCK_URL
        return self.server_url_var.get().strip() or DEFAULT_SERVER_URL

    def _switch_mode(self, mode: str) -> None:
        self.mode_var.set(mode)
        self._sync_clients()
        self.active_target_var.set(f"active endpoint: {mode}")
        self._append_system_log(f"[ui] switched to {mode}")

    def _sync_clients(self) -> None:
        self.object_pane.refresh_base_url()
        self.event_pane.refresh_base_url()

    def _start_server(self) -> None:
        self.server_process.start(self.system_queue)

    def _stop_server(self) -> None:
        self.server_process.stop(self.system_queue)

    def _start_mock(self) -> None:
        self.mock_process.start(self.system_queue)

    def _stop_mock(self) -> None:
        self.mock_process.stop(self.system_queue)

    def _poll_messages(self) -> None:
        grouped_messages: Dict[str, List[str]] = {"object-feed": [], "event-feed": []}
        grouped_records: Dict[str, List[FeedRecord]] = {"object-feed": [], "event-feed": []}

        while True:
            try:
                feed_name, message, record = self.stream_queue.get_nowait()
            except queue.Empty:
                break
            grouped_messages.setdefault(feed_name, []).append(message)
            grouped_records.setdefault(feed_name, []).append(record)

        self.object_pane.append_stream_records(grouped_messages.get("object-feed", []), grouped_records.get("object-feed", []))
        self.event_pane.append_stream_records(grouped_messages.get("event-feed", []), grouped_records.get("event-feed", []))

        while True:
            try:
                channel, message = self.system_queue.get_nowait()
            except queue.Empty:
                break
            if channel == "status":
                self._apply_runtime_status(message)
            else:
                self._parse_runtime_hint(message)
            self._append_system_log(message)

        self.root.after(300, self._poll_messages)

    def _append_system_log(self, message: str) -> None:
        self.system_log.insert(tk.END, message + "\n")
        self.system_log.see(tk.END)

    def _apply_runtime_status(self, message: str) -> None:
        if message.startswith("server:"):
            self.server_runtime_var.set(message)
        elif message.startswith("mock:"):
            self.mock_runtime_var.set(message)

    def _parse_runtime_hint(self, message: str) -> None:
        if "[server]" in message:
            lowered = message.lower()
            if "started simulatorapplication" in lowered or "started simulator application" in lowered:
                self.server_runtime_var.set("server: ready")
            elif "build successful" in lowered:
                self.server_runtime_var.set("server: built")
            elif "exception" in lowered or "failed" in lowered or "error" in lowered:
                self.server_runtime_var.set("server: attention")
        if "[mock]" in message:
            lowered = message.lower()
            if "mock server listening on" in lowered:
                self.mock_runtime_var.set("mock: ready")
            elif "exited with code" in lowered:
                self.mock_runtime_var.set("mock: stopped")

    def _on_close(self) -> None:
        self.object_pane.shutdown()
        self.event_pane.shutdown()
        self.server_process.stop(self.system_queue)
        self.mock_process.stop(self.system_queue)
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    LauncherApp().run()


if __name__ == "__main__":
    main()
