"""Parla amb el FET: li escriu el problema, l'executa i en llegeix el resultat.

El FET (AGPL) és un programa lliure que s'executa a part; aquí no hi ha codi seu. No rep cap codi del centre:
docents, aules, grups i matèries hi van amb noms neutres.
"""
import functools
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from . import carrega, regles
from .dades import Error
from .idiomes import t

PES_DIES_DIFERENTS = 95  # les sessions d'una matèria en dies diferents: gairebé sempre



class Control:
    """Una generació en marxa: què fa ara, des de quan, i si algú n'ha demanat l'aturada."""

    def __init__(self):
        self.inici, self.fase, self._atura = time.monotonic(), '', threading.Event()
        self.proposta = None  # quina s'està fent i quantes n'hi ha d'haver, si se'n fa més d'una
        self._pany, self._acabada = threading.Lock(), False

    def atura(self):
        """Demana l'aturada. Retorna si hi ha estat a temps: si el resultat ja es dona per bo, no."""
        with self._pany:
            if not self._acabada:
                self._atura.set()
            return not self._acabada

    def acaba(self):
        """Dona el resultat per bo: a partir d'aquí ja no es pot aturar. Si ja s'havia aturat, és un error."""
        with self._pany:
            self.comprova()
            self._acabada = True

    def comprova(self):
        if self._atura.is_set():
            raise Error(t('Has aturat la generació. Es conserva l\'horari que hi havia.'))


def troba_fet():
    """El motor FET: el que diu FET_CL, el que ve amb l'instal·lador (carpeta `fet`) o el que hi hagi a l'ordinador."""
    inclos = shutil.which('fet-cl', path=Path(__file__).parent.parent / 'fet' / 'bin')
    return os.environ.get('FET_CL') or inclos or shutil.which('fet-cl')


