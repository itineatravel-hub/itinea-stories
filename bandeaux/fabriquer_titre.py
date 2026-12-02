"""Titre de page manuscrit (épingle + destination) dans le style Itinea.
Usage : python3 fabriquer_titre.py "Japon" titre-japon.png
Police : Kaushan Script (fichier à côté de ce script), couleur corail Itinea.
"""
import sys, pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont

D = pathlib.Path(__file__).parent
S = 1                                   # taille d'affichage identique au titre Japon et Indonésie
CORAIL = (215, 120, 108)

src = np.array(Image.open(D / "_titre_modele.png").convert("RGB")).astype(int)
pin = src[:, :70]                       # l'épingle dessinée, à gauche du modèle
alpha = np.clip(np.abs(pin - 255).sum(axis=2) * 255 / 60, 0, 255)
a = np.maximum(alpha / 255, 1e-3)[..., None]
rgb = np.clip((pin - 255 * (1 - a)) / a, 0, 255).astype(np.uint8)
pin = Image.fromarray(np.dstack([rgb, alpha.astype(np.uint8)]), "RGBA")
pin = pin.crop(pin.getbbox())
pin = pin.resize((pin.width * S, pin.height * S), Image.LANCZOS)


def make(text, out):
    font = ImageFont.truetype(str(D / "KaushanScript-Regular.ttf"), 50 * S)
    l, t, r, b = font.getbbox(text)
    gap = 16 * S
    W = pin.width + gap + (r - l) + 20 * S
    H = max(pin.height, b - t) + 30 * S
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    im.alpha_composite(pin, (10 * S, (H - pin.height) // 2))
    ImageDraw.Draw(im).text((10 * S + pin.width + gap - l, (H - (b - t)) // 2 - t), text, font=font, fill=CORAIL + (255,))
    im.save(D / out)


if __name__ == "__main__":
    make(sys.argv[1], sys.argv[2])
