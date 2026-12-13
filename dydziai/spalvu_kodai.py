"""Spalvos reikšmė (pavadinimas + varianto nuotrauka) -> burbuliuko išvaizda kortelėje.

Rezultatas vienai spalvai (spalvos.json, raktas = spalvos value id, bendras visoms kalboms):
  {"n": "Juoda", "c": "#1c1c1c", "k": "vardas"}          vienspalvis
  {"n": "Juoda/Smėlio", "c": ["#1c1c1c", "#d8c3a5"], ...}   dvi spalvos (burbuliukas perskeltas)
  {"n": "Leo blue", "i": "<nuotraukos url>", "c": "#..."}    raštas: rodomas nuotraukos fragmentas
k (kilmė): "vardas" - iš pavadinimo, "foto" - iš nuotraukos, "ranka" - pataisyta žmogaus (nebeliesti).
"""
import colorsys
import io
import re
import urllib.request

UA = {'User-Agent': 'Mozilla/5.0 (silueta-spalvos)'}

# Tik vienareikšmiai pavadinimai. Viskas, kas „kūno“, „rausva“ ar su gamintojo vardu, imama iš nuotraukos.
VARDAI = [
    (r'^juoda$|^black|^velve(t)? black', '#1c1c1c'),
    (r'^balta$|^white$', '#ffffff'),
    (r'^balta \(ecru\)|^ecru', '#f3eee2'),
    (r'dramblio kaulo|^ivory|^pieno', '#f4eedd'),
    (r'^šampano', '#efe0c8'),
    (r'^raudona$', '#c8102e'),
    (r'^bordo$|^bordeau', '#6d1a2b'),
    (r'^tamsiai mėlyna$|^navy', '#1f2a44'),
    (r'^mėlyna$', '#2f5da8'),
    (r'^pilka$', '#9a9a9a'),
    (r'^tamsiai pilka$|^antracite|^charcoal', '#4a4a4a'),
    (r'^tamsiai ruda$', '#4b3020'),
    (r'^šviesiai pilka$', '#cfcfcf'),
    (r'^žalia$', '#2e6b3f'),
    (r'^rožinė$', '#e8a3b8'),
    (r'^ruda$', '#7a5236'),
    (r'^tamsiai ruda$', '#4b3020'),
    (r'^šviesiai ruda$', '#b08a66'),
    (r'^violetinė$', '#6b3f8f'),
    (r'^oranžinė$', '#ef7d22'),
    (r'^khaki$', '#7d7553'),
    (r'^permatoma$', '#eeeeee'),
]
RASTAS = re.compile(r'raštuot|taškel|leo|leopard|python|print|stripe|dryžuot|mix |gėlėt|marg', re.I)
NUOGA = re.compile(r'kūno|nude|beige|latte|kapučino|caramel|sand|smėlio|blush|blossom|noisette|'
                   r'nete|golden|macadamia|wheat|cinamon|pink clay|taupe|moka|cocoa|nilo', re.I)


def is_vardo(n):
    v = n.strip().lower()
    for rx, c in VARDAI:
        if re.search(rx, v):
            return c
    # „Tamsiai mėlyna (sapphire)“, „Mėlyna (cobalt)“: lietuviškas vardas prieš skliaustus
    pr = re.split(r'\s*\(', v)[0].strip()
    if pr and pr != v:
        for rx, c in VARDAI:
            if re.search(rx, pr):
                return c
    # „Nero (juoda)“, „Blu Scuro (tamsiai mėlyna)“: lietuviškas vardas skliaustuose
    sk = re.search(r'\(([^)]+)\)', v)
    if sk:
        for rx, c in VARDAI:
            if re.search(rx, sk.group(1).strip()):
                return c
    return None


def _kodas(rgb):
    return '#%02x%02x%02x' % tuple(int(round(x)) for x in rgb)


def _oda(r, g, b):
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    return 0.01 <= h <= 0.11 and 0.18 <= s <= 0.6 and v >= 0.35 and r > g > b


def is_nuotraukos(url, nuoga=False):
    """Vyraujanti audinio spalva: be balto fono ir (jei spalva ne kūno) be odos."""
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r:
            im = Image.open(io.BytesIO(r.read())).convert('RGB')
    except Exception:
        return None
    w, h = im.size
    im = im.crop((int(w * .12), int(h * .12), int(w * .88), int(h * .88))).resize((60, 60))
    px = []
    for (r, g, b) in im.getdata():
        if min(r, g, b) > 228 and max(r, g, b) - min(r, g, b) < 18:
            continue                                  # baltas / šviesiai pilkas fonas
        if not nuoga and _oda(r, g, b):
            continue                                  # modelio oda
        px.append((r, g, b))
    if len(px) < 60:
        return None
    # paprastas k-means (k=4), imamas didžiausias klasteris
    centrai = [px[int(i * (len(px) - 1) / 3)] for i in range(4)]
    for _ in range(8):
        grupes = [[] for _ in centrai]
        for p in px:
            j = min(range(len(centrai)), key=lambda k: sum((p[t] - centrai[k][t]) ** 2 for t in range(3)))
            grupes[j].append(p)
        centrai = [tuple(sum(c[t] for c in g) / len(g) for t in range(3)) if g else centrai[i]
                   for i, g in enumerate(grupes)]
    didz = max(range(len(grupes)), key=lambda k: len(grupes[k]))
    return _kodas(centrai[didz])


def pasiulyti(vardas, nuotr):
    """vardas - spalvos pavadinimas LT; nuotr - varianto nuotraukos url (gali būti None)."""
    irasas = {'n': vardas}
    if RASTAS.search(vardas) and nuotr:
        irasas['i'] = nuotr
        c = is_nuotraukos(nuotr, nuoga=True)
        if c:
            irasas['c'] = c
        irasas['k'] = 'foto'
        return irasas
    if '/' in vardas and not re.search(r'\(', vardas.split('/')[0]):
        dalys = [is_vardo(x) for x in vardas.split('/')[:2]]
        if all(dalys):
            irasas.update(c=dalys, k='vardas')
            return irasas
    c = is_vardo(vardas)
    if c:
        irasas.update(c=c, k='vardas')
        return irasas
    c = is_nuotraukos(nuotr, nuoga=bool(NUOGA.search(vardas))) if nuotr else None
    if c:
        irasas.update(c=c, k='foto')
        return irasas
    return None
