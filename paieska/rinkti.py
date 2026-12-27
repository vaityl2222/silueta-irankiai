"""Paieška pagal dydį (plano Nr. 5, Vaiva 2026-12-27) - naktinis sąrašas „dydis -> kategorijos -> kiek prekių“.

Klientė paieškoje įveda „75E“, „M“, „kompresinės L“... GTM žyma (paieska-dydis.js) pagal šį failą
parodo, kuriose kategorijose tas dydis yra, ir veda į kategoriją su pažymėtu dydžio filtru
(`kategorija#attr[158][]=49`).

Šaltiniai:
  ../dydziai/zemelapis.json  - reikšmės numeris -> [atributas, pavadinimas] (158 liemenėlės dydis, 152 dydis)
  turimi.json                - prekė -> turimų dydžių reikšmių numeriai (rašo ../dydziai/rinkti_dydzius.py)
  kategorijų sąrašai         - kurios prekės kurioje kategorijoje (kategorijų puslapiai su puslapiavimu)

Rezultatas dydziai.json:
  k: kategorijos [{id, m (1 = rodoma pasirinkime), p {kalba: kelias}, n {kalba: pavadinimas}, w [žodžiai]}]
  d: dydžio raktas („75E“, „M“, „N38“) -> {v: [[atributas, numeris], ...], c: [[kategorijos nr., prekių, atributas], ...]}

Paleidimas: python rinkti.py
"""
import html as H
import json
import os
import re
import time
import urllib.request

AUKSTAS = os.path.dirname(os.path.abspath(__file__))
UA = {'User-Agent': 'Mozilla/5.0 (silueta-paieska)'}
PAUZE = 1.5
S = 'https://www.silueta.lt/'
KALBOS = ['lt', 'en', 'ru', 'lv', 'ee']

