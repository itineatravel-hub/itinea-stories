"""Lit les bases « Étapes » partagées avec l'intégration Notion et fabrique les données des cartes.

Lancé par .github/workflows/publish.yml (toutes les heures, ou à la demande).
Sortie :
  site/data/<id-du-voyage>.json   une liste d'étapes par voyage
  site/img/<id-du-bloc>.<ext>     photos importées dans Notion (leurs liens Notion expirent)

Dans Notion, chaque étape fournit :
  Nom, Variante (Itinéraire 1, 2…), Statut, Arrivée, Départ, Description,
  Hébergement et Activités (relations : nom et lien affichés sur la carte)
  et les photos de la page (blocs image, y compris dans des colonnes), avec leur légende.
"""
import datetime as dt
import html
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.request

TOKEN = os.environ.get("NOTION_TOKEN", "").strip()
API = "https://api.notion.com/v1"
VERSION = "2022-06-28"
DB_TITLE = "étapes"
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]

root = pathlib.Path(__file__).parent
out_data = root / "site" / "data"
out_img = root / "site" / "img"


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    for attempt in range(5):
        req = urllib.request.Request(API + path, data=data, method=method, headers={
            "Authorization": "Bearer " + TOKEN,
            "Notion-Version": VERSION,
            "Content-Type": "application/json",
        })
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < 4:
                time.sleep(float(e.headers.get("Retry-After", 2 + attempt * 2)))
                continue
            raise RuntimeError(f"Notion {method} {path} → {e.code} {e.read().decode()[:300]}")


def paginate(method, path, body=None):
    cursor = None
    while True:
        if method == "GET":
            sep = "&" if "?" in path else "?"
            res = call("GET", path + (f"{sep}start_cursor={cursor}" if cursor else ""))
        else:
            b = dict(body or {})
            if cursor:
                b["start_cursor"] = cursor
            res = call("POST", path, b)
        yield from res.get("results", [])
        if not res.get("has_more"):
            return
        cursor = res["next_cursor"]


_pages = {}


def hebergements(props):
    """Hébergement(s) relié(s) au jour : nom + lien de réservation."""
    out = []
    for r in (props.get("Hébergement") or {}).get("relation") or []:
        pid = r["id"]
        try:
            if pid not in _pages:
                _pages[pid] = call("GET", f"/pages/{pid}")
            hp = _pages[pid].get("properties", {})
        except RuntimeError as e:
            print(f"    (hébergement {pid} illisible : {e})")
            continue
        t = next((v for v in hp.values() if v["type"] == "title"), None)
        nom = plain(t["title"]).strip() if t else ""
        lien = (hp.get("Lien") or {}).get("url") or ""
        if nom:
            out.append({"nom": nom, "lien": lien})
    return out


def activites(props):
    """Activités reliées au jour : nom, fiche Notion, date éventuelle (les annulées et supprimées sont ignorées)."""
    out = []
    for r in (props.get("Activités") or {}).get("relation") or []:
        pid = r["id"]
        try:
            if pid not in _pages:
                _pages[pid] = call("GET", f"/pages/{pid}")
            page = _pages[pid]
        except RuntimeError as e:
            print(f"    (activité {pid} illisible : {e})")
            continue
        if page.get("archived") or page.get("in_trash"):
            continue
        ap = page.get("properties", {})
        if ((ap.get("Statut") or {}).get("select") or {}).get("name") == "Annulé":
            continue
        t = next((v for v in ap.values() if v["type"] == "title"), None)
        nom = plain(t["title"]).strip() if t else ""
        d = next((v.get("date") for v in ap.values() if v["type"] == "date" and v.get("date")), None)
        if nom:
            out.append({"nom": nom, "lien": page.get("public_url") or page.get("url") or "",
                        "date": (d or {}).get("start") or ""})
    out.sort(key=lambda x: (x["date"] == "", x["date"], x["nom"]))
    return out


def plain(rt):
    return "".join(t.get("plain_text", "") for t in rt or [])


def rich_html(rt):
    """Texte riche Notion → HTML simple (gras, italique, liens, sauts de ligne)."""
    parts = []
    for t in rt or []:
        s = html.escape(t.get("plain_text", ""))
        a = t.get("annotations", {})
        if a.get("bold"):
            s = f"<b>{s}</b>"
        if a.get("italic"):
            s = f"<i>{s}</i>"
        href = (t.get("href") or "")
        if href.startswith("http"):
            s = f'<a href="{html.escape(href)}" target="_blank" rel="noopener">{s}</a>'
        parts.append(s)
    return "".join(parts)


def trip_of(obj, cache={}):
    """Remonte les parents jusqu'à la page de plus haut niveau (= le voyage)."""
    parent = obj["parent"]
    page_id = None
    for _ in range(30):
        kind = parent["type"]
        if kind == "workspace":
            return page_id
        pid = parent[kind]
        if pid in cache:
            parent = cache[pid]
            page_id = pid if kind == "page_id" else page_id
            continue
        if kind == "page_id":
            page_id = pid
            node = call("GET", f"/pages/{pid}")
        elif kind == "block_id":
            node = call("GET", f"/blocks/{pid}")
        elif kind == "database_id":
            node = call("GET", f"/databases/{pid}")
        else:
            return page_id
        cache[pid] = node["parent"]
        parent = node["parent"]
    return page_id


