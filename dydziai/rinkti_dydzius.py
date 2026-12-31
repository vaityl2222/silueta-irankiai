"""Surenka silueta.lt prekių dydžių diapazoną ir likutį kategorijų kortelėms.

Paleidimas:
  python rinkti_dydzius.py                -> visos prekės iš products.xml -> dydziai.json
  python rinkti_dydzius.py URL URL ...    -> tik nurodytos prekės, rezultatas ekrane (bandymams)

Taisyklės (Vaiva, 2026-12-12):
  - Diapazonas TEORINIS: visi prekės dydžiai, nepaisant likučio.
      * turimi dydžiai - iš prekės puslapio (select + schema.org InStock);
      * išparduoti - iš /options/filter „out_of_stock_combinations“ (numeriai -> pavadinimai pagal filtrų žemėlapį);
      * istorija.json saugo kada nors matytus dydžius, kad diapazonas nesusitrauktų.
  - Liemenėlėms „70–90 · C–H“, kitiems pirmas–paskutinis („S–XXL“, „38–46“).
  - Dydis turimas, jei yra bent viena jo spalva.
  - Liko 1–2 dydžiai (kai prekė turi bent 3) -> l = ["75 E", "80 F"]  („Liko tik: …“)
  - Liko < 1/3 dydžių (kai prekė turi bent 6)  -> l = "n"             („Liko nedaug dydžių“)
"""
import html as H
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

import spalvu_kodai

AUKSTAS = os.path.dirname(os.path.abspath(__file__))
UA = {'User-Agent': 'Mozilla/5.0 (silueta-dydziai)'}
DYDZIO_ATTR = {'158', '152'}          # Liemenėlės dydis, Dydis
SPALVOS_ATTR = ('156', '153')         # Spalva, Kojinių spalva
PAUZE = 0.5
CUPS = ['AA', 'A', 'B', 'C', 'D', 'DD', 'E', 'F', 'FF', 'G', 'GG', 'H', 'HH', 'I', 'J', 'JJ',
        'K', 'KK', 'L', 'M', 'N', 'O', 'P']
RAIDES = ['XXXS', '3XS', 'XXS', '2XS', 'XS', 'XSS', 'S', 'SM', 'M', 'ML', 'L', 'LXL', 'XL', 'XXL', '2XL',
          'XXXL', '3XL', '4XL', '5XL', '6XL']
BRA = re.compile(r'^(\d{2,3})\s*([A-Z]{1,2})(?:/([A-Z]{1,2}))?$')


def uzklausa(url, data=None, kartai=4):
    for i in range(kartai):
        try:
            hdr = dict(UA)
            if data is not None:
                hdr['X-Requested-With'] = 'XMLHttpRequest'
                data = data if isinstance(data, bytes) else urllib.parse.urlencode(data, doseq=True).encode()
            req = urllib.request.Request(url, data=data, headers=hdr)
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception as e:
            time.sleep(150 if '429' in str(e) else 5)
    return None


def zemelapis():
    """value id -> (atributas, pavadinimas, eilės nr.) iš pirmo lygio kategorijų filtrų."""
    kelias = os.path.join(AUKSTAS, 'zemelapis.json')
    zem = json.load(open(kelias, encoding='utf-8')) if os.path.exists(kelias) else {}
    menu = uzklausa('https://www.silueta.lt/menu.xml') or ''
    for u in re.findall(r'<loc>(https://www\.silueta\.lt/[^/<]+)</loc>', menu):
        h = uzklausa(u)
        if not h:
            continue
        for i, m in enumerate(re.finditer(
                r'name="attr\[(\d+)\]\[\]"\s*value="(\d+)".*?<label[^>]*>\s*([^<]*?)\s*</label>', h, re.S)):
            zem[m.group(2)] = [m.group(1), H.unescape(m.group(3)), i]
        time.sleep(PAUZE)
    json.dump(zem, open(kelias, 'w', encoding='utf-8'), ensure_ascii=False)
    return zem


def spalvos_is_puslapio(h):
    """[(value id, pavadinimas, varianto nuotrauka, atributas)] iš spalvos pasirinkimų (156, 153)."""
    rez = []
    for attr in SPALVOS_ATTR:
        sel = re.search(r'<select[^>]*id="option_name-' + attr + r'"[^>]*>(.*?)</select>', h, re.S)
        if not sel:
            continue
        foto = {}
        for v, u in re.findall(r'data-attribute_id="' + attr + r'"\s*data-value_id="(\d+)"\s*'
                               r'style="background-image:url\(\'([^\']+)\'\)', h):
            foto[v] = u
        rez += [(om.group(1), H.unescape(om.group(2)).strip(), foto.get(om.group(1)), attr)
                for om in re.finditer(r'<option\s+value="(\d+)"[^>]*>([^<]*)', sel.group(1))]
    return rez


