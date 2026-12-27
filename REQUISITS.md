# Horaria: requisits

## Objectiu
Crear els horaris de l'institut abans de l'inici del curs, sense pagar la llicència del Kronowin.
Es treballa per fases, sense terminis. Hi ha un intent anterior a `../creador-horaris`, per consultar.

## Usuaris
- La direcció del centre fa servir l'aplicació.
- El professorat només envia la desiderata, amb un formulari de Google (fase posterior).

## Decisions
- Es comença de nou. El primer pas és crear o importar les dades d'un horari nou, sense partir d'un horari fet.
- L'horari d'ESO i Batxillerat es crea separat del de cada família de Cicles Formatius. Cada part és un «bloc».
- Abans de treballar es tria l'institut i el curs. Cada parella institut i curs és un horari independent.
- Un horari nou pot partir de les dades d'un curs anterior, per modificar-les, sense tocar l'original.
- Totes les llistes s'han de poder descarregar amb les dades de l'horari en curs. La descàrrega d'una llista porta
  només les files que es veuen (cerca, filtres i ordre); «Descarrega-ho tot» ho porta tot.
- Totes les llistes s'han de poder ordenar per qualsevol columna i filtrar per columnes.
- Les plantilles d'importació expliquen amb un exemple què s'ha d'escriure a cada columna.
- L'aula de cada classe és la que diu l'assignació; si no en diu cap, la del grup (excepte les files «Alhora»).
- Per a cada grup es pot decidir a partir de quina hora i fins a quina fa classe, i si comença cada dia a la primera.
  Hi ha grups que no fan servir les primeres ni les últimes hores.
- Professorat i aules són comuns a tots els blocs. Grups i matèries pertanyen a un bloc.
- Els blocs es poden generar tots alhora o d'un en un.
- Hi ha grups que són un desdoblament d'un altre, o de dos: comparteixen alumnes i no poden tenir classe a la
  mateixa hora que el grup sencer.
- Regles del professorat, per a tot el centre i opcionals: màxim d'hores lliures setmanals i mínim d'hores al dia.
- Reunions de departament amb dia i hora fixos.
- Hi ha matèries que només es poden fer a certes hores.
- A ESO i Batxillerat hi ha matèries trimestrals. Un docent pot fer la mateixa hora amb grups diferents cada
  trimestre.
- Als Cicles Formatius, les sessions llargues poden tenir l'esbarjo al mig; a ESO i Batxillerat, no.
- Guàrdies: mínim 4 docents a cada hora a ESO i Batxillerat; a Cicles Formatius, 2 o 3 (recomanable).
- Cada docent fa com a màxim 5 hores de guàrdia a la setmana.
- Reunions fixes setmanals: claustre (tot el professorat), equip directiu i altres. Durant una reunió, qui hi va no
  té classe ni guàrdia.
- Cada docent té 18 hores lectives i 6 hores de permanència al centre. A les 6 hores hi compten les guàrdies, les
  reunions i alguns càrrecs.
- A més de les classes, hi ha hores de càrrec (tutoria, direcció, atenció a l'alumnat, biblioteca, guàrdia TIC…),
  que només fan alguns docents, pel càrrec o perquè direcció els les assigna. Algunes surten de les 6 hores de
  permanència, d'altres resten hores de classe (tutoria, cap de departament, coordinacions…) i les de direcció van
  a part. No tenen hora fixa: van on convingui a l'horari.
- Desiderates: hores concretes lliures (amb un màxim per docent que posa direcció), un dia o mitja jornada lliure,
  i entrar tard o plegar aviat. Són preferències, excepte les que direcció marqui com a obligatòries.
- Les desiderates es recullen primer amb Excel; el formulari de Google, més endavant. Són de cada curs.
- Aplicació local (Python i navegador). Les dades no surten de l'ordinador.
- Del professorat es desa el codi, el nom i el departament; mai el DNI. El nom surt al costat del codi.
- En importar professorat, si el codi ja hi és, se n'actualitzen el nom i el departament.
- Els noms són dades personals: també són a les còpies de seguretat i als Excel que es descarreguen.
- Al formulari no es demanaran mai els motius de la desiderata.

## Interfície
Moderna, minimalista, intuïtiva, en català i pensada per a ordinadors.

## Pla
Les fases, les decisions tècniques i les preguntes obertes són a [PROJECTE.md](PROJECTE.md).
