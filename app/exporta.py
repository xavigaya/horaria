"""Descàrregues en Excel amb les dades de l'horari en curs, i la càrrega d'una descàrrega completa."""
import re

import openpyxl
from openpyxl.styles import Alignment

from . import carrecs, carrega, dades, desiderates, importa, regles, retocs, sense_grup, vistes
from .dades import CAMPS, Error
from .idiomes import marca, t

# Clau de cada llista → nom del full.
FULLS = {**importa.LLISTES, **marca({
    'assignacions': 'Assignacions', 'carrecs': 'Càrrecs', 'hores-grups': 'Hores per grup', 'hores-docents': 'Hores per docent',
    'franges': 'Franges', 'blocs': 'Blocs', 'desiderates': 'Desiderates', 'regles': 'Regles',
})}
# El nom de cada regla al full «Regles».
FORATS = marca('Hores lliures entre classes d\'un docent, màxim per setmana')
MINIM = marca('Hores de classe d\'un docent el dia que en té, mínim')
GUARDIES = marca('Docents de guàrdia a cada hora')
MAXIM = marca('Guàrdies d\'un docent a la setmana, màxim')
ESBARJO = marca('Sessions llargues amb l\'esbarjo al mig')
LIMIT = marca('Hores lliures que pot demanar cada docent, màxim')
REUNIO = marca('Reunió de departament')
VETADA = marca('Hora en què una matèria no es pot fer')
FIXA = marca('Reunió fixa')
TOTS = marca('Tot el professorat')
REGLES = (FORATS, MINIM, GUARDIES, MAXIM, ESBARJO, LIMIT, REUNIO, VETADA, FIXA)


def _estat(assignades, previstes, disponibles=None):
    if disponibles is not None and assignades > disponibles:
        return t('No hi caben')
    if previstes is None:
        return ''
    if assignades < previstes:
        return t('Falten {0}', previstes - assignades)
    return t('Sobren {0}', assignades - previstes) if assignades > previstes else t('Quadra')


def _taules(db):
    """Per a cada llista, les capçaleres i les files."""
    llistes, feina = dades.tot(db), carrega.tot(db)
    taules = {taula: ([dades.TITOLS[c] for c in camps], [[f[c] or '' for c in camps] for f in llistes[taula]])
              for taula, camps in CAMPS.items()}
    noms = regles.noms_docents(db)
    nom_grup, nom_materia = carrega.noms(db, 'grups'), carrega.noms(db, 'materies')
    # Les columnes de noms són només per llegir-les: en tornar a importar, manen els codis.
    taules['assignacions'] = (['Nom del grup', 'Nom de la matèria', *carrega.TITOLS, 'Nom del professorat'], [
        [nom_grup.get(a['grup'], a['grup']), nom_materia.get(a['materia'], a['materia']),
         a['grup'], a['materia'], a['profs'], a['hores'], a['repartiment'], a['alhora'], a['aula'],
         a['trimestre'] or '', regles.noms_de(a['profs'], noms)]
        for a in feina['assignacions']])
    taules['carrecs'] = ([*carrecs.TITOLS, 'Nom del professorat'], [
        [c['codi'], c['nom'], c['hores'], t(carrecs.TIPUS[c['tipus']]), regles.noms_de(c['codi'], noms)]
        for c in feina['carrecs']])
    taules['hores-grups'] = (['Grup', 'Nom', 'Bloc', 'Torn', 'Horari', 'Comença a primera', 'Aula', 'Assignades', 'Previstes', 'Caben', 'Estat',
                               'Desdoblament de'], [
        [g['codi'], g['nom'] or '', g['bloc'], t(carrega.NOMS_TORN[g['torn']]), f'{g["inici"]}–{g["final"]}',
         t('Sí') if g['primera'] else t('No'), g['aula'], g['assignades'], g['previstes'],
         g['disponibles'], _estat(g['assignades'], g['previstes'], g['disponibles']),
         ', '.join(g['origens'])]
        for g in feina['quadre']['grups']])
    taules['hores-docents'] = (['Docent', 'Nom', 'Departament', 'Classe', 'Càrrecs lectius', 'Previstes', 'Estat',
                                'Reunions', 'Altres de permanència', 'Guàrdies', 'Permanència', 'Màxim'], [
        [d['codi'], d['nom'], d['departament'] or '', d['assignades'], d['lectius'], d['previstes'],
         _estat(d['assignades'] + d['lectius'], d['previstes']), d['reunions'], d['altres'], d['guardies'],
         d['permanencia'], d['maxim_permanencia']]
        for d in feina['quadre']['docents']])
    taules['franges'] = (['Número', 'Inici', 'Final', 'Tipus'], [
        [f['num'], f['inici'], f['final'], t('Classe') if f['tipus'] == 'classe' else t('Esbarjo')] for f in feina['franges']])
    taules['blocs'] = (['Bloc'], [[b] for b in llistes['blocs']])
    taules['desiderates'] = (list(desiderates.TITOLS), desiderates.files(db))
    files = _regles(db)
    # Les reunions fixes porten, a més, les hores que duren; a «Valor», qui hi va.
    files = [f + [''] for f in files] + [
        [t(FIXA), '', r['nom'], t(regles.DIES[r['dia']]), next(x['inici'] for x in feina['franges'] if x['num'] == r['franja']),
         t(TOTS) if r['tots'] else ', '.join(r['docents']), r['durada']] for r in sense_grup.fixes(db)]
    taules['regles'] = (['Regla', 'Bloc', 'Matèria o departament', 'Dia', 'Inici', 'Valor', 'Hores', 'Nom de la matèria'],
                        [f + [nom_materia.get(f[2], f[2]) if f[0] == t(VETADA) else ''] for f in files])
    return taules