def turimos_kombinacijos(h):
    """Value id rinkiniai variantų, kurie schema.org pažymėti InStock."""
    rez = []
    for blk in re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S):
        try:
            d = json.loads(blk)
        except Exception:
            continue
        for it in (d.get('@graph', [d]) if isinstance(d, dict) else d):
            if not isinstance(it, dict) or it.get('@type') != 'Product':
                continue
            o = it.get('offers') or {}
            if str(o.get('availability', '')).endswith('InStock'):
                rez.append({v for a, v in re.findall(r'select%5B(\d+)%5D=(\d+)', o.get('url', ''))})
    return rez


def analizuoti(h, zem):
    m = re.search(r'product-(\d+)', h)
    if not m:
        return None
    pid = m.group(1)
    instock = turimos_kombinacijos(h)
    spalvos = spalvos_is_puslapio(h)
    spalvos_yra = [v for v, n, f, a in spalvos if any(v in k for k in instock)]
    if not spalvos:
        # vienos spalvos prekė be spalvos varianto: spalva iš savybės „Spalva“ (Vaiva 2026-12-12)
        sm = re.search(r'data-attribute-name="Spalva"\s+data-attribute-values=\'([^\']*)\'', h)
        try:
            vardai_sp = [H.unescape(x).strip() for x in json.loads(H.unescape(sm.group(1)))] if sm else []
        except Exception:
            vardai_sp = []
        if vardai_sp:
            og = re.search(r'<meta property="og:image" content="([^"]+)"', h)
            spalvos = [('p' + pid, ' / '.join(vardai_sp), og.group(1) if og else None, 'x')]
            spalvos_yra = ['p' + pid] if instock else []
        else:
            # nei variantų, nei savybės „Spalva“ (dažniausiai raštai): fragmentas iš pagrindinės nuotraukos (Vaiva 2026-12-12)
            og = re.search(r'<meta property="og:image" content="([^"]+)"', h)
            if og:
                spalvos = [('p' + pid, 'Iš nuotraukos', og.group(1), 'r')]
                spalvos_yra = ['p' + pid] if instock else []
    dyd = []                                   # (attr, value id, pavadinimas)
    for sm in re.finditer(r'<select[^>]*id="option_name-(\d+)"[^>]*>(.*?)</select>', h, re.S):
        if sm.group(1) not in DYDZIO_ATTR:
            continue
        for om in re.finditer(r'<option\s+value="(\d+)"[^>]*>([^<]*)', sm.group(2)):
            dyd.append((sm.group(1), om.group(1), H.unescape(om.group(2)).strip()))
    if not dyd:
        return {'pid': pid, 'spalvos': spalvos, 'spalvos_yra': spalvos_yra}
    vardai = {v: n for a, v, n in dyd}
    # turimi: schema.org variantai su InStock
    yra = {vardai[v] for k in instock for v in k if v in vardai}
    # išparduoti: out_of_stock_combinations
    attr, v0 = dyd[0][0], dyd[0][1]
    isp = set()
    nezinomi = set()
    r = uzklausa('https://www.silueta.lt/options/filter',
                 {'good_id': pid, 'name_id': attr, 'index': 1, 'value_id[]': [v0]})
    try:
        # EviShop čia grąžina ir NEPUBLIKUOTUS variantus - jų griso/v nėra, tokių dydžių neberodom (2026-12-31)
        kel = os.path.join(GRISO, pid + '.json')
        zinomi = {frozenset(p.split(':')[1] for p in k.split(',')) for k in json.load(open(kel, encoding='utf-8'))} if os.path.exists(kel) else set()
        for komb in json.loads(r).get('out_of_stock_combinations', []):
            if zinomi and frozenset(map(str, komb)) not in zinomi:
                continue
            for vid in komb:
                vid = str(vid)
                if vid in vardai:
                    continue
                z = zem.get(vid)
                if z and z[0] in DYDZIO_ATTR:
                    isp.add(z[1])
                elif not z:
                    nezinomi.add(vid)
    except Exception:
        pass
    visi = list(dict.fromkeys([n for a, v, n in dyd] + sorted(isp)))
    turimi = [n for n in visi if n in yra]
    # Nr. 5 paieška pagal dydį: turimų dydžių reikšmių numeriai (tie patys, kaip kategorijų filtre)
    turimi_id = sorted({v for a, v, n in dyd if n in yra}, key=int)
    return {'pid': pid, 'visi': visi, 'turimi': turimi, 'turimi_id': turimi_id, 'nezinomi': sorted(nezinomi),
            'spalvos': spalvos, 'spalvos_yra': spalvos_yra}


