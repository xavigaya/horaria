"""Diverses propostes d'horari per triar-ne una. Es generen totes de cop i no canvien res fins que se'n posa una.

L'horari que hi havia també hi surt, com a primera de la llista: així es pot comparar i tornar-hi.
"""
import hashlib
import json
import secrets
import sqlite3
from contextlib import closing

from . import anterior, carrega, desiderates, plantejament, retocs, sense_grup
from .dades import Error
from .idiomes import t

MAXIM = 5
# Les que se substitueixen en fer-ne de noves per a un bloc, o per a tots si no se'n diu cap.
SOLAPADES = 'where ? is null or bloc is null or bloc=?'


def _signatura(horari):
    """On és cada classe i cada càrrec posat a mà, per saber si dos horaris són el mateix."""
    return sorted(list(s[1:9]) for s in horari['sessio']), sorted(list(c[1:]) for c in horari['carrec_fix'])


def diferents(horaris):
    """Els horaris, sense els que surten repetits."""
    vistos = []
    return [h for h in horaris if (s := _signatura(h)) not in vistos and not vistos.append(s)]


def _resum(db, blocs):
    """Com és de bo l'horari desat d'aquests blocs. En tot, com menys, millor."""
    seus = [s for s in db.execute('select bloc, profs from sessio') if s[0] in blocs]
    docents = {p for _, profs in seus for p in carrega._separa(profs)}
    dels_blocs = [retocs.Horari(db, b) for b in blocs]
    greus = {p['text'] for h in dels_blocs for p in h.pendents() if not p['lleu']}
    return {'incompleixen': desiderates.sense_complir(db, docents),
            'buides': sum(len(dels_blocs[0].hores_buides(p)) for p in docents) if dels_blocs else 0,
            'guardies': sum(1 for b, _, _ in sense_grup.reparteix(db)[1] if b in blocs),
            'problemes': len(greus)}


def _resums(db, horaris):
    """El resum de cada horari, amb les regles, les guàrdies i els altres blocs tal com són ara. No canvia res."""
    with closing(sqlite3.connect(':memory:')) as prova:  # es posen un per un en una còpia, i es mira com queden
        db.backup(prova)
        for horari in horaris:
            with prova:
                anterior.posa(prova, horari)
            yield _resum(prova, _blocs(horari))


def _blocs(horari):
    return [g[0] for g in horari['generat']]


def _origen(horari):
    """Amb quines dades i opcions es va fer cada bloc. Dos horaris iguals poden no estar igual d'al dia."""
    return sorted([bloc, sense_forats, empremta] for bloc, _, sense_forats, empremta, _ in horari['generat'])


def _empremta(db, bloc):
    try:
        return plantejament.empremta(plantejament.problema(db, bloc))
    except Error:  # ja no es podria generar: per exemple, s'han tret totes les seves assignacions
        return None


def _clau(horari):
    """Per saber si l'horari d'ara encara és el que es veia en confirmar."""
    return hashlib.sha256(json.dumps([_signatura(horari), _origen(horari)]).encode()).hexdigest()


def _es_perd(d_ara, horari, desats):
    """El que cal confirmar abans de posar un horari: els blocs que es quedarien sense, i els que tenen retocs no desats."""
    desat = _signatura(d_ara) in [_signatura(h) for h in desats]  # si és a la llista, s'hi pot tornar
    return {'sense': [b for b in _blocs(d_ara) if b not in _blocs(horari)],
            'retocats': [] if desat else [g[0] for g in d_ara['generat'] if g[4]]}


def desa(db, bloc, horaris, empremta):
    """Substitueix les propostes que hi havia d'aquest bloc, o totes si `bloc` és None. La primera és l'horari d'ara, si n'hi ha. Qui la crida confirma els canvis.

    Els identificadors no es repeteixen: qui encara vegi les velles a la pantalla no en pot triar una de nova per error.
    """
    db.execute('delete from proposta ' + SOLAPADES, (bloc, bloc))
    d_ara = anterior.d_ara(db, bloc)
    db.executemany('insert into proposta values(?,?,?,?,?)',
                   [(secrets.token_hex(8), bloc, json.dumps(horari, ensure_ascii=False), int(horari is d_ara), empremta)
                    for horari in ([d_ara] if d_ara['generat'] else []) + horaris])


