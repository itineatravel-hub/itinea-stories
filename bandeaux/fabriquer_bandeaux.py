"""Fabrique les bandeaux de titres à partir du modèle Itinea.
Usage : python3 fabriquer_bandeaux.py            (refait tous les bandeaux)
        python3 fabriquer_bandeaux.py "ÉTAPE 1" "VOLS" vols.png
Nécessite la police Ubuntu (Ubuntu-Bold.ttf, Ubuntu-Medium.ttf) dans ~/.fonts.
"""
import os, sys, pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

D = pathlib.Path(__file__).parent
orig = np.array(Image.open(D / "_modele_original.png").convert("RGB")).astype(int)
clean = np.array(Image.open(D / "_modele_vide.png").convert("RGB")).astype(int)
H, W = clean.shape[:2]

# fond transparent
d = np.abs(clean - np.array([252, 254, 251])).sum(axis=2)
alpha = np.clip((d - 6) * 255 / 30, 0, 255).astype(np.uint8)
base = Image.fromarray(np.dstack([clean.astype(np.uint8), alpha]), "RGBA")

# petits traits blancs du modèle, placés par rapport au coin bas-droit du mot (724, 210)
X0, Y0, X1, Y1 = 640, 125, 792, 262
sub = orig[Y0:Y1, X0:X1]
wa = np.clip((sub.min(axis=2) - 200) * 255 / 55, 0, 255)
yy, xx = np.mgrid[Y0:Y1, X0:X1]
wa[(xx < 727) & (yy < 214)] = 0
rays = Image.fromarray(np.dstack([np.full(sub.shape, 255, np.uint8), wa.astype(np.uint8)]), "RGBA")
RX, RY = 724 - X0, 210 - Y0

FB = os.path.expanduser("~/.fonts/Ubuntu-Bold.ttf")
FM = os.path.expanduser("~/.fonts/Ubuntu-Medium.ttf")


def shadowed(txt, font, angle, shadow):
    l, t, r, b = font.getbbox(txt)
    w, h = r - l + 20, b - t + 20
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((10 - l + 2, 10 - t + 3), txt, font=font, fill=shadow)
    lay.alpha_composite(sh.filter(ImageFilter.GaussianBlur(2.5)))
    ImageDraw.Draw(lay).text((10 - l, 10 - t), txt, font=font, fill=(255, 255, 255, 255))
    return lay.rotate(angle, resample=Image.BICUBIC, expand=True), (r - l, b - t)


SY = 0.7    # écrasement vertical des pinceaux (1 = modèle d'origine)
FT = 0.8    # taille du texte par rapport au modèle


def make(small, big, out):
    im = base.resize((W, int(H * SY)), Image.LANCZOS)
    r = rays.resize((rays.width, int(rays.height * SY * 1.15)), Image.LANCZOS) if SY != 1 else rays
    size = int(86 * FT)
    while ImageFont.truetype(FB, size).getlength(big) > W - 260:
        size -= 4
    lay, (tw, th) = shadowed(big, ImageFont.truetype(FB, size), 0, (90, 40, 40, 90))
    x = int(561 - tw / 2)
    by = int(210 * SY + 6)                       # ligne de base du grand mot
    im.alpha_composite(lay, (x - 10, by - th - 10))
    im.alpha_composite(r, (x + tw - RX + 4, by - int(RY * SY * 1.15)))
    ss = int(50 * FT)
    while ImageFont.truetype(FM, ss).getlength(small) > 430:
        ss -= 2
    lay2, _ = shadowed(small, ImageFont.truetype(FM, ss), 3, (25, 25, 55, 170))
    im.alpha_composite(lay2, (int(262 - lay2.width / 2), int(66 * SY + 2 - lay2.height / 2)))
    im.save(D / out)


TOUS = [("budget", "RÉCAP", "BUDGET"), ("vols", "ÉTAPE 1", "VOLS"), ("itineraire", "ÉTAPE 2", "ITINÉRAIRE"),
        ("hebergement", "ÉTAPE 3", "HÉBERGEMENTS"), ("transports", "ÉTAPE 4", "TRANSPORTS"), ("activites", "ÉTAPE 5", "ACTIVITÉS")]

if __name__ == "__main__":
    if len(sys.argv) == 4:
        make(sys.argv[1], sys.argv[2], sys.argv[3])
    else:
        for slug, small, big in TOUS:
            make(small, big, slug + ".png")
