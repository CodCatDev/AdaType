import json
import os
import shutil
import subprocess
import threading
from pathlib import Path
from urllib.parse import unquote, urlparse
from gi.repository import GLib


class AdaLspClient:
    def __init__(self, on_diagnostics=None, on_symbols=None, on_status=None):
        self.on_diagnostics = on_diagnostics
        self.on_symbols = on_symbols
        self.on_status = on_status

        self.proc = None
        self.bin_path = self._find_als_binary()
        self._next_id = 1
        self._pending = {}
        self._lock = threading.Lock()
        self._doc_versions = {}

    def _find_als_binary(self) -> str | None:
        if found := shutil.which("ada_language_server"):
            return found
        extra_dirs = [
            os.path.expanduser("~/.alire/bin"),
            os.path.expanduser("~/.local/bin"),
            os.path.expanduser("~/bin"),
        ]
        for folder in extra_dirs:
            candidate = os.path.join(folder, "ada_language_server")
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                return candidate
        return None

    def start(self, project_dir: str):
        self.stop()
        self.bin_path = self._find_als_binary()
        if not self.bin_path:
            if self.on_status:
                self.on_status("ALS не найден (используется базовый парсер)")
            return

        root_uri = Path(project_dir).resolve().as_uri()
        try:
            self.proc = subprocess.Popen(
                [self.bin_path],
                cwd=project_dir,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        except Exception as e:
            if self.on_status:
                self.on_status(f"Ошибка запуска ALS: {e}")
            return

        threading.Thread(target=self._reader_loop, daemon=True).start()
        self._send_request(
            "initialize",
            {
                "processId": os.getpid(),
                "rootUri": root_uri,
                "capabilities": {
                    "textDocument": {
                        "documentSymbol": {"hierarchicalDocumentSymbolSupport": True},
                        "completion": {"completionItem": {"snippetSupport": False}},
                        "hover": {"contentFormat": ["plaintext", "markdown"]},
                        "definition": {},
                        "publishDiagnostics": {},
                    }
                },
            },
            callback=self._on_initialized,
        )

    def _on_initialized(self, _result):
        self._send_notification("initialized", {})
        if self.on_status:
            GLib.idle_add(self.on_status, "ALS подключён")

    def stop(self):
        if self.proc:
            try:
                self.proc.terminate()
            except Exception:
                pass
            self.proc = None
        self._doc_versions.clear()

    def did_open(self, filepath: str, text: str):
        if not self.proc or not filepath:
            return
        uri = Path(filepath).resolve().as_uri()
        self._doc_versions[uri] = 1
        self._send_notification(
            "textDocument/didOpen",
            {"textDocument": {"uri": uri, "languageId": "ada", "version": 1, "text": text}},
        )
        self.request_symbols(filepath)

    def did_change(self, filepath: str, text: str):
        if not self.proc or not filepath:
            return
        uri = Path(filepath).resolve().as_uri()
        ver = self._doc_versions.get(uri, 0) + 1
        self._doc_versions[uri] = ver
        self._send_notification(
            "textDocument/didChange",
            {"textDocument": {"uri": uri, "version": ver}, "contentChanges": [{"text": text}]},
        )
        self.request_symbols(filepath)

    def request_symbols(self, filepath: str):
        if not self.proc or not filepath or not self.on_symbols:
            return
        uri = Path(filepath).resolve().as_uri()
        self._send_request(
            "textDocument/documentSymbol",
            {"textDocument": {"uri": uri}},
            callback=lambda res: GLib.idle_add(self.on_symbols, filepath, res or []),
        )

    def request_completion(self, filepath: str, line: int, col: int, callback):
        if not self.proc or not filepath:
            callback([])
            return
        uri = Path(filepath).resolve().as_uri()
        self._send_request(
            "textDocument/completion",
            {"textDocument": {"uri": uri}, "position": {"line": line, "character": col}},
            callback=lambda res: GLib.idle_add(self._handle_completion, res, callback),
        )

    def _handle_completion(self, res, callback):
        items = res.get("items", []) if isinstance(res, dict) else (res or [])
        callback([it.get("label", "") for it in items if it.get("label")])

    def request_hover(self, filepath: str, line: int, col: int, callback):
        if not self.proc or not filepath:
            return
        uri = Path(filepath).resolve().as_uri()
        self._send_request(
            "textDocument/hover",
            {"textDocument": {"uri": uri}, "position": {"line": line, "character": col}},
            callback=lambda res: GLib.idle_add(self._handle_hover, res, callback),
        )

    def _handle_hover(self, res, callback):
        if not res or "contents" not in res:
            return
        contents = res["contents"]
        if isinstance(contents, dict):
            text = contents.get("value", "")
        elif isinstance(contents, list):
            parts = [c.get("value", "") if isinstance(c, dict) else str(c) for c in contents]
            text = "\n".join(p for p in parts if p)
        else:
            text = str(contents)
        if text.strip():
            callback(text.strip())

    def request_definition(self, filepath: str, line: int, col: int, callback):
        if not self.proc or not filepath:
            return
        uri = Path(filepath).resolve().as_uri()
        self._send_request(
            "textDocument/definition",
            {"textDocument": {"uri": uri}, "position": {"line": line, "character": col}},
            callback=lambda res: GLib.idle_add(self._handle_definition, res, callback),
        )

    def _handle_definition(self, res, callback):
        if not res:
            return
        loc = res[0] if isinstance(res, list) else res
        target_uri = loc.get("uri") or loc.get("targetUri")
        rng = loc.get("range") or loc.get("targetSelectionRange") or {}
        if not target_uri:
            return
        target_path = unquote(urlparse(target_uri).path)
        target_line = rng.get("start", {}).get("line", 0) + 1
        callback(target_path, target_line)

    def _send_request(self, method: str, params: dict, callback=None):
        with self._lock:
            req_id = self._next_id
            self._next_id += 1
            if callback:
                self._pending[req_id] = callback
        self._write_msg({"jsonrpc": "2.0", "id": req_id, "method": method, "params": params})

    def _send_notification(self, method: str, params: dict):
        self._write_msg({"jsonrpc": "2.0", "method": method, "params": params})

    def _write_msg(self, payload: dict):
        if not self.proc or not self.proc.stdin:
            return
        body = json.dumps(payload).encode("utf-8")
        header = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
        try:
            self.proc.stdin.write(header + body)
            self.proc.stdin.flush()
        except Exception:
            pass

    def _reader_loop(self):
        stdout = self.proc.stdout
        while self.proc and stdout:
            headers = {}
            while True:
                line = stdout.readline()
                if not line:
                    return
                if line in (b"\r\n", b"\n"):
                    break
                if b":" in line:
                    k, v = line.decode("ascii", errors="ignore").split(":", 1)
                    headers[k.strip().lower()] = v.strip()

            length = int(headers.get("content-length", 0))
            if not length:
                continue
            raw = stdout.read(length)
            if not raw:
                return

            try:
                msg = json.loads(raw.decode("utf-8"))
            except Exception:
                continue

            if "id" in msg and "method" not in msg:
                cb = self._pending.pop(msg["id"], None)
                if cb:
                    cb(msg.get("result"))
            elif msg.get("method") == "textDocument/publishDiagnostics" and self.on_diagnostics:
                params = msg.get("params", {})
                GLib.idle_add(self.on_diagnostics, params.get("uri", ""), params.get("diagnostics", []))