# Kategorijos. m=1 - rodoma pasirinkime, kai įvestas tik dydis; m=0 - tik kai paieškoje yra jos žodis.
# Žodžiai be diakritikos, mažosiomis; tinka, jei paieškos žodis jais PRASIDEDA. „=žodis“ - tik tikslus.
# Kelios kategorijos su tiek pat atitikusių žodžių -> klientei pasirinkimas tarp jų.
KATEGORIJOS = [
    ('liemeneles', 'apatinis-trikotazas/liemeneles', 1,
     ['liemen', '=bra', '=bras', 'brassiere', 'бюстгальт', 'лифчик', 'бюстик', 'krustur', 'rinnahoidj']),
    ('maudymukai', 'maudymosi-kostiumeliai', 1,
     ['maudym', 'swim', 'купальн', 'peldkost', 'peldes', 'ujumis', 'ujumi']),
    ('kelnaites', 'apatinis-trikotazas/kelnaites', 1,
     ['kelnait', 'pant', 'brief', 'knicker', 'thong', 'string', 'трус', 'стринг', 'biksit', 'aluspuks']),
    ('formuojantis', 'apatinis-trikotazas/formuojantis-trikotazas', 1,
     ['formuoj', 'shapewear', 'shaping', 'корректир', 'утяг', 'korekc', 'korrigeer', 'vormiv']),
    ('naktiniai', 'naktiniai-pizamos', 1,
     ['naktin', 'pizam', 'chalat', 'night', 'pyjam', 'pajam', 'robe', 'ночн', 'пижам', 'халат',
      'naktskrekl', 'pidzam', 'halat', 'oosark', 'pidzaam', 'hommikumantel']),
    ('kompresines', 'kompresines-kojines-ir-rankoves', 1,
     ['kompres', 'compress', 'компресс']),
    ('marskineliai', 'apatinis-trikotazas/marskineliai-apatinukai', 1,
     ['marskinel', 'apatinuk', 'undershirt', 'майк', 'krekl', 'sark']),
    ('ilgos-kelnes', 'apatinis-trikotazas/ilgos-apatines-kelnes', 1,
     ['ilgos', 'кальсон']),
    ('sortukai', 'apatinis-trikotazas/sortukai-ir-slaunu-juostos', 1,
     ['sortuk', 'slaun', 'shorts', 'шорт', 'sorts', 'sortsid']),
    ('termo', 'apatinis-trikotazas/termo-apatiniai-drabuziai', 1,
     ['termo', 'thermal', 'термо', 'termo']),
    ('nesciosioms', 'apatinis-trikotazas/nesciosioms-ir-po-gimdymo', 1,
     ['nescios', 'maitin', 'maternity', 'nursing', 'беремен', 'кормлен', 'groutn', 'raseda', 'imeta']),
    ('drabuziai', 'virsutiniai-drabuziai', 1,
     ['legins', 'tampr', 'sukn', 'sijon', 'palaidin', 'tunik', 'legging', 'dress', 'skirt', 'леггин',
      'лосин', 'плать', 'юбк', 'туник', 'legin', 'kleit', 'svark', 'retuus', 'seelik']),
    ('vyrams', 'vyrams-2', 1,
     ['vyr', '=men', 'mens', 'glaud', 'мужск', 'плавк', 'viriesu', 'meeste']),
    # tik pagal žodį (siauresnės)
    ('bikiniai', 'maudymosi-kostiumeliai/dvieju-daliu', 0,
     ['bikin', 'dvieju', 'бикини', 'раздельн', 'divdal', 'kaheosal']),
    ('vientisi', 'maudymosi-kostiumeliai/vientisi', 0,
     ['vientis', 'слитн', 'viengab', 'uheosal']),
    ('tankini', 'maudymosi-kostiumeliai/tankini', 0, ['tankin', 'танкини']),
    ('sportines-liemeneles', 'apatinis-trikotazas/liemeneles/sportines-liemeneles', 0,
     ['sport', 'спорт', 'liemen', '=bra', '=bras', 'бюстгальт', 'krustur', 'rinnahoidj']),
    ('sportines-tampres', 'virsutiniai-drabuziai/moteriskos-sportines-tampres-leginsai', 0,
     ['sport', 'спорт', 'tampr', 'legins', 'legging', 'леггин', 'лосин', 'legin', 'retuus']),
    ('pizamos', 'naktiniai-pizamos/pizamos-moterims', 0, ['pizam', 'pyjam', 'pajam', 'пижам', 'pidzam', 'pidzaam']),
    ('naktiniai-moterims', 'naktiniai-pizamos/naktiniai-moterims', 0,
     ['naktin', 'nightdress', 'nightgown', 'nightie', 'ночн', 'naktskrekl', 'oosark']),
    ('chalatai', 'naktiniai-pizamos/chalatai-moterims', 0, ['chalat', 'robe', 'bathrobe', 'халат', 'halat', 'hommikumantel']),
    ('kompresines-pedkelnes', 'kompresines-kojines-ir-rankoves/kompresines-pedkelnes', 0,
     ['kompres', 'compress', 'компресс', 'pedkeln', 'tights', 'pantyhose', 'колгот', 'zekubiks', 'sukkpuks']),
    ('kompresines-tampres', 'kompresines-kojines-ir-rankoves/kompresines-tampres', 0,
     ['kompres', 'compress', 'компресс', 'tampr', 'legging', 'леггин', 'лосин', 'legin', 'retuus']),
    ('kompresines-iki-keliu', 'kompresines-kojines-ir-rankoves/kompresines-kojines-iki-keliu', 0,
     ['kompres', 'compress', 'компресс', 'keli', 'knee', 'гольф', 'celgal', 'polvik']),
    ('kitos-kojines', 'virsutiniai-drabuziai/kitos-moteriskos-kojines', 0,
     ['kojin', 'pedkeln', 'tights', 'pantyhose', 'stocking', 'sock', 'колгот', 'чулк', 'носк', 'zek', 'sukk']),
]

