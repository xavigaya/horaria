# Horaria

Creador d'horaris per a l'institut. Funciona a l'ordinador, sense enviar dades enlloc.

**[Manual d'utilització](docs/MANUAL.md)**, pas a pas i amb captures: [català](docs/MANUAL.md) · [castellano](docs/MANUAL.es.md) · [English](docs/MANUAL.en.md) · [français](docs/MANUAL.fr.md).

Què ha de fer i què s'ha decidit: [REQUISITS.md](REQUISITS.md).

## Instal·lar

Guia per a Windows i Linux: [català](installadors/GUIA.md), [castellà](installadors/GUIA.es.md), [anglès](installadors/GUIA.en.md) i [francès](installadors/GUIA.fr.md).
Els instal·ladors es baixen de la [pàgina de versions](https://github.com/xavigaya/horaria/releases/latest). Es creen amb `python3 installadors/fes.py` (en un Debian o Ubuntu, amb `7z`) i queden a `dist/`, que no es puja a GitHub.

## Obrir l'aplicació sense instal·lar-la

```
python3 -m app
```

S'obre al navegador, a http://127.0.0.1:8767 (o el port lliure següent). Per aturar-la, `Ctrl+C` o el botó «Tanca Horaria».
Cal Python 3.11 o més nou, amb `openpyxl`, i el motor d'horaris FET per generar. El motor que porten els
instal·ladors es posa amb `python3 installadors/fes.py motor`; si no hi és, es fa servir el del sistema (paquet `fet`).

Les dades es desen a la carpeta `dades/`, un fitxer per cada institut i curs.

## Passos

Primer es tria l'**institut i el curs**. Un horari nou pot començar de zero, com a còpia d'un altre (amb la càrrega o sense)
o des d'un fitxer descarregat d'Horaria. L'original no es modifica, i el nou comença sense cap horari generat.

«Importa un horari ja fet» porta un horari sencer tal com és: amb el fitxer `.db` de «Descarrega les dades», també
l'horari generat i els retocs; amb l'Excel de «Descarrega-ho tot», tot menys l'horari generat. La mateixa pantalla diu
de quina carpeta es llegeixen els horaris: un `.db` copiat allà surt a la llista en recarregar la pàgina.

1. **Dades:** blocs, professorat, grups, matèries i aules. Un horari nou comença sense cap bloc. Cada bloc és un
   departament (per exemple, Informàtica) o un grup d'estudis que comparteixen horaris i professorat (per exemple, ESO
   i Batxillerat). Si el nom diu ESO o Batxillerat, té els valors de partida d'aquests estudis (matí, una hora al dia,
   trimestres, 4 docents de guàrdia); si no, els dels cicles. En importar professorat (codi, nom i departament),
   qui ja té el mateix codi s'actualitza, i un camp buit no esborra el que hi havia. «P1» i «p1» són el mateix codi:
   no se'n poden crear tots dos, i si un horari antic els té, el programa ho avisa a «Dades» i no els ajunta sol.
