# Horaria: pla de desenvolupament

Què ha de fer i què s'ha decidit: [REQUISITS.md](REQUISITS.md). Aquest document explica en quin ordre es farà.

## On som

- **Fase 1: donada per bona.** Interfície, entrada de dades i còpies de seguretat.
- **Fase 2: saltada.**
- **Fase 3: donada per bona.** Franges, assignacions (a mà o amb Excel) i quadre d'hores per grup i docent.
- **Millores abans de la fase 4: fetes.** Tria d'institut i curs (amb còpia d'un curs anterior), descàrrega de les llistes en Excel, plantilles amb exemple i ordre i filtres per columna.
- **Fase 4: donada per bona** (27/12/2026). Es genera un bloc amb el FET i es veu per grup, docent i aula. Provada amb les dades reals d'Informàtica: 461 hores en uns 2 segons, sense cap xoc.
- **Fase 5: donada per bona** (28/12/2026).
- **Fase 6: donada per bona** (28/12/2026), amb Excel. El formulari de Google es decidirà més endavant.
- **Reunions (claustre, equip directiu…) i hores de càrrec: donades per bones** (28/12/2026).
- **Fase 7: donada per bona** (28/12/2026). «Retoca» (moure classes amb avisos i llista de problemes pendents) i el **Registre** del que passa al programa, **«Exporta» a iEduca** (classes, guàrdies, reunions i càrrecs) i **imprimir o desar en PDF** els horaris.
- **Fase 8: donada per bona** (28/12/2026). Instal·ladors per a Windows (.exe) i Linux (.deb), amb el motor FET 7.14.2 inclòs, i una [guia](installadors/GUIA.md). Provats a Windows i a Linux.
- **Canvis demanats (28/12/2026):** un horari nou comença sense cap bloc i s'explica què és un bloc; «Retoca» també mou les hores de càrrec; a la pantalla inicial es pot importar un horari sencer; quan un horari no surt, el registre n'explica tot el motiu. Donats per bons.
- **Fase 9: idiomes** (català, castellà, anglès i francès). Primera part programada, pendent que la provis.
- **Fixar classes i comparar horaris** (29/12/2026, versió 0.12.0). A la 0.12.1, les còpies descarregades porten la data i l'hora al nom, i les desiderates no obligatòries que no es compleixen surten en taronja. A «Retoca» es fixen classes, que no es mouen en tornar a generar (`app/fixades.py`). A «Genera» es veu què ha canviat i es pot tornar a l'horari anterior (`app/anterior.py`).
- **Diverses propostes d'horari, avís de versió nova i ordre intern** (29/12/2026, versió 0.13.0). A «Genera» se'n poden fer fins a cinc i triar-ne una (`app/propostes.py`). L'avís de versió nova és opcional i ve desactivat (`app/novetats.py`). El full de substitucions no es farà: ja es gestionen amb un altre programa. El formulari de desiderates queda aparcat.
- **L'instal·lador de Windows es prova a GitHub** a cada canvi: s'instal·la a sobre de la versió publicada, genera un horari inventat i es desinstal·la.
- **Manual d'utilització, llicència AGPL-3.0 i repositori públic** (29/12/2026). El manual és a [docs/MANUAL.md](docs/MANUAL.md), i també en castellà, anglès i francès, amb captures en cada idioma. L'enllaç «Manual» del programa obre el de l'idioma triat.
- **Revisió del codi** (29/12/2026). Corregit: horaris generats amb dades que han canviat, còpies malmeses, codis que només es diferencien per les majúscules, recuperació dels codis d'iEduca i restriccions que quedaven en esborrar. Va als instal·ladors de les versions 0.10.1 i 0.10.2. Codex n'ha revisat el codi, i se n'han corregit els avisos. Afegit després: la base de dades mateixa rebutja codis repetits, s'avisa dels codis que falten i del que queda amagat en esborrar una franja. Pendent de decidir: ajuntar validacions repetides.
- **Millores de la versió 0.11** (29/12/2026). Donades per bones i publicades: la línia de baix amb la versió i «Quant a Horaria», el recordatori de desar una còpia fora de l'ordinador, el temps i «Atura» en generar, i la comprovació abans de generar. Per dins, `genera.py` s'ha partit en cinc fitxers. A cada canvi, GitHub passa totes les proves a Linux i a Windows.
- **Ajornat: el calendari.** Es farà quan el programa funcioni al 100% i totes les proves estiguin fetes.