def retocats(db, bloc):
    """Els retocs fets a mà que només guarda una proposta, i que es perdrien en generar-ne de noves.

    Retorna de quins blocs són i quines propostes els guarden (`claus`), per saber si el que es va confirmar encara val.
    """
    perduts, claus = set(), []
    for ident, contingut in db.execute('select id, contingut from proposta ' + SOLAPADES, (bloc, bloc)).fetchall():
        horari = anterior.vigent(db, json.loads(contingut))
        if _signatura(horari) != _signatura(anterior.d_ara(db, horari['bloc'])):
            retocats_aqui = {g[0] for g in horari['generat'] if g[4]}
            perduts |= retocats_aqui
            claus += [ident] if retocats_aqui else []
    return {'blocs': sorted(perduts), 'claus': sorted(claus)}


def comprova_confirmats(db, bloc, confirmats):
    """Atura-ho si es perdrien uns retocs que no s'han confirmat: una altra pestanya ho pot haver canviat."""
    if not set(retocats(db, bloc)['claus']) <= set(confirmats):
        raise Error(t('Mentrestant l\'horari ha canviat i ja no és el que veies. Torna-ho a mirar.'))


def llista(db, bloc, empremta):
    """Les propostes on surt aquest bloc, o None. `empremta` diu, d'un bloc o de tots, amb quines dades es generaria ara."""
    files = db.execute('select id, contingut, abans, empremta from proposta where bloc is null or bloc=? order by rowid', (bloc,)).fetchall()
    if not files:
        return None
    horaris = [anterior.vigent(db, json.loads(f[1])) for f in files]
    blocs = sorted({b for h in horaris for b in _blocs(h)})
    generats = sorted({b for f, h in zip(files, horaris) if not f[2] for b in _blocs(h)})  # sense els que ja no tenen classes
    abast = horaris[0]['bloc']
    d_ara = anterior.d_ara(db, abast)
    ara = _signatura(d_ara), _origen(d_ara)
    empremtes = {b: _empremta(db, b) for b in blocs}
    return {'blocs': generats, 'clau': _clau(d_ara), 'valides': files[-1][3] == empremta(db, abast),
            'files': [{'id': f[0], 'abans': bool(f[2]), 'quan': h['generat'][0][1], 'en_us': (_signatura(h), _origen(h)) == ara,
                       'es_perd': _es_perd(d_ara, h, horaris), 'falten': [b for b in generats if b not in _blocs(h)],
                       'antiga': any(g[3] != empremtes[g[0]] for g in h['generat']), **resum}  # feta amb unes altres dades
                      for f, h, resum in zip(files, horaris, _resums(db, horaris))]}


def tria(db, ident, clau, empremta):
    """Posa una proposta. L'horari que hi havia passa a ser l'anterior.

    `clau` és la de l'horari que es veia en triar-la. Si mentrestant ha canviat, no es fa: es podria perdre el que hi ha de nou.
    """
    with db:
        db.execute('begin immediate')
        fila = db.execute('select contingut, empremta from proposta where id=?', (ident,)).fetchone()
        if not fila:
            raise Error(t('Aquesta proposta ja no hi és: se n\'han generat de noves.'))
        horari = json.loads(fila[0])
        if fila[1] != empremta(db, horari['bloc']):
            raise Error(t('Les dades han canviat des que es van fer les propostes. Torna-les a generar.'))
        d_ara = anterior.d_ara(db, horari['bloc'])
        if _clau(d_ara) != clau:
            raise Error(t('Mentrestant l\'horari ha canviat i ja no és el que veies. Torna-ho a mirar.'))
        anterior.posa(db, horari)
    return {'blocs': _blocs(horari), 'anterior': bool(d_ara['generat'])}
