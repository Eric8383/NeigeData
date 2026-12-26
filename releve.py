#!/usr/bin/env python3
"""Historique de neige par secteur pour l'appli et le widget « Observation neige ».

Trois choses bien séparées, jamais mélangées :
  m : MESURÉ, relevés du réseau nivo-météorologique de Météo-France (Licence Ouverte 2.0), station la plus proche ;
  e : ESTIMÉ, modèles météo via Open-Meteo (CC BY 4.0), au point exact du secteur ;
  f : PRÉVU maintenant, 10 jours ;
  p : PRÉVU AVANT, la prévision telle qu'elle était 1, 3 et 7 jours avant (gardée depuis le premier passage).

Garde 5 ans. Au premier passage, remplit 18 mois en arrière. Rien n'est inventé : une donnée absente reste null.
"""
import csv, datetime as dt, gzip, io, json, math, os, re, sys, time, traceback, urllib.request, zoneinfo

FICHIER = 'neige.json'
GARDE_ANS, REMPLIS_MOIS, KM_MAX = 5, 18, 25
SECTEURS = [
    dict(id='pas', nom='Pas de la Case', lat=42.542, lon=1.733, alt=2085),
    dict(id='cab', nom='La Cabanasse', lat=42.497, lon=2.106, alt=1500),
    dict(id='bol', nom='Bolquère', lat=42.503, lon=2.064, alt=1610),
    dict(id='fon', nom='Font-Romeu', lat=42.505, lon=2.039, alt=1800),
    dict(id='var', nom='Vars', lat=44.574, lon=6.680, alt=1850),
    dict(id='cha', nom='Chamonix', lat=45.924, lon=6.869, alt=1035),
]
JOURNAL = []
PARIS = zoneinfo.ZoneInfo('Europe/Paris')
AUJ = dt.datetime.now(PARIS).date()


def dire(*a):
    t = ' '.join(str(x) for x in a)
    print(t, flush=True)
    JOURNAL.append(t)


def lire(url, essais=3):
    for k in range(essais):
        try:
            q = urllib.request.Request(url, headers={'User-Agent': 'NeigeData (usage personnel, github.com/Eric8383/NeigeData)'})
            with urllib.request.urlopen(q, timeout=90) as r:
                return r.read()
        except Exception as e:
            dire('  échec', k + 1, url[:120], e)
            time.sleep(4 * (k + 1))
    return None


def nombre(x):
    try:
        v = float(str(x).replace(',', '.'))
    except ValueError:
        return None
    return None if math.isnan(v) or v <= -99 or v >= 9999 else v


