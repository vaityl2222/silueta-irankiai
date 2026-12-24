"""Prekių sąrašas blokui „Geriausia – pasimatavus“ (plano Nr. 23, Vaiva 2026-12-24).

Bloką gauna VISOS prekės, priskirtos liemenėlių, maudymosi kostiumėlių ar formuojančio trikotažo
kategorijoms (bet kuriai, ne tik pagrindinei). Išimtys: paplūdimio prekės, vaikiški maudymukai,
Rodasoleil chalatai / kelnės / skarelės / vaikams / vyrams.
Pagal pavadinimą (Vaiva 2026-12-24): visos vyriškos prekės ir visos SOLIDEA (jos nematuojamos).

Surenka prekių numerius (data-pid) iš kategorijų sąrašų su puslapiavimu -> prekes.json
Paleidimas: python rinkti.py
"""
import html as H
import json
import os
import re
import time
import urllib.request

AUKSTAS = os.path.dirname(os.path.abspath(__file__))
UA = {'User-Agent': 'Mozilla/5.0 (silueta-pasimatuoti)'}
PAUZE = 1.5
S = 'https://www.silueta.lt/'

TINKA = [
    'apatinis-trikotazas/liemeneles',
    'maudymosi-kostiumeliai',
    'apatinis-trikotazas/formuojantis-trikotazas',
    'apatinis-trikotazas/kelnaites/formuojancios',
]
NETINKA = [
    'maudymosi-kostiumeliai/papludimio-aksesuarai',
    'maudymosi-kostiumeliai/papludimio-apranga-skaros',
    'maudymosi-kostiumeliai/papludimio-avalyne',
    'maudymosi-kostiumeliai/papludimio-kelioniniai-ranksluosciai',
    'maudymosi-kostiumeliai/vaikiski-maudymukai',
    'maudymosi-kostiumeliai/ismanus-maudymosi-kostiumeliai/rodasoleil-chalatai-tunikos-ir-marskineliai',
    'maudymosi-kostiumeliai/ismanus-maudymosi-kostiumeliai/rodasoleil-papludimio-kelnes-sortai-ir-sijonai',
    'maudymosi-kostiumeliai/ismanus-maudymosi-kostiumeliai/rodasoleil-skareles',
    'maudymosi-kostiumeliai/ismanus-maudymosi-kostiumeliai/rodasoleil-vaikams',
    'maudymosi-kostiumeliai/ismanus-maudymosi-kostiumeliai/rodasoleil-vyrams',
]

# Pagal prekės pavadinimą - kad ir naujos tokios prekės bloko negautų
NETINKA_PAVADINIMAS = re.compile(r'solidea|vyrišk|vyrisk|vyrams', re.I)


def gauti(url, kartai=4):
    for _ in range(kartai):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception as e:
            time.sleep(150 if '429' in str(e) else 5)
    return None


KORTELE = re.compile(r'data-pid="(\d+)">.*?item_image_wrap_\1"\s+href="([^"]+)"\s+title="([^"]*)"', re.S)
VARDAI = {}
KAT = {}


def numeriai(h):
    for pid, url, vardas in KORTELE.findall(h):
        VARDAI.setdefault(pid, (H.unescape(vardas), url))
    return set(re.findall(r'product-item[^"]*"\s+data-pid="(\d+)"', h))


def kategorijos_prekes(kelias):
    """Visi kategorijos prekių numeriai per visus puslapius."""
    h = gauti(S + kelias)
    if h is None:
        raise RuntimeError('nepavyko: ' + kelias)
    pids = numeriai(h)
    # puslapiavimas: .../<slug>/page/32, /page/64 ... (slug - paskutinė kelio dalis)
    slug = kelias.rsplit('/', 1)[-1]
    poslinkiai = sorted({int(x) for x in re.findall(r'/' + re.escape(slug) + r'/page/(\d+)"', h)})
    if poslinkiai:
        zingsnis = poslinkiai[0]
        bazine = re.search(r'href="([^"]*/' + re.escape(slug) + r')/page/\d+"', h).group(1)
        for p in range(zingsnis, max(poslinkiai) + 1, zingsnis):
            time.sleep(PAUZE)
            hp = gauti(f'{bazine}/page/{p}')
            if hp is None:
                raise RuntimeError(f'nepavyko: {kelias} /page/{p}')
            pids |= numeriai(hp)
    time.sleep(PAUZE)
    return pids


def main():
    tinka, netinka, ataskaita = set(), set(), {}
    for k in TINKA:
        p = kategorijos_prekes(k)
        ataskaita[k] = len(p)
        for x in p:
            KAT.setdefault(x, k.rsplit('/', 1)[-1])
        tinka |= p
    for k in NETINKA:
        p = kategorijos_prekes(k)
        ataskaita['- ' + k] = len(p)
        netinka |= p
    # Vaivos rankiniai nuėmimai (prekių numeriai), jei ji pasakė, kam bloko nereikia
    nuimti_kelias = os.path.join(AUKSTAS, 'nuimti.json')
    nuimti = set(json.load(open(nuimti_kelias, encoding='utf-8'))) if os.path.exists(nuimti_kelias) else set()
    pagal_pav = {p for p in tinka if NETINKA_PAVADINIMAS.search(VARDAI.get(p, ('', ''))[0])}
    ataskaita['- pagal pavadinimą (SOLIDEA, vyriškos)'] = len(pagal_pav)
    galutinis = sorted(tinka - netinka - nuimti - pagal_pav, key=int)
    perziura = [{'pid': p, 'kategorija': KAT.get(p, ''), 'pavadinimas': VARDAI.get(p, ('', ''))[0],
                 'nuoroda': VARDAI.get(p, ('', ''))[1]} for p in galutinis]
    json.dump(perziura, open(os.path.join(AUKSTAS, 'perziura.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=0)
    json.dump(galutinis, open(os.path.join(AUKSTAS, 'prekes.json'), 'w', encoding='utf-8'),
              separators=(',', ':'))
    for k, v in ataskaita.items():
        print(f'{v:5} {k}')
    print(f'iš viso bloko prekių: {len(galutinis)}')


if __name__ == '__main__':
    main()
