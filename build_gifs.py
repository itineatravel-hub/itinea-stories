"""Télécharge les photos Unsplash de chaque étape et fabrique un GIF animé par étape.

Utilisé par .github/workflows/publish.yml. Sortie : site/gifs/<slug>.gif
"""
import json
import pathlib
import subprocess
import sys
import time
import urllib.request

W, H = 1000, 560          # format des cartes de galerie Notion (≈ 16:9)
DELAY = 300               # centièmes de seconde par photo (3 s)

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
            subprocess.run(
                ["convert", "-delay", str(DELAY), "-loop", "0", *frames,
                 "-resize", f"{W}x{H}^", "-gravity", "center", "-extent", f"{W}x{H}",
                 "-dither", "FloydSteinberg", "-colors", "256",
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
