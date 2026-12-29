"""Diverses propostes d'horari per triar-ne una. Es generen totes de cop i no canvien res fins que se'n posa una.

L'horari que hi havia també hi surt, com a primera de la llista: així es pot comparar i tornar-hi.
"""
import json
import secrets
import sqlite3
from contextlib import closing

from . import anterior, carrega, desiderates, retocs, sense_grup
from .dades import Error
from .idiomes import t

MAXIM = 5


def _signatura(sessions):
    """On és cada classe, per saber si dos horaris són el mateix."""
    return sorted(map(list, (s[1:9] for s in sessions)))


def diferents(horaris):
    """Els horaris, sense els que surten repetits."""
    vistos = []
    return [h for h in horaris if (s := _signatura(h['sessio'])) not in vistos and not vistos.append(s)]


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


def prepara(db, bloc, horaris):
    """[(horari, resum)] de l'horari d'ara, si n'hi ha, i de cada un dels nous. No canvia res."""
    d_ara = anterior.d_ara(db, bloc)
    tots = ([d_ara] if d_ara['generat'] else []) + horaris
    resultat = []
    with closing(sqlite3.connect(':memory:')) as prova:  # es posen un per un en una còpia, i es mira com queden
        db.backup(prova)
        for horari in tots:
            with prova:
                anterior.posa(prova, horari)
            resultat.append((horari, {'abans': horari is d_ara, **_resum(prova, [g[0] for g in horari['generat']])}))
    return resultat


def desa(db, preparades, empremta):
    """Substitueix les propostes que hi havia. Qui la crida confirma els canvis.

    Els identificadors no es repeteixen: qui encara vegi les velles a la pantalla no en pot triar una de nova per error.
    """
    db.execute('delete from proposta')
    db.executemany('insert into proposta values(?,?,?,?)',
                   [(secrets.token_hex(8), json.dumps(horari, ensure_ascii=False), json.dumps(resum), empremta) for horari, resum in preparades])


def llista(db, bloc, empremta):
    """Les propostes on surt aquest bloc, o None. `empremta` diu, d'un bloc o de tots, amb quines dades es generaria ara."""
    files = db.execute('select id, contingut, resum, empremta from proposta order by rowid').fetchall()
    if not files:
        return None
    horaris = [json.loads(f[1]) for f in files]
    blocs = sorted({g[0] for h in horaris for g in h['generat']})
    if bloc not in blocs:
        return None
    abast = horaris[0]['bloc']
    ara = _signatura(anterior.d_ara(db, abast)['sessio'])
    return {'blocs': blocs, 'valides': files[-1][3] == empremta(db, abast),
            'files': [{'id': f[0], 'quan': h['generat'][0][1], 'en_us': _signatura(h['sessio']) == ara, **json.loads(f[2])}
                      for f, h in zip(files, horaris)]}


def tria(db, ident, empremta):
    """Posa una proposta. L'horari que hi havia passa a ser l'anterior."""
    with db:
        db.execute('begin immediate')
        fila = db.execute('select contingut, empremta from proposta where id=?', (ident,)).fetchone()
        if not fila:
            raise Error(t('Aquesta proposta ja no hi és: se n\'han generat de noves.'))
        horari = json.loads(fila[0])
        if fila[1] != empremta(db, horari['bloc']):
            raise Error(t('Les dades han canviat des que es van fer les propostes. Torna-les a generar.'))
        anterior.posa(db, horari)
    return {'blocs': [g[0] for g in horari['generat']]}
