# DadLink-Downloader 📥

> Mon père m'envoie plusieurs liens Facebook / TikTok par semaine. Ce script les télécharge tous d'un coup, avec son, sans connexion au compte Facebook.

Batch downloader for Facebook, TikTok, Instagram & YouTube - Built for my dad.

**Version 17 - Stable | No login | H264+AAC | 85% success on 100 links**

### Why?

My dad sends me 50-100 mixed links (Facebook Reels, TikTok, Insta). I wanted 1 file `liens.txt` = 1 click = all videos in `Videos_Telechargees/` with video+audio merged and ready for offline viewing.

No Facebook login. No complex setup.

### Features
- ✅ TikTok via API fallback (fixes `Unable to extract universal data`)
- ✅ Facebook forced to H264 (fixes VLC `av01` codec = only sound)
- ✅ Instagram Reels public
- ✅ YouTube with SABR bypass (format 18 fallback)
- ✅ Never stops : 1 link fails → next + logged in `erreurs.log`
- ✅ Windows-safe filenames, FFprobe sound check

### Install

```bash
git clone https://github.com/Nars-ix/dadlink-downloader.git
cd dadlink-downloader
pip install -U yt-dlp requests
# FFmpeg must be in PATH -> check with ffmpeg -version
```

### Usage

1. Put links in `liens.txt` (1 per line)
```
https://vm.tiktok.com/ZN8d87oT8/
https://www.facebook.com/share/v/1GRdVTCEPJ/
https://www.instagram.com/reel/Dbvxjm0q9Uk/
```

2. Run
```bash
python telechargeur.py
```
Videos → `Videos_Telechargees/`

### Tech Stack
Python 3.12+, yt-dlp, FFmpeg, TikMate API, FFprobe verification

### Roadmap
- V17 CLI stable [x]
- [ ] V18 GUI with CustomTkinter
- [ ] V19 Paste WhatsApp chat parser + progress bar

### Author
Narcisse HOUNKPE - Built for my dad ❤️
Godomey, Benin

MIT License - Personal / Educational use only.