def rikiuoti(visi, zem_tvarka):
    def raktas(n):
        b = BRA.match(n)
        if b and b.group(2) in CUPS:
            return (0, int(b.group(1)), CUPS.index(b.group(2)), n)
        pirm = re.split(r'[ /(,-]', n.strip().upper())[0]
        if pirm in RAIDES:
            return (1, RAIDES.index(pirm), 0, n)
        sk = re.match(r'^(\d+(?:[.,]\d+)?)', n)
        if sk:
            return (2, float(sk.group(1).replace(',', '.')), 0, n)
        return (3, zem_tvarka.get(n, 9999), 0, n)
    return sorted(visi, key=raktas)


def diapazonas(visi):
    if len(visi) == 1:
        return visi[0]
    bra = [BRA.match(n) for n in visi]
    if all(bra) and all(c in CUPS for m in bra for c in (m.group(2), m.group(3)) if c):
        juostos = sorted({int(m.group(1)) for m in bra})
        kaus = sorted({c for m in bra for c in (m.group(2), m.group(3)) if c}, key=CUPS.index)
        j = str(juostos[0]) if len(juostos) == 1 else f'{juostos[0]}–{juostos[-1]}'
        k = kaus[0] if len(kaus) == 1 else f'{kaus[0]}–{kaus[-1]}'
        return f'{j} · {k}'
    return f'{visi[0]}–{visi[-1]}'


def likutis(visi, turimi):
    n, t = len(visi), len(turimi)
    if t == 0 or t == n:
        return None
    if t <= 2:                      # liko 1-2 dydžiai, o kitų nėra: visada parodyti, kurie
        return turimi
    if n >= 6 and t < n / 3:
        return 'n'
    return None


def spalvu_irasas(a, lentele):
    """Turimų spalvų value id sąrašas kortelei (visoms prekėms, turinčioms spalvos variantą; Vaiva 2026-12-12).
    Naujoms spalvoms lentelėje sukuriamas pasiūlymas (k=vardas/foto); k=ranka niekada neperrašoma."""
    spalvos = a.get('spalvos') or []
    if not spalvos:
        return None
    for v, n, f, attr in spalvos:
        if v not in lentele and attr == 'r':
            c = spalvu_kodai.is_nuotraukos(f, nuoga=True)
            lentele[v] = {'n': n, 'i': f, 'k': 'foto', 'a': 'x'}
            if c:
                lentele[v]['c'] = c
            continue
        if v not in lentele:
            p = spalvu_kodai.pasiulyti(n, f)
            if p:
                lentele[v] = p
        if v in lentele and attr != '156':
            lentele[v]['a'] = attr               # nuorodai: select[153]=...; 'x' - be pasirinkimo
    sar = [v for v in a.get('spalvos_yra', []) if v in lentele]
    return sar or None


GRISO = os.path.join(os.path.dirname(AUKSTAS), 'griso', 'v')


def papildyti_numerius(pid, h):
    """Nr. 17: turimų variantų numeriai (option_id) - kad išparduoti vėliau turėtų „Pranešti man“.
    Raktas: 'attr:val,attr:val' (pagal attr didėjančiai). Klausiam tik naujų - jų kas naktį mažai."""
    poros = []
    for blk in re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S):
        try:
            d = json.loads(blk)
        except Exception:
            continue
        for it in (d.get('@graph', [d]) if isinstance(d, dict) else d):
            if isinstance(it, dict) and it.get('@type') == 'Product':
                o = it.get('offers') or {}
                if str(o.get('availability', '')).endswith('InStock'):
                    pp = re.findall(r'select%5B(\d+)%5D=(\d+)', o.get('url', ''))
                    if pp:
                        poros.append(pp)
    if not poros:
        return 0
    kelias = os.path.join(GRISO, pid + '.json')
    v = json.load(open(kelias, encoding='utf-8')) if os.path.exists(kelias) else {}
    nauji = 0
    for pp in poros:
        rk = ','.join(a + ':' + b for a, b in sorted(pp, key=lambda x: int(x[0])))
        if rk in v:
            continue
        r = uzklausa('https://www.silueta.lt/options/filter',
                     {'good_id': pid, 'name_id': pp[-1][0], 'index': len(pp), 'value_id[]': [b for a, b in pp]})
        time.sleep(PAUZE)
        try:
            ch = json.loads(r).get('chosen_option') or []
        except Exception:
            ch = []
        if ch:
            v[rk] = int(ch[0])
            nauji += 1
    if nauji:
        os.makedirs(GRISO, exist_ok=True)
        json.dump(v, open(kelias, 'w', encoding='utf-8'), separators=(',', ':'), sort_keys=True)
    return nauji


GRISO_IMG = os.path.join(os.path.dirname(AUKSTAS), 'griso', 'img')


