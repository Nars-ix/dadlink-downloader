# DadLink-Downloader 📥

> Mon père m'envoie plusieurs liens Facebook / TikTok / Instagram / YouTube par semaine. Cette application les télécharge tous d'un coup, avec son (H264 + AAC), sans connexion Facebook, via une interface graphique propre, claire et simple à utiliser.

**Version 2.0 (V18 + V19) · Interface Graphique Moderne · Parseur WhatsApp · Multi-plateformes (Windows / macOS / Linux)**

---

## ✨ Fonctionnalités

- **Interface graphique propre & aérée** (mode clair par défaut + mode sombre optionnel), ouverte dans une fenêtre applicative dédiée sans dépendances GUI lourdes.
- **Parseur de chat WhatsApp intégré** : collez directement une conversation WhatsApp entière ou glissez-déposez un fichier `.txt` — les liens vidéo sont extraits, les doublons retirés et les liens non-vidéo ignorés automatiquement.
- **Multi-plateformes sans connexion** :
  - **TikTok** via API TikMate + fallback `yt-dlp`
  - **Facebook** forcé en **H264 + AAC** (corrige le problème VLC `av01` sans image/son)
  - **Instagram Reels** publics
  - **YouTube** avec contournement SABR + fallback Cobalt
- **Suivi en temps réel (SSE)** : barre de progression globale et individuelle, vérification audio automatique par **FFprobe**, journalisation réelle dans `erreurs.log`, bouton **Réessayer les échecs** et ouverture directe du dossier.
- **100 % compatible CLI** : `python telechargeur.py` fonctionne toujours pour les utilisateurs en ligne de commande.

---

## 🚀 Installation & Lancement

### Prérequis
- **Python 3.10+**
- **FFmpeg** dans le `PATH` (`ffmpeg -version`)

### Démarrage rapide
```bash
git clone https://github.com/Nars-ix/dadlink-downloader.git
cd dadlink-downloader
pip install -r requirements.txt

# Lancer l'interface graphique
python app.py
# ou
python telechargeur.py --gui

# Mode ligne de commande (CLI)
python telechargeur.py --file liens.txt --out Videos_Telechargees
```

---

## 📦 Déploiement & Téléchargement gratuit

- **Exécutables autonomes (`.exe`, macOS, Linux)** : construits automatiquement et gratuitement via GitHub Actions (`.github/workflows/release.yml`) lors de la création d'un tag `v*` et publiés dans **GitHub Releases**.
- **Page vitrine + démo interactive du parseur WhatsApp** : prête dans `docs/index.html` pour **GitHub Pages** (gratuit).

---

## 🧪 Tests

```bash
python -m unittest discover -s tests -v
```

---

## 👤 Auteur

**Narcisse HOUNKPE** — Godomey, Bénin  
Licence MIT — Usage personnel et éducatif.
