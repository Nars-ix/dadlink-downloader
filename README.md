# DadLink Downloader

Application desktop et utilitaire CLI open-source permettant d'extraire intelligemment et de télécharger par lots des vidéos publiques (**Facebook, TikTok, Instagram et YouTube**) sans authentification, avec normalisation **H.264 + AAC** et vérification automatique des pistes audio par **FFprobe**.

**Site vitrine & démo interactive :** https://nars-ix.github.io/dadlink-downloader/

---

## Fonctionnalités principales

- **Interface desktop claire et épurée** : fenêtre applicative dédiée (mode clair par défaut, mode sombre optionnel) propulsée par un serveur HTTP local léger sans dépendances GUI lourdes.
- **Extracteur de fils de messagerie** : collez directement une liste brute ou l'export d'une discussion WhatsApp (ou déposez un fichier `.txt`) — les URL vidéo sont extraites, les doublons retirés et les liens non supportés ignorés automatiquement.
- **Normalisation vidéo & contrôle audio** :
  - **Facebook** : sélection prioritaire en **H.264 + AAC** pour garantir une compatibilité universelle (évite les flux AV1 sans image sous VLC).
  - **TikTok** : téléchargement via API dédiée avec bascule automatique sur `yt-dlp`.
  - **Instagram** : prise en charge des Reels publics.
  - **YouTube** : contournement SABR avec mécanisme de secours alternatif.
  - **Vérification FFprobe** : contrôle automatique de la présence d'une piste audio sur chaque fichier généré.
- **Suivi temps réel et résilience** : progression en direct via Server-Sent Events (SSE), journalisation détaillée dans `erreurs.log`, relance en un clic des téléchargements en échec et arrêt propre.
- **Double mode GUI / CLI** : utilisable via l'interface graphique (`python app.py`) ou en ligne de commande (`python telechargeur.py`).

---

## Installation et utilisation

### Prérequis
- **Python 3.10+**
- **FFmpeg** et **FFprobe** disponibles dans le `PATH`

### Lancement local
```bash
git clone https://github.com/Nars-ix/dadlink-downloader.git
cd dadlink-downloader
pip install -r requirements.txt

# Interface graphique
python app.py
# ou
python telechargeur.py --gui

# Mode ligne de commande (CLI)
python telechargeur.py --file liens.txt --out Videos_Telechargees
```

---

## Téléchargements & CI/CD

Les exécutables autonomes (**Windows `.exe`**, **macOS** et **Linux**) sont compilés automatiquement via GitHub Actions (`.github/workflows/release.yml`) et publiés sur [GitHub Releases](https://github.com/Nars-ix/dadlink-downloader/releases).

---

## Tests

```bash
python -m unittest discover -s tests -v
```

---

## Auteur

**Narcisse HOUNKPE** — Licence MIT