def papildyti_vaizdus(pid, h):
    """Nr. 17: spalvų langelių nuotraukos (reikšmė -> paveikslėlis). Kaupiam: kai spalva išparduodama,
    puslapyje jos nebelieka, o perbrauktam langeliui nuotrauka vis tiek reikalinga."""
    rado = {}
    for m in re.finditer(r'<a\s[^>]*class="value_image"[^>]*>', h):
        t = m.group(0)
        v = re.search(r'data-value_id="(\d+)"', t)
        u = re.search(r"background-image:\s*url\('([^']+)'\)", t)
        if v and u:
            rado[v.group(1)] = u.group(1)
    if not rado:
        return 0
    kelias = os.path.join(GRISO_IMG, pid + '.json')
    sena = json.load(open(kelias, encoding='utf-8')) if os.path.exists(kelias) else {}
    nauja = dict(sena)
    nauja.update(rado)
    if nauja == sena:
        return 0
    os.makedirs(GRISO_IMG, exist_ok=True)
    json.dump(nauja, open(kelias, 'w', encoding='utf-8'), separators=(',', ':'), sort_keys=True)
    return 1


def main():
    sl_kelias = os.path.join(AUKSTAS, 'spalvos.json')
    spalvu_lentele = json.load(open(sl_kelias, encoding='utf-8')) if os.path.exists(sl_kelias) else {}
    zem = zemelapis()
    zem_tvarka = {v[1]: v[2] for v in zem.values()}
    ist_kelias = os.path.join(AUKSTAS, 'istorija.json')
    istorija = json.load(open(ist_kelias, encoding='utf-8')) if os.path.exists(ist_kelias) else {}
    bandymas = len(sys.argv) > 1
    if bandymas:
        urls = sys.argv[1:]
    else:
        xml = uzklausa('https://www.silueta.lt/products.xml?locale=LT&offset=0&limit=5000') or ''
        urls = re.findall(r'<loc>([^<]+)</loc>', xml)
    rez, klaidos, nezinomi = {}, 0, set()
    turimi_id = {}                              # Nr. 5: prekė -> turimų dydžių reikšmių numeriai
    nauju_numeriu = 0
    pradzia = time.time()
    for nr, u in enumerate(urls, 1):
        if not bandymas and nr % 100 == 0:
            print(f'{nr}/{len(urls)} per {int(time.time() - pradzia) // 60} min.', flush=True)
        h = uzklausa(u)
        a = analizuoti(h, zem) if h else None
        time.sleep(PAUZE)
        if a is not None and not bandymas:
            try:
                nauju_numeriu += papildyti_numerius(a['pid'], h)
            except Exception:
                pass
            try:
                papildyti_vaizdus(a['pid'], h)
            except Exception:
                pass
        if a is None:
            klaidos += 1
            continue
        sp = spalvu_irasas(a, spalvu_lentele)
        if not a.get('visi'):
            if sp:
                rez[a['pid']] = {'s': sp}
            continue
        nezinomi |= set(a['nezinomi'])
        if a.get('turimi_id'):
            turimi_id[a['pid']] = [int(x) for x in a['turimi_id']]
        visi = rikiuoti(list(dict.fromkeys(istorija.get(a['pid'], []) + a['visi'])), zem_tvarka)
        istorija[a['pid']] = visi
        turimi = [n for n in visi if n in set(a['turimi'])]
        irasas = {'d': diapazonas(visi)}
        l = likutis(visi, turimi)
        if l:
            irasas['l'] = l
        if sp:
            irasas['s'] = sp
        rez[a['pid']] = irasas
        if bandymas:
            print(f"{a['pid']:>6} {u.rsplit('/', 1)[-1][:48]:48} | {irasas['d']:14} | "
                  f"{('Liko tik: ' + ', '.join(l)) if isinstance(l, list) else ('Liko nedaug dydžių' if l else '')}"
                  f" | dydžių {len(visi)}, turimi {len(turimi)}")
    json.dump(spalvu_lentele, open(sl_kelias, 'w', encoding='utf-8'), ensure_ascii=False, indent=0,
              sort_keys=True)
    if bandymas:
        json.dump(rez, open('dydziai-bandymas.json', 'w', encoding='utf-8'), ensure_ascii=False)
    else:
        json.dump(rez, open(os.path.join(AUKSTAS, 'dydziai.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, separators=(',', ':'))
        json.dump(istorija, open(ist_kelias, 'w', encoding='utf-8'), ensure_ascii=False)
        json.dump(turimi_id, open(os.path.join(os.path.dirname(AUKSTAS), 'paieska', 'turimi.json'), 'w',
                                  encoding='utf-8'), separators=(',', ':'), sort_keys=True)
    print(f'prekių: {len(urls)}, su dydžiais: {len(rez)}, klaidų: {klaidos}, nežinomų reikšmių: {len(nezinomi)}, '
          f'naujų variantų numerių: {nauju_numeriu}')


if __name__ == '__main__':
    main()
