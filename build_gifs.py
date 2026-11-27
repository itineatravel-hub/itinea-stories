"""Télécharge les photos Unsplash de chaque étape et fabrique un GIF animé par étape.

Utilisé par .github/workflows/publish.yml. Sortie : site/gifs/<slug>.gif
"""
import json
import pathlib
import subprocess
import sys
import time
import urllib.request

W, H = 720, 404           # format des cartes de galerie Notion (≈ 16:9), allégé
DELAY = 300               # centièmes de seconde par image (3 s)
COLORS = 128              # palette réduite pour alléger le fichier
GAP = 4                   # espace blanc entre les photos de la mosaïque

root = pathlib.Path(__file__).parent
out = root / "site" / "gifs"
tmp = root / "tmp"
out.mkdir(parents=True, exist_ok=True)
tmp.mkdir(exist_ok=True)


def fetch(photo_id: str, dest: pathlib.Path) -> None:
    url = (f"https://images.unsplash.com/photo-{photo_id}"
           f"?w={W}&h={H}&fit=crop&crop=entropy&q=85&fm=jpg")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                dest.write_bytes(r.read())
            return
        except Exception as e:  # noqa: BLE001
            print(f"  essai {attempt + 1} raté pour {photo_id}: {e}")
            time.sleep(3)
    raise RuntimeError(f"Impossible de télécharger {photo_id}")


groups = json.loads((root / "steps.json").read_text(encoding="utf-8"))
failed = []
for group in groups:
    for step in group["steps"]:
        slug = step["slug"]
        print(f"→ {slug}")
        frames = []
        try:
            for i, (pid, _cap) in enumerate(step["photos"]):
                f = tmp / f"{slug}-{i}.jpg"
                fetch(pid, f)
                frames.append(str(f))
            # 1re image : mosaïque 2×2 des 4 photos (visible même quand le GIF reste figé)
            tw, th = W // 2 - GAP, H // 2 - GAP
            tiles = []
            for i, f in enumerate(frames):
                t = tmp / f"{slug}-tile-{i}.jpg"
                subprocess.run(["convert", f, "-resize", f"{tw}x{th}^", "-gravity", "center",
                                "-extent", f"{tw}x{th}", str(t)], check=True)
                tiles.append(str(t))
            mosaic = tmp / f"{slug}-mosaic.jpg"
            half = GAP // 2
            subprocess.run(["montage", *tiles, "-tile", "2x2", "-geometry", f"+{half}+{half}",
                            "-background", "white", str(mosaic)], check=True)
            subprocess.run(
                ["convert", "-delay", str(DELAY), "-loop", "0", str(mosaic), *frames,
                 "-resize", f"{W}x{H}^", "-gravity", "center", "-extent", f"{W}x{H}",
                 "-dither", "FloydSteinberg", "-colors", str(COLORS),
                 "-layers", "Optimize", str(out / f"{slug}.gif")],
                check=True,
            )
            size = (out / f"{slug}.gif").stat().st_size // 1024
            print(f"  ok ({size} Ko)")
        except Exception as e:  # noqa: BLE001
            print(f"  ÉCHEC {slug}: {e}")
            failed.append(slug)

if failed:
    print("Étapes en échec :", ", ".join(failed))
    sys.exit(1)