@functools.lru_cache
def _versio(fet):
    try:
        text = subprocess.run([fet, '--version'], capture_output=True, text=True, encoding='utf-8', errors='replace',
                              timeout=10, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ''
    trobada = re.search(r'FET version (\S+)', text)
    return trobada[1] if trobada else ''


def versio():
    """La versió del motor que es fa servir de debò, o '' si no n'hi ha o no la diu."""
    fet = troba_fet()
    return _versio(fet) if fet else ''


def _node(pare, nom, text=None):
    node = ET.SubElement(pare, nom)
    if text is not None:
        node.text = str(text)
    return node


def _omple(pare, camps):
    """`camps` és una llista de (nom, valor); un valor que és una llista fa un node amb fills."""
    for nom, valor in camps:
        if isinstance(valor, list):
            _omple(_node(pare, nom), valor)
        else:
            _node(pare, nom, valor)


def _restriccio(llista, tipus, camps=(), pes=100):
    _omple(_node(llista, tipus), [('Weight_Percentage', pes), *camps, ('Active', 'true'), ('Comments', None)])


def _sense_fixades_el_mateix_dia(ids, fixades):
    """Si algú ha fixat dues sessions d'una matèria el mateix dia, no es pot demanar que vagin en dies diferents."""
    dies, queden = set(), []
    for i in ids:
        dia = fixades[i][0] if i in fixades else None
        if dia is None or dia not in dies:
            queden.append(i)
            dies.add(dia)
    return queden


def escriu(p, ocupat, sense_forats, amb_primera, cami):
    """Escriu el fitxer del FET i retorna com s'hi diu cada docent, aula i grup. Al FET només hi ha les hores de classe: l'hora H0 és la primera franja de classe."""
    classes = [i for i, f in enumerate(p['franges']) if f['tipus'] == 'classe']
    hora_fet = {i: f'H{k}' for k, i in enumerate(classes)}
    caselles_fet = lambda etiqueta, caselles: [
        (etiqueta, [('Day', regles.DIES[d]), ('Hour', hora_fet[h])]) for d, h in sorted(caselles)]
    ocupat = {recurs: {(d, h) for d, h in hores if h in hora_fet} for recurs, hores in ocupat.items()}
    arrel = ET.Element('fet', version='7.0.8')
    _omple(arrel, [('Mode', 'Official'), ('Institution_Name', 'Centre'), ('Comments', None)])
    _omple(arrel, [('Days_List', [('Number_of_Days', len(regles.DIES))] + [('Day', [('Name', d)]) for d in regles.DIES])])
    _omple(arrel, [('Hours_List', [('Number_of_Hours', len(classes))]
                    + [('Hour', [('Name', h)]) for h in hora_fet.values()])])

    noms = {}
    nom = lambda tipus, codi: noms.setdefault((tipus, codi), f'{tipus}{len(noms)}')
    # Les aules van com si fossin docents: així cap no pot tenir dues classes a la mateixa hora.
    activitats = [(unitat, durada,
                   sorted({nom('P', x) for a in hi_son for x in carrega._separa(a['profs'])}
                          | {nom('A', a['aula']) for a in hi_son if a['aula']}),
                   sorted({nom('G', a['grup']) for a in hi_son}))
                  for unitat, durada, hi_son in p['activitats']]

    # Amb regles del professorat, les hores que un docent ja té en altres blocs hi van com a classes fixades:
    # així compten per als forats i per al mínim del dia. Si no, n'hi ha prou de marcar-les com a ocupades.
    # Les reunions no: el FET no compta com a forat una hora no disponible, i una reunió a la tarda no ha de
    # convertir en forats les hores del migdia.
    regles_prof = p.get('regles', {})
    docents = [clau for clau in noms if clau[0] == 'P']
    fixes = [(noms[clau], dia, hora) for clau in docents for dia, hora in sorted(ocupat.get(clau, ()))
             ] if regles_prof else []
    hores_docent = {noms[clau]: 0 for clau in docents}
    for x in [x for _, durada, profs, _ in activitats for x in profs * durada] + [x for x, _, _ in fixes]:
        if x in hores_docent:
            hores_docent[x] += 1

    # Els alumnes que un grup sencer i un desdoblament tenen en comú són un subgrup de tots dos: així el FET no
    # els posa dues classes a la mateixa hora, i les hores lliures i la primera hora les mira per alumne.
    comuns = {}
    for n, parella in enumerate(p.get('comparteixen', [])):
        for codi in parella:
            comuns.setdefault(noms['G', codi], []).append(f'C{n}')

    _omple(arrel, [
        ('Subjects_List', [('Subject', [('Name', f'M{u}')]) for u in sorted({u for u, *_ in activitats})]
                          + ([('Subject', [('Name', 'FIXA')])] if fixes else [])),
        ('Activity_Tags_List', None),
        ('Teachers_List', [('Teacher', [('Name', x)]) for (tipus, _), x in noms.items() if tipus != 'G']),
        ('Students_List', [('Year', [('Name', x), ('Number_of_Students', 0),
                                     *[('Group', [('Name', c), ('Number_of_Students', 0)]) for c in comuns.get(x, ())]])
                           for (tipus, _), x in noms.items() if tipus == 'G']),
        ('Activities_List', [('Activity', [
            *[('Teacher', x) for x in profs], ('Subject', materia), *[('Students', g) for g in grups],
            ('Duration', durada), ('Total_Duration', durada), ('Id', ident), ('Activity_Group_Id', 0),
            ('Active', 'true')]) for ident, (materia, durada, profs, grups) in enumerate(
                [(f'M{u}', durada, profs, grups) for u, durada, profs, grups in activitats]
                + [('FIXA', 1, [x], []) for x, _, _ in fixes], 1)]),
        ('Buildings_List', None),
        ('Rooms_List', None),
    ])

    temps = _node(arrel, 'Time_Constraints_List')
    _restriccio(temps, 'ConstraintBasicCompulsoryTime')
    # Un alumne pot venir a les hores del grup sencer i a les del desdoblament, que poden ser diferents: al FET, el
    # grup té lliures les de tots dos, i són les seves classes les que no poden sortir de les seves hores.
    alumnes = {codi: set(lliures) for codi, lliures in p['hores_grup'].items()}
    for un, altre in p.get('comparteixen', []):
        alumnes[un] |= set(p['hores_grup'][altre])
        alumnes[altre] |= set(p['hores_grup'][un])
    for ident, (_, _, hi_son) in enumerate(p['activitats'], 1):
        seus = {a['grup'] for a in hi_son}
        if any(alumnes[g] != set(p['hores_grup'][g]) for g in seus):
            bones = [(d, i) for d in range(len(regles.DIES)) for i in classes
                     if all(i in p['hores_grup'][g] for g in seus)]
            _restriccio(temps, 'ConstraintActivityPreferredTimeSlots', [
                ('Activity_Id', ident), ('Number_of_Preferred_Time_Slots', len(bones)),
                *[('Preferred_Time_Slot', [('Preferred_Day', regles.DIES[d]), ('Preferred_Hour', hora_fet[i])])
                  for d, i in bones]])
    for codi, lliures in alumnes.items():
        fora = [(d, i) for i in classes if i not in lliures for d in range(len(regles.DIES))]
        if ('G', codi) in noms and fora:
            _restriccio(temps, 'ConstraintStudentsSetNotAvailableTimes', [
                ('Students', noms['G', codi]), ('Number_of_Not_Available_Times', len(fora)),
                *caselles_fet('Not_Available_Time', fora)])
    # Les hores de reunió i les que un docent vol lliures: no hi pot fer classe, però no compten com a classe.
    sense_classe = {}
    for quines in ('reunions', 'lliures'):
        for x, hores in p.get(quines, {}).items():
            sense_classe.setdefault(('P', x), set()).update((d, h) for d, h in hores if h in hora_fet)
    no_pot = {recurs: set(hores) for recurs, hores in ocupat.items() if not (fixes and recurs[0] == 'P')}
    for recurs, hores in sense_classe.items():
        no_pot.setdefault(recurs, set()).update(hores - ocupat.get(recurs, set()))
    for recurs, caselles in sorted(no_pot.items()):
        if recurs in noms and caselles:
            _restriccio(temps, 'ConstraintTeacherNotAvailableTimes', [
                ('Teacher', noms[recurs]), ('Number_of_Not_Available_Times', len(caselles)),
                *caselles_fet('Not_Available_Time', caselles)])
    for ident, (_, durada, _, _) in enumerate(activitats, 1):
        if durada > 1:  # on pot començar perquè les hores quedin seguides
            tires = regles.tires(p['franges'], durada, str(ident) in p.get('travessen', []))
            _restriccio(temps, 'ConstraintActivityPreferredStartingTimes', [
                ('Activity_Id', ident), ('Number_of_Preferred_Starting_Times', len(tires) * len(regles.DIES)),
                *[('Preferred_Starting_Time', [('Preferred_Starting_Day', regles.DIES[d]),
                                               ('Preferred_Starting_Hour', hora_fet[t[0]])])
                  for d in range(len(regles.DIES)) for t in tires]])
    for ident, vet in p.get('vetades', {}).items():
        bones = [(d, i) for d in range(len(regles.DIES)) for i in classes if [d, i] not in vet]
        _restriccio(temps, 'ConstraintActivityPreferredTimeSlots', [
            ('Activity_Id', ident), ('Number_of_Preferred_Time_Slots', len(bones)),
            *[('Preferred_Time_Slot', [('Preferred_Day', regles.DIES[d]), ('Preferred_Hour', hora_fet[i])]) for d, i in bones]])
    fixades = p.get('fixades', {})
    for ident, (dia, i) in sorted(fixades.items()):
        _restriccio(temps, 'ConstraintActivityPreferredStartingTime', [
            ('Activity_Id', ident), ('Preferred_Day', regles.DIES[dia]), ('Preferred_Hour', hora_fet[i]),
            ('Permanently_Locked', 'true')])
    minim = regles_prof.get('minim')
    # Quants dies té cada docent amb alguna hora on es pugui posar classe.
    dies_possibles = {noms[recurs]: sum(1 for d in range(len(regles.DIES)) if any((d, i) not in hores for i in classes))
                      for recurs, hores in sense_classe.items() if recurs in noms}
    for unitat in sorted({u for u, *_ in activitats}):
        ids = [i for i, a in enumerate(activitats, 1) if a[0] == unitat]
        # Amb un mínim d'hores al dia, qui té poques hores ve pocs dies. Demanar (ni que sigui al 95 %) que les
        # sessions vagin en més dies que aquests deixa el FET encallat.
        dies = len(regles.DIES)
        if minim:
            dies = min([dies] + [hores_docent[x] // minim for i in ids for x in activitats[i - 1][2]
                                 if hores_docent.get(x, 0) >= minim])
        # Passa el mateix si la matèria només es pot fer uns quants dies.
        vet = p.get('vetades', {}).get(str(ids[0]), [])
        dies = min(dies, sum(1 for d in range(len(regles.DIES)) if any([d, i] not in vet for i in classes)))
        dies = min([dies] + [dies_possibles.get(x, len(regles.DIES)) for i in ids for x in activitats[i - 1][2]])
        # Dues sessions d'una matèria el mateix dia passarien de les seves «Hores al dia»: s'exigeix del tot. Si no
        # caben totes en dies diferents, almenys no s'hi ajunten dues de llargues.
        pes_tots = PES_DIES_DIFERENTS if p.get('dies_flexibles') else 100
        llargues = [] if p.get('dies_flexibles') else [i for i in ids if activitats[i - 1][1] > 1]
        # Amb més sessions que dies se'n fan grups de tants com dies: així es reparteixen i no s'amunteguen.
        grups_de = [ids[k:k + dies] for k in range(0, len(ids), dies)] if dies else []
        for juntes, pes in (*((g, pes_tots) for g in grups_de), (llargues, 100)):
            juntes = _sense_fixades_el_mateix_dia(juntes, fixades)
            if 1 < len(juntes) <= dies:
                _restriccio(temps, 'ConstraintMinDaysBetweenActivities', [
                    ('Consecutive_If_Same_Day', 'true'), ('Number_of_Activities', len(juntes)),
                    *[('Activity_Id', i) for i in juntes], ('MinDays', 1)], pes)
    for ident, (_, dia, hora) in enumerate(fixes, len(activitats) + 1):
        _restriccio(temps, 'ConstraintActivityPreferredStartingTime', [
            ('Activity_Id', ident), ('Preferred_Day', regles.DIES[dia]), ('Preferred_Hour', hora_fet[hora]),
            ('Permanently_Locked', 'true')])
    for x, total in hores_docent.items():
        if 'forats' in regles_prof:
            _restriccio(temps, 'ConstraintTeacherMaxGapsPerWeek', [
                ('Teacher_Name', x), ('Max_Gaps', regles_prof['forats'])])
        if total >= regles_prof.get('minim', total + 1):  # amb menys hores que el mínim no es pot demanar
            _restriccio(temps, 'ConstraintTeacherMinHoursDaily', [
                ('Teacher_Name', x), ('Minimum_Hours_Daily', regles_prof['minim']), ('Allow_Empty_Days', 'true')])
    if sense_forats:
        _restriccio(temps, 'ConstraintStudentsMaxGapsPerWeek', [('Max_Gaps', 0)])
    if amb_primera:
        for codi in p['primera']:
            if ('G', codi) in noms:  # cada dia que té classe, comença a la seva primera hora
                _restriccio(temps, 'ConstraintStudentsSetEarlyMaxBeginningsAtSecondHour', [
                    ('Max_Beginnings_At_Second_Hour', 0), ('Students', noms['G', codi])])

    espai = _node(arrel, 'Space_Constraints_List')
    _restriccio(espai, 'ConstraintBasicCompulsorySpace')
    ET.ElementTree(arrel).write(cami, encoding='utf-8', xml_declaration=True)
    return noms


def _espera(proces, segons, control):
    """Espera que el motor acabi, i diu si ho ha fet a temps. Si es demana aturar-ho, no queda en marxa."""
    termini = time.monotonic() + segons
    try:
        while True:
            control.comprova()
            try:
                proces.communicate(timeout=0.2)
                return True
            except subprocess.TimeoutExpired:
                if time.monotonic() > termini:
                    return False
    finally:
        if proces.poll() is None:
            proces.kill()
            proces.communicate()


def executa(fet, entrada, sortida, segons, control=None):
    """Retorna {activitat: (dia, hora)}, o None si no hi ha solució dins del temps."""
    control = control or Control()
    control.comprova()
    ordre = [fet, f'--inputfile={entrada}', f'--outputdir={sortida}', f'--timelimitseconds={segons}',
             '--htmllevel=0'] + [f'--writetimetables{x}=false' for x in (
                 'statistics', 'xml', 'activities', 'dayshorizontal', 'daysvertical', 'timehorizontal',
                 'timevertical', 'subgroups', 'groups', 'years', 'teachers', 'teachersfreeperiods', 'rooms',
                 'subjects', 'activitytags')]
    with subprocess.Popen(ordre, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as proces:
        if not _espera(proces, segons + 30, control):
            return None
    for fitxer in Path(sortida).rglob('*_data_and_timetable.fet'):
        if 'highest' in fitxer.parent.name:
            continue
        # Segons la versió del FET, el dia és a `Day` o a `Preferred_Day`, i l'hora igual.
        return {int(x.findtext('Activity_Id')): (regles.DIES.index(x.findtext('Day') or x.findtext('Preferred_Day')),
                                                 int((x.findtext('Hour') or x.findtext('Preferred_Hour'))[1:]))
                for x in ET.parse(fitxer).getroot().iter('ConstraintActivityPreferredStartingTime')}
    return None


def col_loca(p, ocupat, sense_forats, amb_primera, segons, informe=None, control=None):
    """Prova de col·locar totes les activitats. Retorna {activitat: (dia, franja on comença)}, o None.

    Si es dona un diccionari `informe`, hi deixa el que el FET ha escrit sobre com li ha anat.
    """
    with tempfile.TemporaryDirectory(prefix='horaria_') as temporal:
        entrada = Path(temporal) / 'bloc.fet'
        noms = escriu(p, ocupat, sense_forats, amb_primera, entrada)
        llocs = executa(troba_fet(), entrada, Path(temporal) / 'sortida', segons, control)
        if informe is not None:
            informe.update(llegeix_fet(Path(temporal) / 'sortida' / 'logs'), noms=noms, segons=segons)
    ids = range(1, len(p['activitats']) + 1)  # les classes fixades dels altres blocs van després
    if not llocs or not all(i in llocs for i in ids):
        return None
    classes = [i for i, f in enumerate(p['franges']) if f['tipus'] == 'classe']
    return {i: (llocs[i][0], classes[llocs[i][1]]) for i in ids}


def llegeix_fet(logs):
    """El que el FET deixa a la carpeta de registres: fins on ha arribat, on s'encalla i quins errors hi veu."""
    def text(nom):
        try:
            return (logs / nom).read_text(encoding='utf-8-sig', errors='replace')
        except OSError:
            return ''

    posades = [int(n) for n in re.findall(r'reached (\d+) activities placed', text('max_placed_activities.txt'))]
    encallada, _, voltes = text('difficult_activities.txt').partition('----------')
    ids = lambda x: [int(i) for i in re.findall(r'Id: (\d+)', x)]
    errors = [' '.join(e.split()) for e in re.findall(r'^Message: (.*?)^Button 0', text('errors.txt'), re.M | re.S)]
    return {'posades': max(posades, default=0), 'encallada': ids(encallada)[:1], 'voltes': ids(voltes),
            'errors': errors}