2. **Càrrega:** qui fa cada matèria, amb quin grup i quantes hores; hores per grup i per docent; franges horàries.
   En importar un Excel de càrrega, se substitueix la de les parelles grup i matèria que hi surten.
   A la columna «Grup» s'hi pot posar el codi del grup o el nom.
   «Hores per grup» també s'importa: el més fàcil és descarregar-ne l'Excel, omplir-lo i tornar-lo a importar.
   Una cel·la buida no canvia res.
   L'aula es posa a cada assignació, o a «Hores per grup» com a aula del grup.
   **Desdoblaments:** si un grup és una part d'un altre, a «Hores per grup» es diu de quin («Desdoblament de»). Si té
   alumnes de dos grups, es posen tots dos. El programa no posa mai classe alhora al grup sencer i al desdoblament,
   i les hores lliures i la primera hora les mira per alumne. Els desdoblaments entre ells sí que poden coincidir.
   Avisa si les hores d'un alumne no caben a la setmana. A l'Excel, «Cap» treu el desdoblament.
   **Càrrecs** (tutoria, cap de departament, coordinacions, biblioteca, guàrdia TIC…): docent, hores setmanals i
   d'on surten: **Lectiva** (resta de les 18 hores de classe), **Permanència** (dins les 6 hores de permanència
   al centre) o **A part** (no resta d'enlloc, com les de direcció). Es posen a mà o s'importen d'un Excel. No
   tenen hora fixa: el programa les posa en hores lliures de l'horari generat, primer en forats.
   A «Hores per docent» es veu quantes hores de permanència té plenes cadascú (reunions, guàrdies i càrrecs).
   Qui fa mitja jornada en té la meitat: són proporcionals a les hores lectives previstes.
   **Matèries trimestrals** (ESO i Batxillerat): a cada assignació es tria el trimestre i, a totes les files que
   es relleven a la mateixa hora (siguin d'un grup o de diversos), es posa la mateixa etiqueta «Alhora». Per
   exemple, amb l'etiqueta ROT: 1A fa música el 1r trimestre i plàstica el 2n, i 1B al revés, amb els mateixos
   docents. Dues etiquetes diferents no comparteixen mai un docent a la mateixa hora, encara que siguin de
   trimestres diferents.
3. **Desiderates:** les hores que cada docent voldria lliures. Es descarrega l'Excel (una fila per docent),
   s'omple i s'importa, o es posen a la pantalla amb la icona del llapis. Es pot demanar: hores concretes (com a màxim les
   que fixi direcció, de sèrie 4), un dia o mitja jornada lliure, i no fer la primera o l'última hora.
   Direcció marca les **obligatòries**, que es compleixen sempre; les altres s'afegeixen mentre l'horari
   continuï sortint, repartides entre el professorat. La columna «Compliment» diu què no s'ha pogut complir.
   Les reunions tenen hora fixa, i una guàrdia només cau en una hora demanada si no hi ha ningú més.
4. **Genera:** col·loca les classes del bloc triat i ensenya la setmana per grup, docent i aula.
   Respecta torns, esbarjos, repartiment i files «Alhora», sense xocs, tampoc amb els blocs ja generats.
   Tornar a generar substitueix l'horari d'aquell bloc (abans es fa una còpia). Si mentre es genera es canvien dades
   que hi intervenen, el resultat es descarta, es conserva l'horari que hi havia i el programa ho diu.
   «Genera tots els blocs» els calcula junts i substitueix tots els horaris.
   Si una aula té més classes que hores (per exemple, 35 hores de grups de matí i al matí només n'hi caben 30),
   ho diu en entrar al pas i no prova de generar. El «Registre» guarda quins grups i matèries hi van, i el temps
   que ha trigat cada generació, surti bé o no.
   Es pot demanar que els grups no tinguin hores lliures entremig.
   Regles del professorat (per a tots els blocs): màxim d'hores lliures entre classes a la setmana i mínim
   d'hores el dia que té classe. Qui té menys hores que el mínim en total no el compleix, i qui té poques hores
   pot tenir més d'una sessió de la mateixa matèria el mateix dia.
   Reunions: les de departament (dia i hora per a cadascun) i les que s'hi afegeixin (claustre, equip directiu…),
   per a tot el professorat o per a qui es triï. A aquelles hores, qui hi va no té classe ni guàrdia, i no
   compten com a hores lliures entre classes.
   Guàrdies: es demanen per bloc (de sèrie 4 a ESO i Batxillerat i 2 als cicles) amb un màxim per docent a la
   setmana (de sèrie 5). Es reparteixen entre qui hi té classe aquell dia, en un forat o just abans o després;
   primer es cobreix ESO i Batxillerat. El programa diu on en falten.
   Les guàrdies, les reunions i els càrrecs de permanència no passen junts de les 6 hores de cada docent.
   Matèries a certes hores: per a cada matèria es desmarquen les hores (i els dies) en què no es pot fer.
   Les sessions de més d'una hora poden tenir l'esbarjo al mig (de sèrie, als cicles sí i a ESO i Batxillerat no);
   mai passen del matí a la tarda. Dues sessions de 2 hores o més d'una matèria van en dies diferents.
   A «Hores per grup» es tria, per a cada grup, a partir de quina hora i fins a quina fa classe, i si comença
   cada dia a la primera (per defecte, només a ESO i Batxillerat).
5. **Retoca:** mou classes i hores de càrrec de l'horari generat. Es clica una classe i després l'hora on es vol. En verd, les hores
   sense cap problema; en taronja, les que trenquen alguna cosa (es diu què, i es pot fer igualment); en gris, on no
   pot anar. Si el grup ja hi té classe, s'intercanvien. Les files «Alhora» i les sessions de més d'una hora es
   mouen senceres. «Desfés l'últim canvi» torna enrere. Tornar a generar el bloc esborra els retocs (abans avisa).

   Les hores de càrrec es mouen des de la vista per docent; dues del mateix docent s'intercanvien. En moure'n una,
   totes les d'aquell docent es queden on són, i les guàrdies es reparteixen de nou al voltant. Les guàrdies es veuen,
   però no es mouen.

   A dalt de l'horari, plegats, hi ha els **problemes pendents** del bloc: tot el que ara no es compleix, vingui d'un retoc o no.
   Clicant-ne un s'obre l'horari afectat, amb les hores en vermell. Cada problema desapareix quan es resol, i la
   llista es pot descarregar en Excel.

## Idiomes

A «Institut i curs» es tria català, castellà, anglès o francès. Canvia les pantalles, els missatges, el Registre i els Excel. Es recorda en
aquest ordinador. Un Excel fet en un idioma es pot importar en qualsevol altre. El que escriu el centre i el fitxer per a iEduca no es tradueixen.

## Noms i codis

Els grups i les matèries s'ensenyen pel nom a les pantalles, els horaris, els avisos i el registre. El codi es veu
a «Dades», i en una llista de tria quan dues matèries es diuen igual. Els Excel que es poden tornar a importar
porten el nom i també el codi.

## Registre

Al menú, **Registre** apunta el que passa al programa: quan s'engega i s'atura, canvis, importacions,
generacions, retocs, descàrregues i errors. Mirar pantalles no s'hi apunta. Quan un horari no surt,
hi queda tot el motiu: què s'ha demanat, fins on ha arribat el motor, quina classe no ha pogut posar i quins docents,
aules i grups es disputaven les hores, què passa si s'afluixa cada regla i quins docents i aules van més plens. Es pot filtrar, ordenar i
descarregar en Excel. Es desa a `dades/registre.log`, només en aquest ordinador; pot portar codis i noms del
professorat.

## Ordenar i filtrar

A les llistes de Dades i Càrrega, un clic al títol d'una columna l'ordena (el segon inverteix l'ordre i el tercer
el treu). Sota cada títol hi ha el filtre d'aquella columna; «Treu els filtres» ho torna a ensenyar tot.

## Descàrregues i plantilles

Cada llista té el botó «Descarrega l'Excel», amb les files que es veuen a la pantalla i en el mateix ordre.
«Descarrega-ho tot» posa totes les llistes senceres en un sol Excel, que serveix per crear un altre horari.
També porta les desiderates i, al full «Regles», les regles, les guàrdies, les reunions i les hores de les matèries.
Les plantilles porten una fila d'exemple, que no s'importa, i una explicació de cada columna.

## Còpies de seguretat

El programa en fa en obrir-se i abans d'importar, modificar, esborrar o recuperar. Són a `dades/copies/`, separades per horari.
Es conserven les 30 últimes automàtiques i totes les fetes a mà. Les malmeses es marquen a la llista i no s'esborren soles:
no compten entre les 30, no es poden recuperar i no impedeixen fer servir les altres. En recuperar-ne una, tornen també
els codis d'iEduca i les dates dels trimestres; només es mantenen l'institut i el curs. Una còpia es comprova sencera
abans de recuperar-la, i si alguna cosa falla les dades es queden com estaven.
Per protegir-te si l'ordinador s'espatlla, fes servir «Descarrega les dades» i desa el fitxer en un altre lloc.

## Comprovar que tot funciona

```
python3 -m unittest discover proves
```

## Llicència

Copyright © 2026 xavigaya, Claude i Codex.

Horaria és programari lliure: el pots fer servir, compartir i modificar amb les condicions de la
[llicència pública general GNU Affero, versió 3](LICENSE) (AGPL-3.0). Es distribueix sense cap garantia.

És la mateixa llicència que la del motor [FET](https://www.lalescu.ro/liviu/fet/), de Liviu Lalescu i Volker Dirr, que va
inclòs als instal·ladors sense modificar. El de Windows també porta Python (llicència PSF), openpyxl i et_xmlfile (MIT).
