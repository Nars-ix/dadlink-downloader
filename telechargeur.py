"""Point d'entrée DadLink-Downloader (CLI par défaut ou --gui pour l'interface graphique)."""

from __future__ import annotations

import argparse
import os
import sys
import time

from dadlink.engine import BatchDownloadManager, find_ffmpeg
from dadlink.parser import extract_links
from dadlink.server import run_gui


def run_cli(liens_file: str, output_dir: str, include_other: bool = False) -> int:
    if not os.path.isfile(liens_file):
        print(f"Fichier introuvable : {liens_file}")
        return 1

    with open(liens_file, "r", encoding="utf-8", errors="ignore") as f:
        parsed = extract_links(f.read(), include_other=include_other)

    urls = [item["url"] for item in parsed["links"]]
    if not urls:
        print("Aucun lien vidéo trouvé.")
        return 0

    if not find_ffmpeg():
        print("⚠️  FFmpeg n'est pas détecté dans le PATH : la fusion audio/vidéo peut être limitée.")

    print(
        f"📥 {len(urls)} lien(s) vidéo détecté(s) "
        f"({parsed['duplicates']} doublon(s), {parsed['ignored']} lien(s) ignoré(s))."
    )
    print(f"📁 Dossier de sortie : {os.path.abspath(output_dir)}\n")

    manager = BatchDownloadManager(default_output_dir=output_dir)
    last_printed = {}

    def on_event(ev):
        if ev["type"] == "item":
            item = ev["data"]
            key = (item["id"], item["status"])
            if item["status"] in ("done", "error", "cancelled") and last_printed.get(item["id"]) != key:
                last_printed[item["id"]] = key
                icon = "✅" if item["status"] == "done" else ("❌" if item["status"] == "error" else "⏹️")
                print(f"{icon} [{item['label']}] {item['url']} — {item['message']}")

    manager.subscribe(on_event)
    manager.start(urls, output_dir=output_dir)

    try:
        while manager.running:
            time.sleep(0.25)
    except KeyboardInterrupt:
        print("\nArrêt demandé…")
        manager.stop()
        while manager.running:
            time.sleep(0.2)

    snap = manager.get_snapshot()
    print(f"\nTerminé : {snap['done']}/{snap['total']} téléchargée(s), {snap['errors']} échec(s).")
    if snap["errors"] > 0:
        print(f"Détails des erreurs enregistrés dans : {os.path.join(snap['output_dir'], 'erreurs.log')}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="DadLink-Downloader — Téléchargeur vidéo par lots (Facebook, TikTok, Instagram, YouTube)."
    )
    parser.add_argument("--gui", action="store_true", help="Ouvrir l'interface graphique moderne")
    parser.add_argument("--file", "-f", default="liens.txt", help="Fichier texte contenant les liens ou un chat WhatsApp")
    parser.add_argument("--out", "-o", default="Videos_Telechargees", help="Dossier de destination")
    parser.add_argument("--all-links", action="store_true", help="Inclure aussi les liens hors plateformes principales")
    args = parser.parse_args()

    if args.gui:
        run_gui(output_dir=args.out)
        return 0

    return run_cli(args.file, args.out, include_other=args.all_links)


if __name__ == "__main__":
    sys.exit(main())