## Hores seguides d'una matèria

«Dades», «Matèries», columna **Hores al dia** (1, 2 o 3). Sense triar-ne: 1 a ESO i Batxillerat i 2 als cicles, i el generador ajunta les hores en blocs d'aquesta mida. El «Repartiment» d'una assignació, si s'omple, mana. Si no hi cap tot respectant-ho, el generador ho afluixa i ho diu.

## Desdoblaments

«Càrrega», «Hores per grup», columna **Desdoblament de**: de quin grup (o grups) surten els alumnes. Sortint de la prova de la fase 4: el programa els tractava com a alumnes diferents i solapava classes. **Donat per bo a Informàtica.** A ESO i Batxillerat, ajornat: encara no s'ha dit quins grups són desdoblaments, i el programa no pot avisar si coincideixen amb el grup sencer.

## Fase 5: regles triades

Es fa per parts, i cada part es prova abans de passar a la següent.

| Part | Què | Estat |
|---|---|---|
| 5.1 | Generar tots els blocs alhora (o continuar d'un en un) | Donada per bona |
| 5.2 | Professorat: màxim d'hores lliures i mínim d'hores el dia que ve | Donada per bona |
| 5.3 | Reunions de departament i docents de guàrdia | Donada per bona |
| 5.4 | Matèries que només es poden fer a certes hores | Donada per bona |
| 5.5 | Sessions amb l'esbarjo al mig (als cicles) | Donada per bona |
| 5.6 | Matèries trimestrals (a ESO i Batxillerat), amb rotació entre grups | Donada per bona |

## Fase 9: idiomes

L'idioma es tria a «Institut i curs», a dalt a la dreta, i es recorda en aquest ordinador. Les traduccions són a `app/idiomes/`, un fitxer per idioma; una prova avisa si en falta alguna.

| Part | Què | Estat |
|---|---|---|
| 9.1 | Totes les pantalles, botons, finestres i ajudes | Programada, pendent de provar |
| 9.2 | Missatges d'error i avisos del programa, i el Registre | Programada, pendent de provar |
| 9.3 | Excel: plantilles i descàrregues en l'idioma triat. Els fitxers d'un altre idioma es poden importar igual | Programada, pendent de provar |
| 9.4 | Guia i instal·ladors (versió 0.10.0) | Programada. La 0.10.1 hi afegeix la revisió del codi |

El que escriu el centre (noms de grups, matèries, docents, blocs) no es tradueix.

Al Registre, l'acció i el resultat surten sempre en l'idioma triat; el detall queda en l'idioma del dia que es va apuntar.

El fitxer per a iEduca no es tradueix: té el format que demana iEduca.

## Com ha de ser la interfície

- **Moderna i minimalista:** fons clar, molt d'espai, un sol color per destacar.
- **Intuïtiva:** un menú lateral amb els passos en ordre i una sola acció principal a cada pantalla.
- **En català:** textos, missatges d'error i ajudes.
- **Per a ordinador:** pensada per a pantalles de 1366 × 768 o més, a Windows i Linux. No es dissenya per a mòbil.
- **Sense sorpreses:** demana confirmació abans d'esborrar i diu sempre què ha passat.

```
+----------------+---------------------------------------------+
| Horaria        | Grups            Bloc: [ESO i Batxillerat] |
|                |                                             |
| 1 Dades        |  [ Importa un fitxer ]   + Afegeix un grup  |
| 2 Càrrega      |                                             |
| 3 Desiderates  |  Codi     Nom                               |
| 4 Genera       |  ...      ...                               |
| 5 Retoca       |                                             |
| 6 Exporta      |                                             |
+----------------+---------------------------------------------+
```

## Fases

Es treballa per fases, sense terminis. Cada fase s'acaba quan tu l'has provada, i llavors comença la següent.

| Fase | Què tindràs | Com ho comprovaràs |
|---|---|---|
| 1. Nova interfície i dades | El disseny nou aplicat a l'entrada de dades. Còpies de seguretat automàtiques | Importes els llistats reals i no hi falta res |
| ~~2. Prova a Windows~~ | **Saltada** per decisió de l'usuari | — |
| 3. Franges i càrrega lectiva | Hores de classe i qui fa què, amb quin grup i quantes hores | Les hores de cada grup i professor quadren |
| 4. Primer horari | Generar un bloc i veure'l per grup, professor i aula | Cap professor, grup ni aula a dos llocs alhora |
| 5. Regles i diversos blocs | Regles del centre i generació de tots els blocs sense xocs | La direcció revisa un horari sencer |
| 6. Desiderates | Formulari de Google i importació de les respostes | El programa mostra què s'ha complert i què xoca |
| 7. Retocs i sortides | Moure classes amb avisos, exportar a iEduca i Excel, i imprimir o desar en PDF | iEduca accepta un fitxer de prova |
| 8. Instal·ladors | Instal·ladors per a Windows i Linux, amb el motor FET inclòs, i una guia curta | S'instal·la en un ordinador net i ja es poden crear horaris |
| 9. Idiomes | El programa es pot configurar en qualsevol idioma que tingui traducció (i18n) | Es canvia d'idioma i tots els textos surten traduïts |
| Més endavant: calendari | Els horaris en un calendari. Es farà quan tot funcioni i estigui provat | — |

## Decisions tècniques

| Decisió | Què vol dir | Per què |
|---|---|---|
| Aplicació local que s'obre al navegador | El programa és al teu ordinador; el navegador només fa de pantalla | No cal servidor ni internet, i les dades no surten del centre |
| Python | El llenguatge en què s'escriu el programa | És llegible i treballa bé amb fitxers Excel |
| HTML, CSS i JavaScript sense afegits | Les peces bàsiques d'una pàgina | Menys coses per instal·lar i actualitzar |
| SQLite | Cada horari (institut i curs) en un fitxer | Fer una còpia és copiar el fitxer |
| FET com a motor | Un programa gratuït que col·loca les classes | A l'intent anterior va resoldre el centre sencer en pocs minuts, sense desiderates reals |
| Formulari de Google sense connexió directa | Descarregues les respostes i les importes | No cal donar al programa accés a cap compte |
| Historial de versions (Git i GitHub) | Desa cada pas al teu ordinador i en puja una còpia a GitHub | Si un canvi espatlla res, es pot tornar enrere |

### Els blocs comparteixen professorat i aules

**Aplicat a la fase 4:** en generar un bloc, les hores que el professorat i les aules ja tenen als altres blocs generats queden bloquejades.

**Decidit a la fase 5:** es poden generar tots alhora, o d'un en un. D'un en un, els últims blocs tenen menys marge; si algun no hi cap, es generen tots junts.

## Riscos

| Risc | Què farem |
|---|---|
| El motor no troba solució amb moltes desiderates | Distingir obligatòries de preferències i provar-ho aviat |
| El programa o el motor fallen a Windows, o Windows els bloqueja | Sense la fase 2, no es veurà fins que s'hi instal·li (fase 8). Signar el programa costa diners: es consultaria abans |
| Els codis de grup no coincideixen amb els d'iEduca | Revisar-ho amb els llistats reals a la fase 1 |
| Perdre dades | Còpies automàtiques des de la fase 1 |

## Costos i publicacions

El programari previst és gratuït. Abans de qualsevol despesa, de publicar el formulari o de pujar res a internet, es consulta. L'única excepció és el codi i la documentació, que es pugen al repositori públic de GitHub, amb llicència AGPL-3.0. Les dades del centre no s'hi pugen mai.

## Preguntes obertes

- Com arriba ara la càrrega lectiva de cada departament? (hi ha una plantilla Excel; cal veure si els serveix)
- Cal poder treure la càrrega d'un horari ja fet del curs anterior (exportació d'iEduca o Kronowin)? Ara només es copia d'un horari fet amb Horaria.
- Més endavant: recollir les desiderates amb un formulari de Google?