"""Extraction intelligente de liens vidéo (listes brutes ou discussions WhatsApp)."""

from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import List, Dict, Any
from urllib.parse import urlparse

URL_REGEX = re.compile(r"https?://[^\s<>\"'\]\)]+", re.IGNORECASE)

PLATFORM_RULES = [
    ("tiktok", ("tiktok.com", "vm.tiktok.com", "vt.tiktok.com")),
    ("facebook", ("facebook.com", "fb.watch", "fb.com", "m.facebook.com", "web.facebook.com")),
    ("instagram", ("instagram.com", "instagr.am")),
    ("youtube", ("youtube.com", "youtu.be", "m.youtube.com", "music.youtube.com")),
]

PLATFORM_LABELS = {
    "tiktok": "TikTok",
    "facebook": "Facebook",
    "instagram": "Instagram",
    "youtube": "YouTube",
    "other": "Autre",
}


@dataclass
class ParsedLink:
    id: str
    url: str
    platform: str
    label: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def clean_url(raw: str) -> str:
    """Retire la ponctuation parasite souvent collée en fin d'URL dans WhatsApp."""
    return raw.strip().rstrip(".,;:!?\"'*)>]}")


def detect_platform(url: str) -> str:
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return "other"

    if host.startswith("www."):
        host = host[4:]

    for platform, domains in PLATFORM_RULES:
        for domain in domains:
            if host == domain or host.endswith("." + domain):
                return platform
    return "other"


def extract_links(text: str, include_other: bool = False) -> Dict[str, Any]:
    """Extrait, filtre et déduplique les liens vidéo depuis n'importe quel texte (ex: chat WhatsApp)."""
    raw_matches = URL_REGEX.findall(text or "")
    seen = set()
    links: List[ParsedLink] = []
    duplicates = 0
    ignored = 0
    counts = {"tiktok": 0, "facebook": 0, "instagram": 0, "youtube": 0, "other": 0}

    for raw in raw_matches:
        url = clean_url(raw)
        if not url:
            continue

        platform = detect_platform(url)
        if platform == "other" and not include_other:
            ignored += 1
            continue

        if url in seen:
            duplicates += 1
            continue

        seen.add(url)
        counts[platform] = counts.get(platform, 0) + 1
        links.append(
            ParsedLink(
                id=f"vid-{len(links) + 1}",
                url=url,
                platform=platform,
                label=PLATFORM_LABELS.get(platform, "Autre"),
            )
        )

    return {
        "links": [item.to_dict() for item in links],
        "total": len(links),
        "duplicates": duplicates,
        "ignored": ignored,
        "counts": counts,
    }