# Mygtukų pavadinimai, kai svetainės meniu pavadinimo nėra, jis per ilgas, neišverstas ar su klaida (2026-12-27)
VARDAI = {
    'formuojantis': {'en': 'Shapewear'},
    'marskineliai': {'en': 'Tops'},
    'sortukai': {'en': 'Shorts and thigh bands', 'ru': 'Шортики и манжеты для бёдер',
                 'lv': 'Šorti un augšstilbu joslas', 'ee': 'Šortsid ja reiekaitsmed'},
    'nesciosioms': {'ru': 'Беременным и после родов'},
    'bikiniai': {'ru': 'Раздельные (бикини)', 'lv': 'Divdaļīgie (bikini)', 'ee': 'Kaheosalised (bikiinid)'},
    'vientisi': {'ee': 'Ühes tükis'},
    'sportines-liemeneles': {'ru': 'Спортивные бюстгальтеры'},
    'maudymukai': {'en': 'Swimwear'},
    'ilgos-kelnes': {'en': 'Long underwear', 'ru': 'Длинные нижние брюки', 'lv': 'Garās apakšbikses', 'ee': 'Pikad aluspüksid'},
}

# Kompresinėms „kojinės“ irgi tinka: jei paieškoje „kompresinės kojinės L“, laimi kompresines (2 žodžiai)
KOMPRESINIU_PAPILDOMI = ['kojin', 'stocking', 'sock', 'чулк', 'носк', 'zek', 'sukk']

CUPS = ['AA', 'A', 'B', 'C', 'D', 'DD', 'E', 'F', 'FF', 'G', 'GG', 'H', 'HH', 'I', 'J', 'JJ',
        'K', 'KK', 'L', 'M', 'N', 'O', 'P', 'Q', 'R']
RAIDES = {'XXXS': '3XS', '3XS': '3XS', 'XXS': '2XS', '2XS': '2XS', 'XS': 'XS', 'S': 'S', 'M': 'M', 'ML': 'ML',
          'L': 'L', 'XL': 'XL', 'XXL': '2XL', '2XL': '2XL', 'XXXL': '3XL', '3XL': '3XL', '4XL': '4XL',
          'XXXXL': '4XL', '5XL': '5XL', '6XL': '6XL'}


def gauti(url, kartai=4):
    for _ in range(kartai):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception as e:
            time.sleep(150 if '429' in str(e) else 5)
    return None


def raktai(attr, vardas):
    """Dydžio reikšmės pavadinimas -> paieškos raktai. Neaiškių (intervalai, cm, britiški su kaušeliu) - nėra."""
    v = vardas.strip().upper()
    if attr == '158':
        m = re.match(r'^(\d{2,3})\s*([A-Z]{1,2})(?:\s*/\s*([A-Z]{1,2}))?$', v)
        if m and 60 <= int(m.group(1)) <= 130:
            return [m.group(1) + c for c in (m.group(2), m.group(3)) if c and c in CUPS]
        return []
    if 'CM' in v:
        return []
    be_skliaustu = re.sub(r'\(.*?\)', ' ', v)
    if re.search(r'[A-Z]-[A-Z0-9]|\d[A-Z]+-', be_skliaustu):     # „XL-4XL“, „1S-XL“, „3ML-XL“
        return []
    rez = []
    for t in re.split(r'[\s/,]+', be_skliaustu):
        if not t:
            continue
        if t in RAIDES:
            rez.append(RAIDES[t])
        elif re.fullmatch(r'\d{2}', t) and 32 <= int(t) <= 64:
            rez.append('N' + t)
    return list(dict.fromkeys(rez))


def kategorijos_prekes(kelias):
    h = gauti(S + kelias)
    if h is None:
        raise RuntimeError('nepavyko: ' + kelias)
    pids = set(re.findall(r'product-item[^"]*"\s+data-pid="(\d+)"', h))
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
            pids |= set(re.findall(r'product-item[^"]*"\s+data-pid="(\d+)"', hp))
    return h, pids