def _regles(db):
    """Les regles del centre, les reunions i les hores vetades a les matèries, una per fila."""
    generals = regles.regles(db)
    blocs = dades.blocs(db)
    inicis = {f['num']: f['inici'] for f in carrega.franges(db)}
    materies = {c for c, in db.execute('select codi from materies')}
    departaments = sense_grup.departaments(db)
    files = [[t(FORATS), '', '', '', '', generals['forats']],
             [t(MINIM), '', '', '', '', generals['minim']],
             [t(MAXIM), '', '', '', '', sense_grup.maxim(db)],
             [t(LIMIT), '', '', '', '', desiderates.limit(db)]]
    files += [[t(GUARDIES), b, '', '', '', sense_grup.demanades(db, b)] for b in blocs]
    files += [[t(ESBARJO), b, '', '', '', t('Sí') if regles.travessa_esbarjo(db, b) else t('No')] for b in blocs]
    files += [[t(REUNIO), '', r['departament'], t(regles.DIES[r['dia']]), inicis[r['franja']], '']
              for r in sense_grup.reunions(db) if r['departament'] in departaments]
    files += [[t(VETADA), '', materia, t(regles.DIES[dia]), inicis[franja], '']
              for materia, hores in sorted(regles.vetades(db).items()) if materia in materies
              for dia, franja in sorted(hores)]
    return files


def _restaura_regles(db, files):
    num_de = {f['inici']: f['num'] for f in carrega.franges(db)}
    dies = importa.accepta({dia: i for i, dia in enumerate(regles.DIES)})
    noms = importa.accepta({nom: nom for nom in REGLES})
    files = [{**f, 'Regla': noms.get(importa._capcalera(f['Regla']))} for f in files]

    def quan(f):
        dia = dies.get(importa._capcalera(f['Dia']))
        if dia is None or f['Inici'] not in num_de:
            raise Error(t('Full «Regles»: «{0} {1}» no és cap hora de la setmana.', f["Dia"], f["Inici"]))
        return dia, num_de[f['Inici']]

    valors = {f['Regla']: f['Valor'] for f in files}  # les que en tenen un de sol
    regles.desa_regles(db, {'forats': valors.get(FORATS, ''), 'minim': valors.get(MINIM, '')})
    if LIMIT in valors:
        desiderates.desa_limit(db, {'limit': valors[LIMIT]})
    vetades = {}
    for f in files:
        if f['Regla'] == GUARDIES:
            sense_grup.desa_guardies(db, {'bloc': f['Bloc'], 'docents': f['Valor'], 'maxim': valors.get(MAXIM, '')})
        elif f['Regla'] == ESBARJO:
            regles.desa_esbarjo(db, {'bloc': f['Bloc'], 'travessa': carrega.SI_NO.get(importa._capcalera(f['Valor'])) == '1'})
        elif f['Regla'] == REUNIO:
            dia, franja = quan(f)
            sense_grup.desa_reunio(db, {'departament': f['Matèria o departament'], 'dia': str(dia),
                                        'franja': str(franja)})
        elif f['Regla'] == FIXA:
            dia, franja = quan(f)
            tots = importa._capcalera(f['Valor']) in importa.accepta({TOTS: ''})
            sense_grup.desa_fixa(db, {'nom': f['Matèria o departament'], 'dia': dia, 'franja': franja,
                                      'durada': f.get('Hores', ''), 'tots': tots,
                                      'docents': [] if tots else carrega._separa(f['Valor'])})
        elif f['Regla'] == VETADA:
            vetades.setdefault(f['Matèria o departament'], []).append(list(quan(f)))
    for materia, hores in vetades.items():
        regles.desa_vetades(db, {'materia': materia, 'vetades': hores})