def km(a, b, c, d):
    r = math.radians
    h = math.sin(r(c - a) / 2) ** 2 + math.cos(r(a)) * math.cos(r(c)) * math.sin(r(d - b) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


# ---------- Mesuré : Météo-France ----------
def table(octets, nom):
    if octets[:2] == b'\x1f\x8b':
        octets = gzip.decompress(octets)
    try:
        t = octets.decode('utf-8-sig')
    except UnicodeDecodeError:
        t = octets.decode('latin-1')
    sep = max(';,\t|', key=t.split('\n', 1)[0].count)
    L = list(csv.DictReader(io.StringIO(t), delimiter=sep))
    dire(f'  {nom} : {len(L)} lignes, colonnes', list(L[0]) if L else '?')
    if L:
        dire('   exemple', {k: v for k, v in L[-1].items() if v not in ('', None)})
    return L


def colonne(L, *motifs):
    for m in motifs:
        for c in (L[0] if L else {}):
            if c and re.fullmatch(m, c.strip(), re.I):
                return c
    return None


def lire_stations(r, stations):
    o = lire(r['url'])
    if not o:
        return
    if o.lstrip()[:1] == b'{':
        F = json.loads(o)['features']
        dire('   exemple', F[0])
        for f in F:
            p, g = {k.lower(): v for k, v in f['properties'].items()}, f['geometry']['coordinates']
            i = str(p.get('id') or p.get('numer_sta') or p.get('id_omm') or '').strip().zfill(5)
            alt = nombre(p.get('altitude') or p.get('alti')) or (g[2] if len(g) > 2 else None)
            stations.setdefault(i, dict(nom=p.get('nom') or p.get('nom_usuel') or i, lat=g[1], lon=g[0], alt=alt))
        return
    L = table(o, 'liste des stations')
    ci = colonne(L, r'id_?omm|numer_sta|id', r'id.*|num.*|code.*')
    cn = colonne(L, r'nom(_usuel)?', r'nom.*|name|station')
    ca, co, ch = colonne(L, r'lat.*'), colonne(L, r'lon.*'), colonne(L, r'alt.*')
    for l in L:
        if nombre(l[ca]) is not None:
            stations[l[ci].strip().zfill(5)] = dict(nom=l[cn].strip(), lat=nombre(l[ca]), lon=nombre(l[co]), alt=nombre(l[ch]) if ch else None)


def mesures(debut):
    j = lire('https://www.data.gouv.fr/api/1/datasets/archive-reseau-nivo-meteorologique/')
    if not j:
        return {}
    R = json.loads(j)['resources']
    dire('Météo-France :', len(R), 'fichiers')
    stations, obs = {}, []
    for r in R:
        t = (r.get('title') or '') + ' ' + (r.get('url') or '')
        an = re.search(r'nivo_(\d{4})', t)
        if an and int(an.group(1)) >= debut.year:
            o = lire(r['url'])
            if o:
                dire('  fichier', r['url'], 'modifié', r.get('last_modified'))
                obs += table(o, an.group(0))
        elif not an:
            dire('  autre fichier :', r.get('title'), r.get('url'))
            if re.search(r'poste|station', t, re.I) and not re.search(r'\.pdf', t, re.I):
                try:
                    lire_stations(r, stations)
                except Exception as x:
                    dire('   liste illisible', type(x).__name__, x)
    if not obs:
        return {}
    ci = colonne(obs, 'numer_sta', 'geo_id_wmo', r'id.*sta.*|.*omm.*|id.*|num.*')
    cd = colonne(obs, 'validity_time', 'date', r'.*date.*|.*time.*')
    ch = colonne(obs, 'ht_neige', 'HTN', r'HNEige', r'.*neige_tot.*')
    cn = colonne(obs, 'ssfrai', r'NIVneige', r'.*frai.*')
    cp = colonne(obs, 'perssfrai', r'per.*frai.*')
    cla, clo, cal, cno = colonne(obs, r'lat.*'), colonne(obs, r'lon.*'), colonne(obs, 'haut_sta', r'alt.*'), colonne(obs, r'nom.*|name.*')
    dire('colonnes retenues : station', ci, 'date', cd, 'hauteur', ch, 'fraîche', cn, 'période', cp, '| lat', cla, 'lon', clo, 'alt', cal, 'nom', cno)
    par, periodes, heures = {}, {}, {}
    vmax = max((nombre(l[ch]) or 0) for l in obs)
    f = 100 if vmax < 15 else 1
    dire('hauteur maximale lue', vmax, '-> unité', 'm' if f == 100 else 'cm')
    for l in obs:
        i, d = str(l[ci]).strip().zfill(5), re.sub(r'\D', '', l[cd])[:12]
        if len(d) < 10:
            continue
        jour, heure = f'{d[:4]}-{d[4:6]}-{d[6:8]}', int(d[8:10])
        h, n = nombre(l[ch]), nombre(l[cn]) if cn else None
        per = nombre(l[cp]) if cp else None
        periodes[per] = periodes.get(per, 0) + 1
        if cla and i not in stations and nombre(l[cla]) is not None:
            stations[i] = dict(nom=(l[cno] if cno else i), lat=nombre(l[cla]), lon=nombre(l[clo]), alt=nombre(l[cal]) if cal else None)
        if h is not None and h < 0:
            h = None
        if n is not None and n < 0:
            n = None
        if h is None and n is None:
            continue
        par.setdefault(i, {}).setdefault(jour, []).append((d, h, n, abs(per) / 10 if per else None))
        heures[(heure, per)] = heures.get((heure, per), 0) + 1
    # par jour : dernière hauteur lue ; neige fraîche = somme des relevés du jour, dont les périodes se suivent
    # (matin : depuis la veille ; après-midi : depuis le matin). Si les périodes dépassent 26 h : le relevé le plus long.
    for i in par:
        for jour, O in par[i].items():
            O = [o for k, o in enumerate(sorted(O)) if o[0] not in {x[0] for x in sorted(O)[:k]}]
            H = [o[1] for o in O if o[1] is not None]
            N = [(o[3] or 0, o[2]) for o in O if o[2] is not None]
            n = None if not N else sum(x[1] for x in N) if sum(x[0] for x in N) <= 26 else max(N)[1]
            par[i][jour] = (0, round(H[-1] * f, 1) if H else None, None if n is None else round(n * f, 1))
    dire('heures UTC et périodes (1/10 h) :', sorted(heures.items(), key=lambda x: -x[1])[:12])
    dire('périodes de neige fraîche :', sorted(periodes.items(), key=lambda x: -x[1])[:6])
    dire(len(par), 'stations avec relevés,', len(stations), 'stations situées')
    out = {}
    for s in SECTEURS:
        C = []
        for i, jours in par.items():
            st = stations.get(i)
            if not st or st['lat'] is None:
                continue
            dist = km(s['lat'], s['lon'], st['lat'], st['lon'])
            avec = sorted(j for j in jours if jours[j][1] is not None)
            if dist > KM_MAX or not avec:
                continue
            C.append((dist + abs((st['alt'] or s['alt']) - s['alt']) / 100, i, st, round(dist, 1), len(avec), avec[-1]))
        C.sort(key=lambda c: c[0])
        dire(s['nom'], ':', '; '.join(f"{c[2]['nom']} ({c[1]}, {c[2]['alt']} m, {c[3]} km, {c[4]} jours, dernier {c[5]})" for c in C[:7]) or 'aucune station')
        # 4 stations les plus proches, plus la plus proche qui relève en ce moment ; chacune sa série, jamais mélangées
        B = [c for c in C if c[4] >= 30]
        frais = (AUJ - dt.timedelta(days=10)).isoformat()
        B = B[:4] + [c for c in B[4:] if c[5] >= frais][:0 if any(c[5] >= frais for c in B[:4]) else 1]
        out[s['id']] = [dict(id=i, nom=beau(st['nom']), alt=round(st['alt'] or 0), km=dist, dernier=der,
                             j={j: [v[1], v[2]] for j, v in sorted(par[i].items()) if j >= debut.isoformat()})
                        for _, i, st, dist, nb, der in B]
    return out


# ---------- Estimé et prévu : Open-Meteo, avec un calcul de neige réglé sur les mesures ----------
# La « neige tombée » brute d'Open-Meteo ne donne que 45 % de ce que mesurent les stations (2 509 cm contre 5 633,
# 15 stations, 1 432 jours, juin 2025 à décembre 2026). Calcul retenu, à partir de la pluie/neige et de la température
# heure par heure à l'altitude du lieu : 5 735 cm sur les mêmes jours. Hauteur au sol : écart moyen 35 cm (42 pour le modèle brut).
POINTS = '&'.join(f"{k}=" + ','.join(str(s[c]) for s in SECTEURS) for k, c in (('latitude', 'lat'), ('longitude', 'lon'), ('elevation', 'alt')))
HEURES = '&hourly=temperature_2m,precipitation&timezone=Europe%2FParis'


def part_neige(t, seuil=0.5):
    return max(0.0, min(1.0, (seuil + 1 - t) / 2))


def volume(t):   # cm de neige fraîche pour 1 mm d'eau : plus légère quand il fait froid
    return 1.0 if t > -1 else 1.25 if t > -5 else 1.6


def meteo(url, etats):
    """Par secteur : {jour: [neige tombée cm, hauteur au sol à midi cm, min, max]} ; etats[i][jour] = manteau à minuit."""
    o = lire(url)
    if not o:
        return None, None
    X, out = json.loads(o), {}
    for s, x in zip(SECTEURS, X):
        h, r, E = x['hourly'], {}, etats.setdefault(s['id'], {})
        J = sorted({q[:10] for q in h['time']})
        W, H = E.get(J[0], (0.0, 0.0))
        for k, j in enumerate(J):
            E[j] = (round(W, 2), round(H, 2))
            T, P, n, midi = [], h['precipitation'][k * 24:k * 24 + 24], 0.0, None
            for q in range(24):
                t = h['temperature_2m'][k * 24 + q] if k * 24 + q < len(h['temperature_2m']) else None
                p = (P[q] or 0) if q < len(P) else 0
                if t is not None:
                    T.append(t)
                    n += p * part_neige(t) * volume(t)
                    f = p * part_neige(t, 1.0)
                    W, H = W + f, H + f * volume(t)
                    if W > 0:                                      # fonte (2 mm par degré et par jour) puis tassement
                        m = min(W, max(0, t) * 2 / 24)
                        H, W = H * (1 - m / W), W - m
                        if W > .01 and H > .01:
                            d = W / H * 100
                            d = max(d, d + (300 - d) * (1 - math.exp(-1 / 960)))
                            H = W / d * 100
                        else:
                            W = H = 0.0
                if q == 12:
                    midi = H
            r[j] = [round(n, 1), round(midi, 1), round(min(T), 1), round(max(T), 1)] if T else [None] * 4
        out[s['id']] = r
    return out, X


NOMS = {'PORTE-PUYMORENS': 'Porté-Puymorens', 'AX SAQUET': 'Ax, le Saquet', 'Beille': 'Plateau de Beille', 'FONT-ROMEU-GALINERA': 'Font-Romeu, Gallinera',
        'ST PIERRE DELS FORCATS': "Saint-Pierre-dels-Forcats", 'FORMIGUERE': 'Formiguères', 'VARS_NIVO': 'Vars, domaine', 'RISOUL_NIVO': 'Risoul',
        'LES ORRES_NIVO': 'Les Orres', 'CEILLAC_NIVO': 'Ceillac', 'CHAMONIX-OBS': 'Chamonix, ville', 'LA FLEGERE': 'La Flégère', 'Lognan': 'Lognan, Grands Montets'}


def beau(n):
    return NOMS.get(n) or n.replace('_NIVO', '').replace('_', ' ').strip().title()


def main():
    ancien = json.load(open(FICHIER, encoding='utf-8')) if os.path.exists(FICHIER) else {'secteurs': {}}
    if ancien.get('format') != 2:                          # changement de calcul : estimations refaites, mesures gardées
        for v in ancien['secteurs'].values():
            v['e'], v['p'] = {}, {}
    limite = AUJ - dt.timedelta(days=round(365.25 * GARDE_ANS))
    m = AUJ.year * 12 + AUJ.month - 1 - REMPLIS_MOIS
    debut = dt.date(m // 12, m % 12 + 1, min(AUJ.day, 28))
    debut = min([debut] + [dt.date.fromisoformat(min(s['e'])) for s in ancien['secteurs'].values() if s.get('e')])
    debut = max(debut, limite)
    dire('Passage du', dt.datetime.now(PARIS).strftime('%d/%m/%Y %H:%M'), '- historique depuis', debut)
    S = {}
    for s in SECTEURS:
        v = ancien['secteurs'].get(s['id']) or {}
        S[s['id']] = dict(nom=s['nom'], alt=s['alt'], e=dict(v.get('e') or {}), p=dict(v.get('p') or {}), m=[])
    erreurs = []
    etats = {i: {j: tuple(v) for j, v in ((ancien['secteurs'].get(i) or {}).get('etat') or {}).items()} for i in S}
    # 1. remplissage des jours manquants (premier passage : 18 mois), par tranches de 6 mois
    hier = AUJ - dt.timedelta(days=1)
    tous = (debut + dt.timedelta(days=i) for i in range((hier - debut).days + 1))
    a = next((d for d in tous if any(d.isoformat() not in S[i]['e'] for i in S)), None)
    while a and (hier - a).days >= 13:
        b = min(a + dt.timedelta(days=182), hier)
        r, _ = meteo(f'https://historical-forecast-api.open-meteo.com/v1/forecast?{POINTS}{HEURES}&start_date={a}&end_date={b}', etats)
        if not r:
            erreurs.append(f'archives du {a} au {b} illisibles')
            break
        for i in r:
            S[i]['e'].update(r[i])
        dire('Open-Meteo, archives', a, 'à', b, ':', len(r['pas']), 'jours')
        if b >= hier:
            break
        a = b                                                  # un jour de recouvrement : le manteau repart de l'état gardé
        time.sleep(2)
    # 2. les 10 derniers jours et la prévision à 10 jours
    r, X = meteo(f'https://api.open-meteo.com/v1/forecast?{POINTS}{HEURES}&current=temperature_2m&daily=precipitation_probability_max,wind_gusts_10m_max,precipitation_sum&past_days=10&forecast_days=11', etats)
    if not r:
        erreurs.append('prévision Open-Meteo illisible')
        for i in S:
            S[i]['f'], S[i]['t'] = (ancien['secteurs'].get(i) or {}).get('f') or {}, None
    else:
        for i, x in zip(r, X):
            q = {j: [x['daily'][c][k] for c in ('precipitation_probability_max', 'wind_gusts_10m_max', 'precipitation_sum')] for k, j in enumerate(x['daily']['time'])}
            S[i]['t'], S[i]['f'] = x.get('current', {}).get('temperature_2m'), {}
            for j, v in r[i].items():
                k = (dt.date.fromisoformat(j) - AUJ).days
                if k < 0:
                    S[i]['e'][j] = v
                else:
                    S[i]['f'][j] = v + q[j]
                    if k in (1, 3, 7) and v[0] is not None:
                        S[i]['p'].setdefault(j, {}).setdefault(str(k), v[0])   # la première prévision du jour
    for i in S:
        S[i]['etat'] = {j: etats[i][j] for j in sorted(etats[i]) if (AUJ - dt.timedelta(days=25)).isoformat() <= j <= AUJ.isoformat()}
    # 3. les vrais relevés
    try:
        M = mesures(debut)
    except Exception:
        M = {}
        dire('ERREUR relevés Météo-France\n' + traceback.format_exc())
    if not M:
        erreurs.append('relevés Météo-France non lus')
    for i in S:
        vieux = ancien['secteurs'].get(i) or {}
        neuves = M.get(i) or []
        vieilles = {x['id']: x for x in vieux.get('m') or [] if isinstance(x, dict)}
        for x in neuves:                                   # garde les jours déjà lus que Météo-France aurait retirés
            x['j'] = dict(sorted({**(vieilles.get(x['id']) or {}).get('j', {}), **x['j']}.items()))
        S[i]['m'] = neuves or list(vieilles.values())
        for x in S[i]['m']:
            x['j'] = {j: v for j, v in x['j'].items() if j >= limite.isoformat()}
        for c in 'ep':
            S[i][c] = {j: v for j, v in sorted(S[i][c].items()) if j >= limite.isoformat()}
        dire(S[i]['nom'], ':', len(S[i]['e']), 'jours estimés, dernier', list(S[i]['e'].items())[-1:], '; mesurés', [(x['nom'], len(x['j']), list(x['j'].items())[-1:]) for x in S[i]['m']])
    if not all(S[i]['e'] for i in S):
        dire('ÉCHEC : pas de données estimées, fichier précédent gardé.', erreurs)
        return 1
    d = dict(format=2, maj=dt.datetime.now(PARIS).isoformat(timespec='minutes'), debut=min(min(S[i]['e']) for i in S), erreurs=erreurs,
             legende=dict(e='estimé (Open-Meteo, calcul réglé sur les stations) : [neige tombée cm, hauteur au sol cm, température min °C, max °C]', f='prévu : idem + [probabilité de précipitations %, rafales km/h, précipitations mm]',
                          m='mesuré Météo-France, par station : jour -> [hauteur au sol cm, neige fraîche du jour cm]', p='prévu 1, 3 et 7 jours avant : cm'),
             sources='Météo-France, réseau nivo-météorologique (Licence Ouverte 2.0) ; Open-Meteo (CC BY 4.0)', secteurs=S)
    json.dump(d, open(FICHIER, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    # petit fichier pour le widget : 10 jours avant et après, et la station qui relève en ce moment (moins de 10 jours)
    frais, R = (AUJ - dt.timedelta(days=10)).isoformat(), {}
    for i in S:
        A = [x for x in S[i]['m'] if any(v[0] is not None and j >= frais for j, v in x['j'].items())]
        def court(x):
            if not x:
                return None
            j = max(j for j, v in x['j'].items() if v[0] is not None)
            return dict(nom=x['nom'], alt=x['alt'], km=x['km'], jour=j, h=x['j'][j][0], n={k: v[1] for k, v in x['j'].items() if k >= frais and v[1] is not None})
        pres, loin = next((x for x in A if x['km'] <= 10), None), next((x for x in A if x['km'] > 10), None)
        R[i] = dict(t=S[i]['t'], pres=court(pres), loin=None if pres else court(loin),
                    j={j: v[:4] for j, v in list(S[i]['e'].items())[-10:] + list(S[i]['f'].items())})
        dire('  widget', S[i]['nom'], json.dumps(R[i], ensure_ascii=False)[:420])
    json.dump(dict(format=2, maj=d['maj'], secteurs=R), open('resume.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    dire('Écrit :', os.path.getsize(FICHIER) // 1024, 'Ko. Erreurs :', erreurs or 'aucune')
    return 0


if __name__ == '__main__':
    try:
        code = main()
    except Exception:
        dire(traceback.format_exc())
        code = 1
    open('journal.txt', 'w', encoding='utf-8').write('\n'.join(JOURNAL) + '\n')
    sys.exit(code)
