# Manual d'Horaria

Català · [Castellano](MANUAL.es.md) · [English](MANUAL.en.md) · [Français](MANUAL.fr.md)

Horaria crea els horaris d'un institut: tu hi poses qui fa què, i el programa col·loca les classes sense que cap docent, grup ni aula sigui a dos llocs alhora. Funciona al teu ordinador i les dades no en surten.

Per instal·lar-lo, mira la [guia d'instal·lació](../installadors/GUIA.md). Les captures d'aquest manual són d'un institut inventat.

## Contingut

1. [Abans de començar](#1-abans-de-començar)
2. [Institut i curs](#2-institut-i-curs)
3. [Pas 1: Dades](#3-pas-1-dades)
4. [Pas 2: Càrrega](#4-pas-2-càrrega)
5. [Pas 3: Desiderates](#5-pas-3-desiderates)
6. [Pas 4: Genera](#6-pas-4-genera)
7. [Pas 5: Retoca](#7-pas-5-retoca)
8. [Pas 6: Exporta a iEduca](#8-pas-6-exporta-a-ieduca)
9. [Descarregar i imprimir](#9-descarregar-i-imprimir)
10. [Importar fitxers d'Excel](#10-importar-fitxers-dexcel)
11. [Còpies de seguretat](#11-còpies-de-seguretat)
12. [Registre](#12-registre)
13. [Problemes i solucions](#13-problemes-i-solucions)
14. [Vocabulari](#14-vocabulari)
15. [Privadesa i llicència](#15-privadesa-i-llicència)

---

## 1. Abans de començar

### Els sis passos

A l'esquerra hi ha els passos en ordre. El camí habitual és aquest:

1. **Dades:** professorat, grups, matèries i aules.
2. **Càrrega:** quines matèries fa cada grup, amb qui i quantes hores.
3. **Desiderates:** les hores que cada docent voldria lliures. És opcional.
4. **Genera:** el programa fa l'horari.
5. **Retoca:** hi fas canvis a mà.
6. **Exporta:** en treus el fitxer per a iEduca.

Pots tornar enrere sempre que vulguis. Si canvies dades després de generar, el programa t'avisa que l'horari ja no hi correspon.

### Els botons

Molts botons només tenen una icona. **Deixa-hi el ratolí a sobre** i surt què fan. Els que veuràs més:

| Icona | Què fa |
|---|---|
| Full amb una fletxa cap avall | Descarrega l'Excel (el blau petit, al costat del text, descarrega la plantilla) |
| **+** | Afegeix |
| Full amb una fletxa cap amunt, en blau fosc | Importa un fitxer |
| Llapis | Edita la fila |
| Paperera | Esborra la fila (abans et demana confirmació) |
| Disquet | Desa |

A baix a l'esquerra n'hi ha quatre més: **Descarrega-ho tot (Excel)**, **Còpies de seguretat**, **Registre** i **Tanca Horaria**.

### La línia de baix de tot

Hi ha la versió del programa, la llicència, el motor d'horaris (amb un enllaç a la seva web) i els enllaços a aquest manual i al codi font (els enllaços necessiten internet). Clica **Horaria** i el número de versió per veure'n més detalls i copiar la versió, que va bé per informar d'un error.

![Finestra amb els detalls del programa](img/15-quant-a.png)

### Avís de versió nova

*Des de la versió 0.13.*

En aquesta mateixa finestra pots marcar **Avisa'm quan hi hagi una versió nova**. Una vegada al dia, el programa mira a GitHub quina és l'última. No hi envia cap dada. Si n'hi ha una de nova, a baix de tot surt un enllaç per baixar-la: no s'instal·la mai sola.

Si no ho marques, el programa no es connecta mai a internet.

A la dreta hi pot sortir un recordatori de desar una [còpia fora de l'ordinador](#11-còpies-de-seguretat).

### Els blocs

Un **bloc** és un departament (per exemple, Informàtica) o un grup d'estudis que comparteixen horaris i professorat (per exemple, ESO i Batxillerat).

- Els **grups** i les **matèries** són d'un bloc.
- El **professorat**, les **aules**, les **franges horàries** i les **reunions** són comuns a tots.

El bloc es tria a dalt a la dreta. Cada bloc es pot generar per separat o tots alhora.

### Desar i tancar

A les finestres, el canvi es desa amb el botó del disquet. Les caselles i els menús que són directament a la pantalla, com les regles, es desen sols. No hi ha cap botó de desar general.

Per tancar el programa, fes servir **Tanca Horaria**. Si només tanques la pestanya del navegador, continua obert.

---

## 2. Institut i curs

![Pantalla inicial, amb la llista d'horaris, la importació i la creació d'un horari nou](img/01-institut-i-curs.png)

És la primera pantalla. Cada institut i curs és un horari independent. Per tornar-hi, clica el requadre de dalt a l'esquerra, **Canvia d'institut o curs**.

### Triar l'idioma

A dalt a la dreta: català, castellà, anglès o francès. Canvia les pantalles, els missatges i els Excel. El que escriu el centre (noms de grups, matèries…) no es tradueix.

### Crear un horari nou

A **Nou horari**, escriu l'institut i el curs (així: 2027-2028) i tria de què parteix:

| Parteix de | Què passa |
|---|---|
| **De zero** | Comença buit, sense cap bloc |
| **Una còpia de…** | Copia un horari que ja tens. Tries si vols **les dades i la càrrega lectiva** o **només les dades** |
| **Un fitxer descarregat d'Horaria** | Porta les dades d'un `.xlsx` de «Descarrega-ho tot» o d'un `.db` |

L'original no es modifica mai, i l'horari nou comença sense classes col·locades.

> **Consell:** per a un curs nou, fes una còpia del curs anterior i canvia només el que calgui.

### Importar un horari ja fet

**Importa un horari ja fet** porta un horari sencer d'un altre ordinador:

- amb un fitxer **.db**, també l'horari generat i els retocs;
- amb l'**Excel** de «Descarrega-ho tot», tot menys l'horari generat.

Si ja tens un horari amb el mateix institut i curs, el programa et demana un altre nom.

---

## 3. Pas 1: Dades

![Pantalla Dades, amb la llista de professorat](img/02-dades.png)

### Primer, els blocs

Un horari de zero no té cap bloc. Crea el primer amb **Nou bloc**, a dalt a la dreta.

**El nom importa:** si diu «ESO» o «Batxillerat», el bloc comença amb els valors habituals d'aquests estudis; si no, amb els dels cicles formatius.

| Valor de partida | ESO i Batxillerat | Cicles |
|---|---|---|
| Torn dels grups | Matí | Tot el dia |
| Hores seguides d'una matèria | 1 | 2 |
| Docents de guàrdia a cada hora | 4 | 2 |
| Els grups comencen cada dia a primera hora | Sí | No |
| Una sessió llarga pot tenir l'esbarjo al mig | No | Sí |
| Matèries trimestrals | Sí | No |

Tret de les matèries trimestrals, tot això es pot canviar després. Un bloc només es pot esborrar si no té grups ni matèries.

### Les quatre llistes

| Llista | Columnes | Comentaris |
|---|---|---|
| **Professorat** | Codi, Nom, Departament | El departament cal per a les reunions de departament. No hi posis el DNI |
| **Grups** | Codi, Nom | Els del bloc triat |
| **Matèries** | Codi, Nom, Departament, Hores al dia | «Hores al dia» diu quantes se'n fan seguides: 1, 2 o 3 |
| **Aules** | Codi, Nom | També el gimnàs, els tallers i els laboratoris |

El **codi** identifica cada cosa i no es pot repetir. Les majúscules no compten: `P1` i `p1` són el mateix codi. Si has d'exportar a iEduca, fes servir els mateixos codis que hi ha allà.

En esborrar una matèria, un docent o un bloc, s'esborren també les seves restriccions (hores que no es poden fer, reunions on anava, regles del bloc). Si després tornes a fer servir el codi, comença de zero.

Cada llista es pot omplir amb **+** o important un fitxer (vegeu [Importar fitxers d'Excel](#10-importar-fitxers-dexcel)).

### Cercar, ordenar i filtrar

- **Cerca…** busca a tota la llista.
- Un clic al **títol d'una columna** l'ordena. El segon clic inverteix l'ordre i el tercer el treu.
- Sota cada títol hi ha el **filtre** d'aquella columna.

Això també funciona a «Càrrega», «Desiderates» i «Registre».

---

## 4. Pas 2: Càrrega

Té cinc pestanyes. Comença per comprovar les **Franges horàries**, i després omple les **Assignacions**.

### Franges horàries

Són les hores del dia, de dilluns a divendres, iguals per a tots els blocs. Cadascuna té un número, un inici, un final i un tipus: **Classe** o **Esbarjo**. El número ha de ser el mateix que té a iEduca.

El programa ja en porta unes de partida: revisa que siguin les del teu centre.

En esborrar una franja, el programa diu què s'hi fa servir (classes, desiderates, reunions…). Això deixa de comptar, però no s'esborra: torna si crees una altra franja amb el mateix número.

### Assignacions

![Pestanya Assignacions](img/03-carrega.png)

Cada fila diu quina matèria fa un grup, amb qui i quantes hores a la setmana.

![Finestra per editar una assignació](img/04-assignacio.png)

| Camp | Què s'hi posa |
|---|---|
| **Grup** i **Matèria** | Del bloc triat |
| **Docent** | Es pot deixar buit si encara no se sap |
| **Codocents** | Altres docents que fan la mateixa classe, separats per comes |
| **Hores setmanals** | El total de la setmana |
| **Repartiment** | Com es parteixen les hores: `2+1` és una sessió de dues hores i una d'una. Buit: ho decideix «Hores al dia» de la matèria |
| **Alhora** | Una etiqueta per a les files que han d'anar a la mateixa hora |
| **Trimestre** | Només a ESO i Batxillerat, si la matèria no dura tot el curs |
| **Aula** | Buit: la del grup |

#### Files que van alhora

Serveix per a optatives o per a classes que s'han de fer al mateix moment. Posa la **mateixa etiqueta** (per exemple, `OPT1`) a totes les files que han de coincidir. Han de tenir les mateixes hores i el mateix repartiment.

Si aquestes files parteixen un grup, no agafen l'aula del grup: tria-la a cada fila.

#### Matèries trimestrals

Quan unes matèries es relleven al llarg del curs, posa a cada fila el seu trimestre i la mateixa etiqueta a «Alhora». Exemple amb l'etiqueta `ROT`:

| Grup | Matèria | Trimestre | Alhora |
|---|---|---|---|
| 1A | Música | 1r | ROT |
| 1A | Plàstica | 2n | ROT |
| 1B | Plàstica | 1r | ROT |
| 1B | Música | 2n | ROT |

Si una matèria trimestral no té etiqueta, el programa avisa que aquella hora queda lliure la resta del curs.

### Càrrecs

Tutoria, coordinacions, biblioteca, guàrdia TIC… No tenen hora fixa: el programa els posa en hores lliures de l'horari ja generat. De cadascun es diu el docent, les hores i com compta:

| Compta com | Què vol dir |
|---|---|
| **Lectiva** | Resta de les 18 hores de classe |
| **Permanència** | Va dins de les 6 hores de permanència al centre |
| **A part** | No resta d'enlloc, com les de direcció |

### Hores per grup

![Pestanya Hores per grup, amb un desdoblament](img/05-hores-per-grup.png)

Amb el llapis es decideix, per a cada grup:

- el **torn**: matí, tarda o tot el dia;
- si **comença cada dia a la primera hora**;
- **a partir de quina hora i fins a quina** fa classe;
- les **hores setmanals previstes**, per comprovar que quadra;
- l'**aula del grup**, on fa les classes si no se'n diu una altra;
- si és un **desdoblament**.

La columna **Estat** compara les hores assignades amb les previstes: «Quadra», «Falten», «Sobren» o «No hi caben».

#### Desdoblaments

Si un grup és una part d'un altre, a **Desdoblament de** posa el grup sencer d'on surten els alumnes. Així no tindran mai classe alhora. Si té alumnes de dos grups, posa'ls tots dos.

Els desdoblaments d'un mateix grup sí que poden coincidir entre ells.

### Hores per docent

![Pestanya Hores per docent](img/06-hores-per-docent.png)

Suma tots els blocs. Amb el llapis es posen les hores lectives previstes de cada docent: 18 a jornada completa, 12 a dos terços, 9 a mitja.

- **Estat** compara les classes i els càrrecs lectius amb les hores previstes.
- **Permanència** diu quantes hores té plenes de reunions, guàrdies i càrrecs. El màxim són 6, o la part proporcional si la jornada és reduïda.

---

## 5. Pas 3: Desiderates

Són les hores que cada docent voldria lliures. **No s'hi apunten mai els motius.** Si no en reculls, passa directament a «Genera».

### Recollir-les amb Excel

1. Clica **Descarrega l'Excel**. Hi ha una fila per docent.
2. Omple'l. A cada dia, posa l'hora en què comencen les classes que es volen lliures, separades per comes: `8:40, 9:35`.
3. Clica **Importa un fitxer**. Les files buides no canvien res.

### Posar-les a la pantalla

![Finestra de la desiderata d'un docent](img/07-desiderata.png)

Amb el llapis es pot demanar:

- **hores concretes**, amb un màxim per docent que es tria a dalt de la pantalla (de partida, 4);
- **un dia o mitja jornada lliure**;
- **no fer la primera o l'última hora**, del matí o de la tarda.

### Obligatòries o preferències

- Si es marca **Obligatori**, es compleix sempre. Si no es pot, l'horari no surt.
- Si no, és una **preferència**: el programa la compleix mentre l'horari continuï sortint.

> **Consell:** marca'n poques com a obligatòries. Com més n'hi ha, més difícil és que surti l'horari.

Després de generar, la columna **Compliment** diu què no s'ha pogut complir de cadascú: en vermell si era obligatori, i en taronja si no.

---

## 6. Pas 4: Genera

![Pantalla Genera, amb l'horari d'un grup](img/08-genera.png)

### Comprovació abans de generar

![Comprovació abans de generar, desplegada](img/14-comprovacio.png)

Clica **Comprovació abans de generar** per veure, en una sola llista, el que potser t'has deixat al bloc triat: grups amb hores que no quadren o sense assignacions, classes sense docent o sense aula, i docents amb més o menys hores de les previstes. Clica un títol per anar on s'arregla.

Es pot generar igualment: només és un avís.

### Generar

- **Genera l'horari** fa el bloc triat. Respecta les hores que el professorat i les aules ja tenen als altres blocs.
- **Genera tots els blocs** els calcula junts. És com millor es compleixen les regles.

**Els grups sense hores lliures entremig**, si està marcat, evita forats als horaris dels alumnes.

Pot trigar uns minuts, sobretot si hi ha desiderates. Tornar a generar substitueix l'horari; si l'havies retocat a mà, el programa t'avisa abans. Sempre es desa una còpia.

Mentre treballa, la pantalla diu què fa i quant fa que hi és. Amb el botó vermell, **Atura la generació**, para i es conserva l'horari que hi havia.

Mentre es genera, pots consultar-ho tot, però no canviïs les dades: si en canvies alguna que hi intervé, el resultat es descarta i es conserva l'horari que hi havia. Tampoc no es pot generar dues vegades alhora el mateix horari.

### Regles i guàrdies

![Regles del professorat i guàrdies](img/09-regles.png)

Clica **Regles i guàrdies** per obrir-les.

| Regla | Per a qui |
|---|---|
| Les sessions llargues poden tenir l'esbarjo al mig | El bloc triat |
| Hores lliures entre classes, com a màxim per setmana | Tot el professorat |
| El dia que té classe, en té almenys 2 o 3 | Tot el professorat |
| Docents de guàrdia a cada hora | El bloc triat |
| Guàrdies per docent a la setmana, com a màxim | Tot el professorat |

Les **guàrdies** es reparteixen soles després de col·locar les classes, entre qui té classe aquell dia. Si en falten, el programa diu a quantes hores; mira-ho a la pestanya **Guàrdies**.

### Reunions

Durant una reunió, qui hi va no té classe ni guàrdia. N'hi ha de dues menes:

- **De departament:** tria el dia i l'hora per a cada departament.
- **Altres** (claustre, equip directiu…): amb **Afegeix una reunió** tries el dia, l'hora, quant dura i qui hi va.

### Matèries a certes hores

Per a cada matèria, desmarca les hores en què **no** es pot fer. Clicant una hora, la canvies tots els dies de cop.

### Veure l'horari

Es pot veure **per grup**, **per docent**, **per aula** o les **guàrdies**. Els botons de la dreta descarreguen o imprimeixen el que es veu, o tots els horaris de cop.

### Comparar diverses propostes

*Des de la versió 0.13.*

![Tres propostes d'horari per triar](img/18-propostes.png)

A **Propostes** pots triar quants horaris vols, fins a cinc. En generar, el programa els fa un darrere l'altre i l'horari que tens **no canvia**. Cada un triga com una generació normal.

Després, obre **Propostes d'horari** i compara-les. El millor valor de cada columna surt en verd:

| Columna | Què compta |
|---|---|
| Desiderates sense complir | Les peticions del professorat que no s'han pogut respectar |
| Hores lliures dels docents entre classes | Les de tota la setmana, sumant tots els docents |
| Guàrdies que falten | Les hores sense prou docents de guàrdia |
| Altres problemes | Els que a «Retoca» sortirien en vermell |

Clica **Posa aquesta** i mira-te-la com qualsevol altre horari. En pots posar una altra tantes vegades com vulguis, també la que hi havia abans. Si s'haguessin de perdre retocs fets a mà, primer t'ho pregunta. Si canvies dades que hi intervenen, les propostes deixen de valer i cal tornar-les a generar.

### Veure què ha canviat

*Des de la versió 0.12.*

![Canvis respecte de l'horari anterior](img/17-canvis.png)

Després de tornar a generar, obre **Canvis respecte de l'horari anterior**. Diu, per a cada matèria i grup, quines hores ha deixat i quines té ara. Pots cercar-hi un docent o un grup.

Si t'agradava més el d'abans, clica **Torna a l'horari anterior**. Els dos horaris s'intercanvien: si canvies d'idea, hi pots tornar igual. Només es desa l'horari d'abans de l'última generació; per anar més enrere, fes servir les [còpies de seguretat](#11-còpies-de-seguretat).

### Si no surt cap horari

El programa explica el motiu a la mateixa pantalla, i tots els detalls queden al [Registre](#12-registre): què s'ha demanat, on s'ha encallat i què passaria si s'afluixés cada regla. Vegeu també [Problemes i solucions](#13-problemes-i-solucions).

---

## 7. Pas 5: Retoca

![Pantalla Retoca, amb una classe triada](img/10-retoca.png)

### Moure una classe

1. Tria si ho vols veure **per grup** o **per docent**, i quin.
2. Clica la classe que vols moure.
3. Clica l'hora on la vols.

En triar la classe, cada hora es pinta d'un color:

| Color | Què vol dir |
|---|---|
| **Verd** | Cap problema |
| **Taronja** | Es pot, però trenca alguna cosa. El programa diu què i et deixa decidir |
| **Gris** | No hi pot anar |

Si el grup ja té classe en aquella hora, les dues **s'intercanvien**. Les files «Alhora» i les sessions de més d'una hora es mouen senceres. Per deixar-ho córrer, prem **Esc**.

**Desfés l'últim canvi** torna enrere.

### Fixar classes

*Des de la versió 0.12.*

![Pantalla Retoca, amb dues classes fixades](img/16-fixades.png)

Si una classe ja t'agrada on és, fixa-la: en tornar a generar, no es mourà.

1. Clica la classe.
2. Clica el botó de la xinxeta, **Fixa la classe triada**.

Les classes fixades porten una xinxeta. Es fixa la sessió sencera, amb tot el que va «Alhora». Per treure-ho, tria la classe i torna a clicar el botó, o clica **Deixa-les anar totes**.

- Una classe fixada la pots moure tu, però no s'intercanvia quan en mous una altra.
- Si canvies el docent o l'aula a «Càrrega», l'hora es conserva. Si en treus l'assignació, el programa t'avisa que ja no hi és.
- Si una classe fixada no pot ser on és (per una reunió, per exemple), el programa ho diu i no genera res fins que la mous o la deixes anar.

> **Consell:** com més classes fixes, menys marge té el programa per trobar un horari.

### Moure càrrecs

Les hores de càrrec es mouen igual, però només des de la vista **per docent**. Les guàrdies es veuen però no es mouen: es tornen a repartir soles.

### Problemes pendents

A dalt hi ha la llista de tot el que l'horari del bloc no compleix, vingui d'un retoc o no. Clica un problema per veure'l a l'horari: en **vermell**, el que cal resoldre; en **taronja**, les desiderates no obligatòries que no es compleixen. Desapareix sol quan es resol. La llista es pot descarregar en Excel, amb una columna que diu si cal resoldre-ho.

---

## 8. Pas 6: Exporta a iEduca

![Pantalla Exporta](img/11-exporta.png)

1. **Revisa els avisos**, en marró. Diuen, per exemple, si un bloc encara no té horari o si falta un codi.
2. **Posa els codis d'iEduca** de les hores sense grup: guàrdies, reunions i càrrecs. Si en deixes un de buit, aquelles hores no surten al fitxer.
3. Si hi ha matèries trimestrals, posa les **dates dels trimestres**.
4. Clica el botó de dalt a la dreta, **Descarrega per a iEduca**.
5. Importa el fitxer a iEduca.

Els codis de docents, grups, matèries i aules, i els números de les franges, han de ser els mateixos que a iEduca.

---

## 9. Descarregar i imprimir

| Què vols | On és |
|---|---|
| Una llista | **Descarrega l'Excel**, a cada llista. Surten només les files que es veuen, en el mateix ordre |
| Totes les llistes | **Descarrega-ho tot (Excel)**, a baix a l'esquerra |
| Un horari, o tots | «Genera», botons de la dreta: Excel o impressió |
| Un PDF | Clica **Imprimeix** i tria «Desa com a PDF» a la finestra d'impressió |
| Els problemes pendents | «Retoca», **Problemes pendents** |
| El fitxer per a iEduca | «Exporta» |

«Descarrega-ho tot» també porta les desiderates, les regles, les guàrdies i les reunions, i serveix per crear un altre horari.

---

## 10. Importar fitxers d'Excel

### Com es fa

1. **Descarrega la plantilla** amb la icona petita que hi ha al costat del text de la llista.
2. Omple-la. La fila 2 és un exemple i no s'importa. Cada columna porta una explicació, i hi ha un full d'instruccions.
3. Clica **Importa un fitxer**.

També pots descarregar la llista, modificar-la i tornar-la a importar. Un fitxer fet en un idioma es pot importar encara que en tinguis triat un altre.

S'accepten fitxers `.xlsx` i llistats d'iEduca. Si tens un `.xls` antic, desa'l abans com a `.xlsx`.

### Què passa amb el que ja hi havia

| Què importes | Què fa |
|---|---|
| **Dades** (professorat, grups…) | Afegeix el que és nou i actualitza el que té el mateix codi. No esborra res, i un camp buit no canvia el que hi havia |
| **Assignacions** | Substitueix les de cada parella de grup i matèria que surt al fitxer |
| **Càrrecs** | Substitueix el càrrec si aquell docent ja el tenia |
| **Hores per grup** | Canvia només les columnes i les cel·les que omplis. Per treure un desdoblament, escriu «Cap» |
| **Desiderates** | Canvia només les dels docents amb alguna petició al fitxer |

Si hi ha un error a les assignacions, els càrrecs, les hores per grup o les desiderates, **no s'importa res** i el programa diu quines files s'han de corregir.

---

## 11. Còpies de seguretat

![Pantalla Còpies de seguretat](img/12-copies.png)

El programa en fa soles en obrir-se i abans d'importar, generar, modificar, esborrar o recuperar. Es conserven les 30 últimes automàtiques i totes les que facis a mà.

- **Fes una còpia ara:** abans d'un canvi important.
- **Recupera:** torna a les dades d'aquell moment, també els codis d'iEduca i les dates dels trimestres. Només es mantenen l'institut i el curs d'ara. Abans, es desa una còpia de com estan ara.
- **Descarrega les dades:** baixa l'horari sencer en un fitxer `.db`. El nom porta la data i l'hora; el de «Descarrega-ho tot (Excel)», també.

Si una còpia surt com a **Malmesa**, el seu fitxer s'ha espatllat i no es pot recuperar. Fes servir la d'abans o la de després. El programa no l'esborra, i la resta de còpies continuen servint.

Si el que s'ha espatllat és l'horari mateix, a «Institut i curs» surt com a **Malmès**. Clica **Mira les còpies** i recupera'n una.

> **Important:** les còpies són al mateix ordinador. Per si s'espatlla, fes servir «Descarrega les dades» de tant en tant i desa el fitxer en un altre lloc.

El programa t'ho recorda a baix a la dreta si no ho has fet mai, o si fa 14 dies o més i has canviat alguna cosa des de llavors. També compta «Descarrega-ho tot (Excel)».

### Portar un horari a un altre ordinador

1. A l'ordinador d'origen, clica **Descarrega les dades**.
2. A l'altre, a la pantalla «Institut i curs», clica **Tria el fitxer…** a «Importa un horari ja fet».

No es sincronitzen: si treballeu en dos ordinadors, aneu amb compte de saber quina és la versió bona.

---

## 12. Registre

![Pantalla Registre](img/13-registre.png)

Apunta els canvis, les importacions, les generacions, les descàrregues i els errors. Mirar pantalles no s'hi apunta. Es pot filtrar, ordenar i descarregar.

Serveix sobretot per saber **per què un horari no ha sortit**: busca la línia «Genera l'horari» amb el resultat «Error».

Es desa només al teu ordinador, i pot portar codis i noms del professorat: compte si l'envies a algú.

---

## 13. Problemes i solucions

### No surt cap horari

Prova, per aquest ordre:

1. **Llegeix el motiu** que surt a la pantalla.
2. A «Càrrega», mira si algun grup o docent diu **No hi caben** o **Sobren**.
3. Treu desiderates **obligatòries**, o deixa-les com a preferències.
4. Puja el màxim d'**hores lliures** del professorat, o treu el mínim d'hores al dia.
5. Desmarca **Els grups sense hores lliures entremig**.
6. A «Hores per grup», posa que algun grup **pot començar més tard**.
7. Passa classes de les **aules** més plenes a unes altres.
8. Prova **Genera tots els blocs**: potser un bloc ja fet no deixa lloc al nou.

### «L'aula necessita més hores de les que hi caben»

Hi ha massa classes a la mateixa aula. Canvia l'aula d'algunes a «Assignacions», o el torn d'algun grup.

### Diu que les dades han canviat

Has modificat alguna cosa després de generar. L'horari es continua veient, però potser ja no hi correspon. Torna'l a generar quan acabis els canvis.

### Falten docents de guàrdia

Puja el màxim de guàrdies per docent o demana'n menys a cada hora, a «Regles i guàrdies». Si algú ja té plenes les hores de permanència, no se li'n posen més.

### Un fitxer no s'importa

El missatge diu la fila i el motiu. El més habitual és un codi que no existeix a «Dades» o una columna amb un altre nom. Fes servir la plantilla.

### He esborrat o canviat una cosa per error

Ves a **Còpies de seguretat** i recupera la d'abans del canvi. A «Retoca» pots fer servir **Desfés l'últim canvi**.

### Diu que uns codis només es diferencien per les majúscules

L'horari es va fer amb una versió antiga, que deixava crear codis com `P1` i `p1`. El programa no els ajunta mai pel seu compte. Si són la mateixa persona, grup, matèria o aula, passa les classes a un dels dos i esborra l'altre. Mentrestant, cada classe va al codi escrit exactament igual.

### Diu que un codi no existeix però encara surt en algun lloc

Ve d'una versió antiga o d'un fitxer modificat fora del programa. L'avís de «Dades» diu on surt. Corregeix-ho allà. Si no ho trobes a la pantalla, crea el codi amb el mateix nom i esborra'l: així se'n van les restes.

### No trobo el programa obert

Obre Horaria com sempre: si ja estava engegat, torna a sortir la pestanya.

### El programa diu que no troba el motor FET

Els instal·ladors ja el porten. Si has obert el programa sense instal·lar-lo, cal el paquet `fet`.

Si trobes un error, el pots explicar a la pàgina d'[incidències de GitHub](https://github.com/xavigaya/horaria/issues). És pública: **no hi pengis mai dades del centre ni noms de persones**.

---

## 14. Vocabulari

| Paraula | Què vol dir |
|---|---|
| **Assignació** | Una matèria que un docent fa a un grup, amb les hores setmanals |
| **Bloc** | Departament o estudis que comparteixen horaris i professorat |
| **Càrrega** | El conjunt de totes les assignacions |
| **Codocència** | Dos o més docents a la mateixa classe |
| **Desdoblament** | Grup format per una part dels alumnes d'un altre |
| **Desiderata** | El que un docent demana per al seu horari |
| **Franja** | Cada hora del dia, de classe o d'esbarjo |
| **Guàrdia** | Hora en què un docent està disponible per substituir un company absent |
| **Permanència** | Hores al centre que no són de classe: guàrdies, reunions i alguns càrrecs |
| **Repartiment** | Com es parteixen les hores d'una matèria durant la setmana |
| **Sessió** | Una classe seguida, d'una hora o més |

---

## 15. Privadesa i llicència

Les dades es desen només al teu ordinador:

- **Windows:** `%LOCALAPPDATA%\Horaria\dades`
- **Linux:** `~/.local/share/horaria`

Els noms del professorat són dades personals. També surten als Excel, a les còpies i al Registre: tracta aquests fitxers amb cura.

© 2026 xavigaya, Claude i Codex.

Horaria és programari lliure, amb la [llicència AGPL versió 3](../LICENSE), la mateixa que el motor [FET](https://www.lalescu.ro/liviu/fet/), de Liviu Lalescu i Volker Dirr, que és qui col·loca les classes.