def _tria(db, llista, taula, claus):
    """Només les files demanades (les que es veuen a la pantalla) i en el mateix ordre."""
    if not isinstance(claus, list):
        raise Error(t('No sé quines files s\'han de descarregar.'))
    titols, files = taula
    # Cada fila es reconeix pel codi (o número) de la primera columna; les assignacions i els càrrecs, per l'identificador.
    amb_id = {'assignacions': carrega.assignacions, 'carrecs': carrecs.tots}.get(llista)
    ids = [a['id'] for a in amb_id(db)] if amb_id else [f[0] for f in files]
    per_clau = {str(i): fila for i, fila in zip(ids, files)}
    return titols, [per_clau[str(c)] for c in claus if str(c) in per_clau]


def excel(db, llista, claus=None):
    """Un Excel amb una llista, o amb totes si `llista` és 'tot'. Amb `claus`, només aquestes files."""
    if llista != 'tot' and llista not in FULLS:
        raise Error(t('Aquesta llista no existeix.'))
    taules = _taules(db)
    if claus is not None and llista != 'tot':
        taules[llista] = _tria(db, llista, taules[llista], claus)
    llibre = openpyxl.Workbook()
    llibre.remove(llibre.active)
    for clau in (FULLS if llista == 'tot' else [llista]):
        importa.escriu_full(llibre.create_sheet(t(FULLS[clau])), [t(x) for x in taules[clau][0]], taules[clau][1])
    if llista == 'tot':
        titols, sessions = vistes.llista_de_sessions(db)
        if sessions:
            importa.escriu_full(llibre.create_sheet(t('Horari')), [t(x) for x in titols], sessions)
    return importa.desa_llibre(llibre)


def problemes(db, bloc):
    """El que l'horari del bloc no compleix, tal com surt a «Retoca»."""
    h = retocs.Horari(db, bloc)
    files = [[', '.join(map(h.g, p['grups'])), ', '.join(p['docents']), p['text'],
              t('Desiderata no obligatòria') if p['lleu'] else t('Cal resoldre')] for p in h.pendents()]
    llibre = openpyxl.Workbook()
    llibre.remove(llibre.active)
    importa.escriu_full(llibre.create_sheet(t('Problemes pendents')), 
                        [t('Grups'), t('Docents'), t('Problema'), t('Importància')], files)
    return importa.desa_llibre(llibre)


