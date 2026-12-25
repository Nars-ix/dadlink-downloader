"""Moteur de téléchargement vidéo multi-plateformes avec progression temps réel."""

from __future__ import annotations

import datetime
import os
import re
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field, asdict
from typing import Callable, Dict, List, Optional, Any

import requests
import yt_dlp

from .parser import detect_platform, PLATFORM_LABELS

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
}


def find_ffmpeg() -> Optional[str]:
    """Retourne le chemin complet vers ffmpeg s'il est disponible."""
    return shutil.which("ffmpeg")


def find_ffprobe() -> Optional[str]:
    """Retourne le chemin complet vers ffprobe s'il est disponible."""
    return shutil.which("ffprobe")


def sanitize_filename(name: str) -> str:
    """Nettoie un nom de fichier pour compatibilité Windows/macOS/Linux."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    return cleaned[:120] or "video"


def has_audio_stream(filepath: str) -> Optional[bool]:
    """Vérifie via ffprobe si le fichier vidéo contient une piste audio."""
    ffprobe = find_ffprobe()
    if not ffprobe or not os.path.isfile(filepath):
        return None
    try:
        res = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-select_streams",
                "a",
                "-show_entries",
                "stream=codec_type",
                "-of",
                "default=nw=1",
                filepath,
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        return "audio" in res.stdout
    except Exception:
        return None


@dataclass
class DownloadItem:
    id: str
    url: str
    platform: str
    label: str
    status: str = "pending"  # pending | downloading | checking | done | error | cancelled
    progress: float = 0.0
    filename: str = ""
    filepath: str = ""
    has_audio: Optional[bool] = None
    message: str = "En attente"
    speed: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class DownloadCancelled(Exception):
    """Levée lorsqu'un téléchargement est arrêté par l'utilisateur."""


class BatchDownloadManager:
    """Gère une file de téléchargements avec état thread-safe et événements live."""

    def __init__(self, default_output_dir: str = "Videos_Telechargees") -> None:
        self.output_dir = os.path.abspath(default_output_dir)
        self.items: List[DownloadItem] = []
        self.running: bool = False
        self._cancel_event = threading.Event()
        self._lock = threading.Lock()
        self._listeners: List[Callable[[Dict[str, Any]], None]] = []
        self._thread: Optional[threading.Thread] = None

    def subscribe(self, callback: Callable[[Dict[str, Any]], None]) -> None:
        with self._lock:
            self._listeners.append(callback)

    def unsubscribe(self, callback: Callable[[Dict[str, Any]], None]) -> None:
        with self._lock:
            if callback in self._listeners:
                self._listeners.remove(callback)

    def _emit(self, event_type: str, payload: Dict[str, Any]) -> None:
        event = {"type": event_type, "data": payload, "ts": time.time()}
        with self._lock:
            listeners = list(self._listeners)
        for cb in listeners:
            try:
                cb(event)
            except Exception:
                pass

    def get_snapshot(self) -> Dict[str, Any]:
        with self._lock:
            items_data = [item.to_dict() for item in self.items]
            total = len(self.items)
            done = sum(1 for i in self.items if i.status == "done")
            errors = sum(1 for i in self.items if i.status == "error")
            cancelled = sum(1 for i in self.items if i.status == "cancelled")
            overall = (
                sum(100.0 if i.status in ("done", "error", "cancelled") else i.progress for i in self.items)
                / total
                if total
                else 0.0
            )
            return {
                "running": self.running,
                "output_dir": self.output_dir,
                "ffmpeg_available": find_ffmpeg() is not None,
                "ffprobe_available": find_ffprobe() is not None,
                "total": total,
                "done": done,
                "errors": errors,
                "cancelled": cancelled,
                "overall_progress": round(overall, 1),
                "items": items_data,
            }

    def set_output_dir(self, path: str) -> str:
        clean = os.path.abspath(os.path.expanduser(path.strip()))
        with self._lock:
            self.output_dir = clean
        self._emit("state", self.get_snapshot())
        return clean

    def start(self, urls: List[str], output_dir: Optional[str] = None) -> Dict[str, Any]:
        with self._lock:
            if self.running:
                raise RuntimeError("Un téléchargement est déjà en cours.")
            if output_dir:
                self.output_dir = os.path.abspath(os.path.expanduser(output_dir.strip()))
            os.makedirs(self.output_dir, exist_ok=True)
            self._cancel_event.clear()
            self.items = [
                DownloadItem(
                    id=f"vid-{idx + 1}",
                    url=u,
                    platform=(p := detect_platform(u)),
                    label=PLATFORM_LABELS.get(p, "Autre"),
                )
                for idx, u in enumerate(urls)
            ]
            self.running = True

        self._emit("state", self.get_snapshot())
        self._thread = threading.Thread(target=self._run_worker, daemon=True)
        self._thread.start()
        return self.get_snapshot()

    def retry_failed(self) -> Dict[str, Any]:
        with self._lock:
            if self.running:
                raise RuntimeError("Un téléchargement est déjà en cours.")
            failed_urls = [i.url for i in self.items if i.status in ("error", "cancelled")]
        if not failed_urls:
            return self.get_snapshot()
        return self.start(failed_urls, self.output_dir)

    def stop(self) -> None:
        self._cancel_event.set()
        self._emit("notice", {"message": "Arrêt demandé…"})

    def _log_error(self, url: str, reason: str) -> None:
        log_path = os.path.join(self.output_dir, "erreurs.log")
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"[{timestamp}] {url} -> {reason}\n")
        except Exception:
            pass

    def _update_item(self, item: DownloadItem, **changes: Any) -> None:
        with self._lock:
            for k, v in changes.items():
                setattr(item, k, v)
        self._emit("item", item.to_dict())
        self._emit("summary", self._summary_only())

    def _summary_only(self) -> Dict[str, Any]:
        with self._lock:
            total = len(self.items)
            done = sum(1 for i in self.items if i.status == "done")
            errors = sum(1 for i in self.items if i.status == "error")
            cancelled = sum(1 for i in self.items if i.status == "cancelled")
            overall = (
                sum(100.0 if i.status in ("done", "error", "cancelled") else i.progress for i in self.items)
                / total
                if total
                else 0.0
            )
            return {
                "running": self.running,
                "total": total,
                "done": done,
                "errors": errors,
                "cancelled": cancelled,
                "overall_progress": round(overall, 1),
            }

    def _run_worker(self) -> None:
        ffmpeg_path = find_ffmpeg()
        ffmpeg_dir = os.path.dirname(ffmpeg_path) if ffmpeg_path else None

        try:
            for item in self.items:
                if self._cancel_event.is_set():
                    self._update_item(item, status="cancelled", message="Annulé")
                    continue

                self._update_item(item, status="downloading", progress=2.0, message="Connexion…")
                try:
                    filepath = self._download_single(item, ffmpeg_dir)
                    if self._cancel_event.is_set():
                        self._update_item(item, status="cancelled", message="Annulé")
                        continue

                    self._update_item(
                        item,
                        status="checking",
                        progress=96.0,
                        message="Vérification audio…",
                        filepath=filepath or "",
                        filename=os.path.basename(filepath) if filepath else "",
                    )
                    audio_ok = has_audio_stream(filepath) if filepath else None
                    status_msg = (
                        "Téléchargée · Son OK"
                        if audio_ok is True
                        else ("Téléchargée · Sans piste audio" if audio_ok is False else "Téléchargée")
                    )
                    self._update_item(
                        item,
                        status="done",
                        progress=100.0,
                        has_audio=audio_ok,
                        message=status_msg,
                        speed="",
                    )
                except DownloadCancelled:
                    self._update_item(item, status="cancelled", message="Annulé", speed="")
                except Exception as exc:
                    short_err = str(exc).splitlines()[0][:160]
                    self._log_error(item.url, str(exc))
                    self._update_item(
                        item,
                        status="error",
                        message=f"Échec : {short_err}",
                        speed="",
                    )
        finally:
            with self._lock:
                self.running = False
            self._emit("state", self.get_snapshot())

    def _download_stream_to_file(self, item: DownloadItem, stream_url: str, dest: str) -> str:
        with requests.get(stream_url, headers=HEADERS, stream=True, timeout=60) as resp:
            resp.raise_for_status()
            total_size = int(resp.headers.get("content-length") or 0)
            downloaded = 0
            with open(dest, "wb") as out:
                for chunk in resp.iter_content(chunk_size=65536):
                    if self._cancel_event.is_set():
                        raise DownloadCancelled()
                    if chunk:
                        out.write(chunk)
                        downloaded += len(chunk)
                        if total_size > 0:
                            pct = min(94.0, (downloaded / total_size) * 94.0)
                            self._update_item(item, progress=round(pct, 1), message="Téléchargement…")
        return dest

    def _tiktok_tikmate(self, item: DownloadItem) -> Optional[str]:
        try:
            final_url = requests.get(item.url, headers=HEADERS, allow_redirects=True, timeout=15).url
            data = requests.post(
                "https://api.tikmate.app/api/lookup",
                data={"url": final_url},
                headers=HEADERS,
                timeout=20,
            ).json()
            if data.get("token") and data.get("id"):
                video_url = f"https://tikmate.app/download/{data['token']}/{data['id']}.mp4"
                dest = os.path.join(self.output_dir, f"tiktok_{sanitize_filename(str(data['id']))}.mp4")
                return self._download_stream_to_file(item, video_url, dest)
        except DownloadCancelled:
            raise
        except Exception:
            return None
        return None

    def _youtube_cobalt_fallback(self, item: DownloadItem) -> Optional[str]:
        try:
            resp = requests.post(
                "https://api.cobalt.tools/api/json",
                json={"url": item.url, "vCodec": "h264", "vQuality": "720", "aFormat": "mp3", "isAudioOnly": False},
                headers={"Accept": "application/json", "Content-Type": "application/json"},
                timeout=30,
            ).json()
            if resp.get("url"):
                raw_name = sanitize_filename(resp.get("filename", f"youtube_{item.id}.mp4"))
                if not raw_name.lower().endswith(".mp4"):
                    raw_name += ".mp4"
                dest = os.path.join(self.output_dir, raw_name)
                return self._download_stream_to_file(item, resp["url"], dest)
        except DownloadCancelled:
            raise
        except Exception:
            return None
        return None

    def _yt_dlp_download(self, item: DownloadItem, opts: Dict[str, Any]) -> Optional[str]:
        captured: Dict[str, Optional[str]] = {"filepath": None}

        def progress_hook(d: Dict[str, Any]) -> None:
            if self._cancel_event.is_set():
                raise DownloadCancelled()
            status = d.get("status")
            if status == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                downloaded = d.get("downloaded_bytes") or 0
                pct = (downloaded / total * 92.0) if total > 0 else min(85.0, item.progress + 5.0)
                speed_raw = d.get("speed")
                speed_str = f"{speed_raw / (1024 * 1024):.1f} Mo/s" if speed_raw else ""
                self._update_item(
                    item,
                    progress=round(pct, 1),
                    speed=speed_str,
                    message="Téléchargement…",
                )
            elif status == "finished":
                captured["filepath"] = d.get("filename")
                self._update_item(item, progress=93.0, message="Fusion vidéo + audio…", speed="")

        def postprocessor_hook(d: Dict[str, Any]) -> None:
            info = d.get("info_dict") or {}
            if info.get("filepath"):
                captured["filepath"] = info["filepath"]

        full_opts = {
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "restrictfilenames": True,
            "windowsfilenames": True,
            "progress_hooks": [progress_hook],
            "postprocessor_hooks": [postprocessor_hook],
            **opts,
        }

        with yt_dlp.YoutubeDL(full_opts) as ydl:
            info = ydl.extract_info(item.url, download=True)
            if not captured["filepath"] and info:
                captured["filepath"] = ydl.prepare_filename(info)

        return captured["filepath"]

    def _download_single(self, item: DownloadItem, ffmpeg_dir: Optional[str]) -> Optional[str]:
        base_ffmpeg = {"ffmpeg_location": ffmpeg_dir} if ffmpeg_dir else {}

        if item.platform == "tiktok":
            self._update_item(item, message="Téléchargement TikTok…")
            path = self._tiktok_tikmate(item)
            if path and os.path.isfile(path) and os.path.getsize(path) > 10_000:
                return path
            # Fallback yt-dlp pour TikTok
            opts = {
                **base_ffmpeg,
                "outtmpl": os.path.join(self.output_dir, "tiktok_%(id)s.%(ext)s"),
                "format": "best[ext=mp4]/best",
                "merge_output_format": "mp4",
            }
            return self._yt_dlp_download(item, opts)

        if item.platform == "youtube":
            opts = {
                **base_ffmpeg,
                "outtmpl": os.path.join(self.output_dir, "youtube_%(id)s.%(ext)s"),
                "format": "18/bestvideo[ext=mp4][vcodec^=avc][height<=1080]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                "merge_output_format": "mp4",
                "extractor_args": {"youtube": {"player_client": ["android"]}},
            }
            try:
                return self._yt_dlp_download(item, opts)
            except DownloadCancelled:
                raise
            except Exception:
                self._update_item(item, message="Tentative fallback YouTube…")
                fallback = self._youtube_cobalt_fallback(item)
                if fallback:
                    return fallback
                raise

        # Facebook, Instagram et autres
        opts = {
            **base_ffmpeg,
            "outtmpl": os.path.join(self.output_dir, "%(extractor)s_%(id)s.%(ext)s"),
            "format": "bestvideo[ext=mp4][vcodec^=avc][height<=1080]+bestaudio[ext=m4a]/best[ext=mp4]/best",
            "merge_output_format": "mp4",
        }
        return self._yt_dlp_download(item, opts)