def images(block_id):
    """Toutes les images d'une page, dans l'ordre, en entrant dans les colonnes et les toggles."""
    found = []
    for b in paginate("GET", f"/blocks/{block_id}/children?page_size=100"):
        if b["type"] == "image":
            found.append(b)
        elif b.get("has_children") and b["type"] in ("column_list", "column", "toggle", "callout", "quote", "synced_block"):
            found.extend(images(b["id"]))
    # Ordre de lecture des colonnes : Notion donne colonne 1 puis colonne 2 ; on garde cet ordre.
    return found


def photo(b):
    im = b["image"]
    cap = plain(im.get("caption"))
    if im["type"] == "external":
        return [im["external"]["url"], cap]
    url = im["file"]["url"]
    ext = pathlib.Path(url.split("?")[0]).suffix.lower() or ".jpg"
    if ext not in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
        ext = ".jpg"
    name = b["id"].replace("-", "") + ext
    with urllib.request.urlopen(url, timeout=120) as r:
        (out_img / name).write_bytes(r.read())
    return ["img/" + name, cap]


_shown = []


def place_of(props):
    """Coordonnées de la propriété « lieu » (Localisation) : [lat, lng, nom] ou None."""
    for name, v in props.items():
        if v.get("type") != "place":
            continue
        pl = v.get("place") or {}
        if not _shown:
            _shown.append(1)
            print("  (format du lieu reçu de Notion :", json.dumps(v, ensure_ascii=False)[:300], ")")
        lat = pl.get("lat", pl.get("latitude"))
        lng = pl.get("lon", pl.get("lng", pl.get("longitude")))
        if lat is None or lng is None:
            return None
        return [float(lat), float(lng), pl.get("name") or ""]
    return None


def date_of(props, name):
    d = (props.get(name) or {}).get("date")
    return d["start"][:10] if d and d.get("start") else None


def dates_label(a, d):
    if not a:
        return "Dates à définir", None
    A = dt.date.fromisoformat(a)
    if not d:
        return f"{A.day} {MOIS[A.month - 1]}", None
    B = dt.date.fromisoformat(d)
    n = (B - A).days
    if A.month == B.month:
        return f"{A.day} → {B.day} {MOIS[B.month - 1]}", n
    return f"{A.day} {MOIS[A.month - 1]} → {B.day} {MOIS[B.month - 1]}", n


def main():
    if not TOKEN:
        sys.exit("NOTION_TOKEN manquant (secret GitHub).")
    out_data.mkdir(parents=True, exist_ok=True)
    out_img.mkdir(parents=True, exist_ok=True)

    dbs = [d for d in paginate("POST", "/search", {"filter": {"property": "object", "value": "database"}, "page_size": 100})
           if plain(d.get("title")).strip().lower() == DB_TITLE]
    if not dbs:
        sys.exit("Aucune base « Étapes » partagée avec l'intégration.")

    trips = {}
    for db in dbs:
        trip = trip_of(db)
        if not trip:
            continue
        tid = trip.replace("-", "")
        print(f"Base Étapes {db['id']} → voyage {tid}")
        for row in paginate("POST", f"/databases/{db['id']}/query", {"page_size": 100}):
            if row.get("archived") or row.get("in_trash"):
                continue
            p = row["properties"]
            title = next((v for v in p.values() if v["type"] == "title"), None)
            name = plain(title["title"]).strip() if title else ""
            statut = ((p.get("Statut") or {}).get("select") or {}).get("name")
            if not name or name.startswith("👉") or statut == "Écarté":
                continue
            variante = ((p.get("Variante") or {}).get("select") or {}).get("name") or ""
            a, d = date_of(p, "Arrivée"), date_of(p, "Départ")
            label, nights = dates_label(a, d)
            desc = rich_html((p.get("Description") or {}).get("rich_text"))
            resume = rich_html((p.get("Résumé") or {}).get("rich_text"))
            pics = [photo(b) for b in images(row["id"])]
            heb = hebergements(p)
            act = activites(p)
            loc = place_of(p)
            print(f"  {variante or '—'} · {name} · {label} · {len(pics)} photo(s)")
            trips.setdefault(tid, []).append({
                "id": row["id"].replace("-", ""), "variante": variante, "name": name,
                "statut": statut, "start": a, "dates": label, "nights": nights,
                "text": desc, "resume": resume, "photos": pics, "loc": loc, "heb": heb,
                "act": act,
            })

    for db in dbs:                      # voyage sans étape : fichier vide plutôt qu'absent
        t = trip_of(db)
        if t:
            trips.setdefault(t.replace("-", ""), [])
    for tid, steps in trips.items():
        steps.sort(key=lambda s: (s["start"] is None, s["start"] or "", s["name"]))
        (out_data / f"{tid}.json").write_text(json.dumps(steps, ensure_ascii=False), encoding="utf-8")
        print(f"→ data/{tid}.json : {len(steps)} étapes")


if __name__ == "__main__":
    main()