def horari(db, bloc, vista, codi=''):
    """Les graelles de l'horari: la d'un codi, o un full per a cadascun si no se'n diu cap."""
    if vista not in vistes.VISTES:
        raise Error(t('Aquesta vista no existeix.'))
    triats = [codi] if codi else vistes.codis(db, bloc)[vista]
    if not triats:
        raise Error(t('Encara no hi ha cap horari generat d\'aquest bloc.'))
    llibre = openpyxl.Workbook()
    llibre.remove(llibre.active)
    noms = regles.noms_docents(db) if vista == 'docent' else {}
    nom_grup = carrega.noms(db, 'grups') if vista == 'grup' else {}
    for un in sorted(triats, key=lambda c: nom_grup.get(c, c).casefold()):
        titol = t(un) if vista == 'guardia' else f'{un} {noms[un]}' if un in noms else nom_grup.get(un, un)
        full = llibre.create_sheet(re.sub(r'[\\/*?:\[\]]', '-', titol)[:31])
        files = []
        for f in vistes.graella(db, bloc, vista, un)['files']:
            franja = f['franja']
            hora = f'{franja["inici"]}–{franja["final"]}'
            if franja['tipus'] != 'classe':
                files.append([hora] + [t('Esbarjo')] * len(regles.DIES))
            else:
                files.append([hora] + ['\n'.join(' / '.join(x for x in entrada if x) for entrada in casella)
                                       for casella in f['caselles']])
        importa.escriu_full(full, [t('Hora'), *map(t, regles.DIES)], files)
        full.column_dimensions['A'].width = 14
        for fila in full.iter_rows(min_row=2):
            for cella in fila:
                cella.alignment = Alignment(wrap_text=True, vertical='top')
    return importa.desa_llibre(llibre)


def importa_tot(db, contingut):
    """Carrega una descàrrega completa dins d'un horari nou i buit."""
    llibre = importa.obre_excel(contingut)
    # Pot ser fet en un altre idioma: els fulls i les columnes es busquen amb els noms de tots.
    clau_de = importa.accepta({nom: clau for clau, nom in FULLS.items()})
    fulls = {clau_de.get(importa._capcalera(f.title)): [list(x) for x in f.iter_rows(values_only=True)]
             for f in llibre.worksheets}
    if not all(taula in fulls for taula in CAMPS):
        raise Error(t('Aquest Excel no és una descàrrega completa d\'Horaria («Descarrega-ho tot»).'))

    catala = importa.accepta({titol: titol for titol in importa.TITOLS_EXCEL})

    def files(clau):
        """Les files d'un full, com a diccionaris segons la capçalera."""
        full = fulls.get(clau) or [[]]
        titols = [catala.get(importa._capcalera(titol), titol) for titol in full[0]]
        return [{titol: importa._text(v) for titol, v in zip(titols, fila)} for fila in full[1:]]

    if 'blocs' in fulls:
        noms = [f['Bloc'] for f in files('blocs') if f.get('Bloc')]
        with db:
            db.execute('delete from bloc')
            db.executemany('insert or ignore into bloc values(?)', [(n,) for n in noms])
    for taula in CAMPS:
        importa.importa_files(db, taula, fulls[taula])

    if 'franges' in fulls:
        tipus = importa.accepta({'Classe': 'classe', 'Esbarjo': 'esbarjo'})
        with db:
            db.execute('delete from franja')
        for f in files('franges'):
            carrega.desa_franja(db, {'num': f['Número'], 'inici': f['Inici'], 'final': f['Final'],
                                     'tipus': tipus.get(importa._capcalera(f['Tipus']))}, 'nova')
    if 'assignacions' in fulls:
        carrega.importa_files(db, fulls['assignacions'])
    if 'carrecs' in fulls:
        carrecs.importa_files(db, fulls['carrecs'])
    inicis = {f['inici']: f['num'] for f in carrega.franges(db)}
    finals = {f['final']: f['num'] for f in carrega.franges(db)}
    for f in files('hores-grups'):
        inici, _, final = f.get('Horari', '').partition('–')
        carrega.desa_previsio(db, {'tipus': 'grup', 'codi': f['Grup'], 'hores': f['Previstes'],
                                   'torn': carrega.TORNS_ESCRITS.get(importa._capcalera(f['Torn'])), 'aula': f.get('Aula', ''),
                                   'desde': inicis.get(inici, ''), 'fins': finals.get(final, ''),
                                   'primera': carrega.SI_NO.get(importa._capcalera(f.get('Comença a primera')), ''),
                                   'origens': f.get('Desdoblament de', '')})
    for f in files('hores-docents'):
        carrega.desa_previsio(db, {'tipus': 'docent', 'codi': f['Docent'], 'hores': f['Previstes']})
    if 'desiderates' in fulls:
        desiderates.restaura(db, fulls['desiderates'])
    if 'regles' in fulls:
        _restaura_regles(db, files('regles'))