def kalbu_keliai(h):
    rez = {}
    for loc, url in re.findall(r'<link rel="alternate" hreflang="([a-z-]+)" href="([^"]+)"', h):
        k = 'ee' if loc == 'et' else loc
        if k in KALBOS:
            rez[k] = url.replace('https://www.silueta.lt', '')
    return rez


def pavadinimas(h, kelias):
    """Kategorijos pavadinimas iš meniu nuorodos tame puslapyje (taip, kaip klientė mato meniu)."""
    url = 'https://www.silueta.lt' + kelias
    for m in re.finditer(r'<a\s[^>]*href="' + re.escape(url) + r'"[^>]*>(.*?)</a>', h, re.S):
        t = H.unescape(re.sub(r'<[^>]+>', ' ', m.group(1)))
        t = re.sub(r'\s+', ' ', t).strip()
        if t and len(t) < 60:
            return t
    return None


def main():
    zem = json.load(open(os.path.join(AUKSTAS, '..', 'dydziai', 'zemelapis.json'), encoding='utf-8'))
    turimi = json.load(open(os.path.join(AUKSTAS, 'turimi.json'), encoding='utf-8'))
    # reikšmė -> raktai
    rakt = {}
    for vid, (attr, vardas, _) in zem.items():
        if attr in ('158', '152'):
            for r in raktai(attr, vardas):
                rakt.setdefault(r, []).append([int(attr), int(vid)])
    reiksmes_raktai = {}
    for r, vv in rakt.items():
        for a, v in vv:
            reiksmes_raktai.setdefault(v, []).append((r, a))

    kat, skaic = [], {}
    for nr, (kid, kelias, rodyti, zodziai) in enumerate(KATEGORIJOS):
        h, pids = kategorijos_prekes(kelias)
        keliai = kalbu_keliai(h)
        keliai.setdefault('lt', '/' + kelias)
        vardai = {'lt': pavadinimas(h, keliai['lt'])}
        for k in KALBOS[1:]:
            if k not in keliai:
                continue
            time.sleep(PAUZE)
            hk = gauti('https://www.silueta.lt' + keliai[k])
            vardai[k] = pavadinimas(hk, keliai[k]) if hk else None
        if kid == 'kompresines':
            zodziai = zodziai + KOMPRESINIU_PAPILDOMI
        vardai.update(VARDAI.get(kid, {}))
        kat.append({'id': kid, 'm': rodyti, 'p': keliai, 'n': {k: v for k, v in vardai.items() if v}, 'w': zodziai})
        for pid in pids:
            for v in turimi.get(pid, []):
                for r, a in reiksmes_raktai.get(v, []):
                    skaic.setdefault(r, {}).setdefault(nr, {}).setdefault(a, set()).add(pid)
        print(f'{len(pids):5} {kid:24} {vardai}', flush=True)
        time.sleep(PAUZE)

    d = {}
    for r in sorted(rakt):
        # kategorijoje filtruojam vienu atributu (du atributai filtre = „ir“): tuo, kuris turi daugiau prekių
        c = []
        for nr, pa in skaic.get(r, {}).items():
            a, p = max(pa.items(), key=lambda x: len(x[1]))
            c.append((nr, len(p), a))
        c.sort(key=lambda x: -x[1])
        if c:
            d[r] = {'v': rakt[r], 'c': [list(x) for x in c]}
    rez = {'data': time.strftime('%Y-%m-%d'), 'k': kat, 'd': d}
    json.dump(rez, open(os.path.join(AUKSTAS, 'dydziai.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, separators=(',', ':'))
    print(f'dydžių raktų: {len(d)}, kategorijų: {len(kat)}')


if __name__ == '__main__':
    main()
