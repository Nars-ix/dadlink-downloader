import os, shutil, yt_dlp, requests, subprocess

DOSSIER = "Videos_Telechargees"
LIENS = "liens.txt"
HEADERS = {"User-Agent": "Mozilla/5.0 Chrome/122.0.0.0"}

def a_du_son(f):
    r = subprocess.run(["ffprobe","-v","error","-select_streams","a","-show_entries","stream=codec_type","-of","default=nw=1",f], capture_output=True, text=True)
    return "audio" in r.stdout

def tiktok_avec_son(url):
    try:
        final = requests.get(url, headers=HEADERS, allow_redirects=True, timeout=15).url
        data = requests.post("https://api.tikmate.app/api/lookup", data={"url": final}, headers=HEADERS, timeout=20).json()
        if data.get("token"):
            vurl = f"https://tikmate.app/download/{data['token']}/{data['id']}.mp4"
            chemin = os.path.join(DOSSIER, f"tiktok_{data['id']}.mp4")
            with requests.get(vurl, headers=HEADERS, stream=True, timeout=60) as v:
                open(chemin,'wb').write(v.content)
            return True
    except: return False

def youtube_fallback_cobalt(url):
    try:
        print(" -> Fallback Cobalt pour YouTube...")
        r = requests.post("https://api.cobalt.tools/api/json",
            json={"url": url, "vCodec": "h264", "vQuality": "720", "aFormat": "mp3", "isAudioOnly": False},
            headers={"Accept":"application/json","Content-Type":"application/json"}, timeout=30).json()
        if r.get("url"):
            chemin = os.path.join(DOSSIER, f"youtube_{r.get('filename','video')}.mp4")
            with requests.get(r["url"], stream=True, timeout=60) as v:
                open(chemin,'wb').write(v.content)
            print(f"✅ YouTube OK via Cobalt : {chemin}")
            return True
    except Exception as e:
        print(f" Cobalt échoué : {e}")
    return False

def telecharger():
    os.makedirs(DOSSIER, exist_ok=True)
    ffmpeg_dir = os.path.dirname(shutil.which("ffmpeg"))
    with open(LIENS, 'r', encoding='utf-8') as f:
        liens = [l.strip() for l in f if l.strip()]

    for lien in liens:
        print(f"\n-> {lien}")
        try:
            if "tiktok.com" in lien:
                tiktok_avec_son(lien)
                print("✅ TikTok OK")
            elif "youtu" in lien:
                # On force le format 18 qui n'est pas bloqué par SABR
                opts = {
                    'ffmpeg_location': ffmpeg_dir,
                    'outtmpl': os.path.join(DOSSIER, 'youtube_%(id)s.%(ext)s'),
                    'format': '18/best[ext=mp4]/best',
                    'extractor_args': {'youtube': {'player_client': ['android']}},
                }
                try:
                    with yt_dlp.YoutubeDL(opts) as ydl:
                        ydl.download([lien])
                    print("✅ YouTube OK")
                except:
                    youtube_fallback_cobalt(lien)
            else:
                opts = {
                    'ffmpeg_location': ffmpeg_dir,
                    'outtmpl': os.path.join(DOSSIER, '%(extractor)s_%(id)s.%(ext)s'),
                    'format': 'bestvideo[ext=mp4][vcodec^=avc][height<=1080]+bestaudio[ext=m4a]/best[ext=mp4]/best',
                    'merge_output_format': 'mp4',
                }
                with yt_dlp.YoutubeDL(opts) as ydl:
                    ydl.download([lien])
                print("✅ OK")
        except Exception as e:
            print(f"❌ Échec mais on continue : {e}")
            continue

if __name__ == "__main__":
    telecharger()