"""Serveur local léger + ouverture en fenêtre applicative propre (Windows / macOS / Linux)."""

from __future__ import annotations

import json
import os
import platform
import queue
import shutil
import socket
import subprocess
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from .engine import BatchDownloadManager
from .parser import extract_links


def resource_path(relative_path: str) -> str:
    """Résout les chemins aussi bien en dev qu'une fois packagé avec PyInstaller."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, relative_path)


def open_folder_in_explorer(folder_path: str) -> bool:
    os.makedirs(folder_path, exist_ok=True)
    system = platform.system()
    try:
        if system == "Windows":
            os.startfile(folder_path)  # type: ignore[attr-defined]
        elif system == "Darwin":
            subprocess.Popen(["open", folder_path])
        else:
            subprocess.Popen(["xdg-open", folder_path])
        return True
    except Exception:
        return False


def pick_folder_dialog(initial_dir: str) -> Optional[str]:
    """Ouvre le sélecteur de dossier natif via tkinter (si disponible)."""
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        try:
            root.attributes("-topmost", True)
        except Exception:
            pass
        selected = filedialog.askdirectory(initialdir=initial_dir, title="Choisir le dossier de téléchargement")
        root.destroy()
        return selected or None
    except Exception:
        return None


def launch_app_window(url: str) -> None:
    """Ouvre l'UI en mode fenêtre app native (Edge/Chrome --app) ou dans le navigateur par défaut."""
    system = platform.system()
    candidates = []

    if system == "Windows":
        candidates = [
            shutil.which("msedge"),
            shutil.which("chrome"),
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ]
    elif system == "Darwin":
        candidates = [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
        ]
    else:
        candidates = [
            shutil.which("google-chrome"),
            shutil.which("chromium"),
            shutil.which("chromium-browser"),
            shutil.which("microsoft-edge"),
            shutil.which("brave-browser"),
        ]

    for browser in candidates:
        if browser and os.path.exists(browser):
            try:
                subprocess.Popen(
                    [browser, f"--app={url}", "--window-size=1060,760"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return
            except Exception:
                continue

    webbrowser.open(url)


def create_server(manager: BatchDownloadManager, host: str = "127.0.0.1", port: int = 0) -> ThreadingHTTPServer:
    ui_html_path = resource_path(os.path.join("ui", "index.html"))
    default_liens_path = os.path.abspath("liens.txt")

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            return  # Logs propres et silencieux

        def _send_json(self, data: Dict[str, Any], status: int = HTTPStatus.OK) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8"))

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            if path in ("/", "/index.html"):
                with open(ui_html_path, "rb") as f:
                    content = f.read()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return

            if path == "/api/state":
                snapshot = manager.get_snapshot()
                snapshot["has_default_liens"] = os.path.isfile(default_liens_path)
                self._send_json(snapshot)
                return

            if path == "/api/load-default-liens":
                if not os.path.isfile(default_liens_path):
                    self._send_json({"error": "Fichier liens.txt introuvable."}, HTTPStatus.NOT_FOUND)
                    return
                with open(default_liens_path, "r", encoding="utf-8", errors="ignore") as f:
                    text = f.read()
                self._send_json({"text": text, **extract_links(text)})
                return

            if path == "/api/errors-log":
                log_path = os.path.join(manager.output_dir, "erreurs.log")
                if os.path.isfile(log_path):
                    with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                else:
                    content = ""
                self._send_json({"path": log_path, "content": content})
                return

            if path == "/api/events":
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()

                q: "queue.Queue[Dict[str, Any]]" = queue.Queue()

                def on_event(ev: Dict[str, Any]) -> None:
                    q.put(ev)

                manager.subscribe(on_event)
                try:
                    initial = json.dumps({"type": "state", "data": manager.get_snapshot()}, ensure_ascii=False)
                    self.wfile.write(f"data: {initial}\n\n".encode("utf-8"))
                    self.wfile.flush()

                    while True:
                        try:
                            ev = q.get(timeout=20)
                            payload = json.dumps(ev, ensure_ascii=False)
                            self.wfile.write(f"data: {payload}\n\n".encode("utf-8"))
                            self.wfile.flush()
                        except queue.Empty:
                            self.wfile.write(b": keep-alive\n\n")
                            self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    pass
                finally:
                    manager.unsubscribe(on_event)
                return

            self.send_error(HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            try:
                body = self._read_json()
            except Exception:
                self._send_json({"error": "JSON invalide."}, HTTPStatus.BAD_REQUEST)
                return

            if path == "/api/parse":
                text = str(body.get("text", ""))
                include_other = bool(body.get("include_other", False))
                self._send_json(extract_links(text, include_other=include_other))
                return

            if path == "/api/start":
                urls = body.get("urls") or []
                output_dir = body.get("output_dir")
                if not urls:
                    self._send_json({"error": "Aucun lien vidéo à télécharger."}, HTTPStatus.BAD_REQUEST)
                    return
                try:
                    snapshot = manager.start(urls, output_dir=output_dir)
                    self._send_json(snapshot)
                except RuntimeError as exc:
                    self._send_json({"error": str(exc)}, HTTPStatus.CONFLICT)
                return

            if path == "/api/retry":
                try:
                    snapshot = manager.retry_failed()
                    self._send_json(snapshot)
                except RuntimeError as exc:
                    self._send_json({"error": str(exc)}, HTTPStatus.CONFLICT)
                return

            if path == "/api/stop":
                manager.stop()
                self._send_json({"ok": True})
                return

            if path == "/api/pick-folder":
                selected = pick_folder_dialog(manager.output_dir)
                if selected:
                    manager.set_output_dir(selected)
                self._send_json({"output_dir": manager.output_dir, "selected": selected})
                return

            if path == "/api/open-folder":
                ok = open_folder_in_explorer(manager.output_dir)
                self._send_json({"ok": ok, "output_dir": manager.output_dir})
                return

            if path == "/api/set-folder":
                folder = str(body.get("output_dir", "")).strip()
                if not folder:
                    self._send_json({"error": "Dossier vide."}, HTTPStatus.BAD_REQUEST)
                    return
                updated = manager.set_output_dir(folder)
                self._send_json({"output_dir": updated})
                return

            self.send_error(HTTPStatus.NOT_FOUND)

    return ThreadingHTTPServer((host, port), Handler)


def run_gui(output_dir: str = "Videos_Telechargees", port: int = 0, open_window: bool = True) -> None:
    manager = BatchDownloadManager(default_output_dir=output_dir)
    server = create_server(manager, port=port)
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}"
    print(f"DadLink-Downloader prêt sur {url}")
    print("Appuyez sur Ctrl+C pour fermer l'application.")

    if open_window:
        threading.Timer(0.35, lambda: launch_app_window(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nFermeture de DadLink-Downloader.")
    finally:
        server.server_close()
