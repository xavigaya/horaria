# Manual de Horaria

[Català](MANUAL.md) · Castellano · [English](MANUAL.en.md) · [Français](MANUAL.fr.md)

Horaria crea los horarios de un instituto: tú pones quién hace qué, y el programa coloca las clases sin que ningún docente, grupo ni aula esté en dos sitios a la vez. Funciona en tu ordenador y los datos no salen de él.

Para instalarlo, mira la [guía de instalación](../installadors/GUIA.es.md). Las capturas de este manual son de un instituto inventado.

## Contenido

1. [Antes de empezar](#1-antes-de-empezar)
2. [Instituto y curso](#2-instituto-y-curso)
3. [Paso 1: Datos](#3-paso-1-datos)
4. [Paso 2: Carga](#4-paso-2-carga)
5. [Paso 3: Desideratas](#5-paso-3-desideratas)
6. [Paso 4: Genera](#6-paso-4-genera)
7. [Paso 5: Retoca](#7-paso-5-retoca)
8. [Paso 6: Exporta a iEduca](#8-paso-6-exporta-a-ieduca)
9. [Descargar e imprimir](#9-descargar-e-imprimir)
10. [Importar archivos de Excel](#10-importar-archivos-de-excel)
11. [Copias de seguridad](#11-copias-de-seguridad)
12. [Registro](#12-registro)
13. [Problemas y soluciones](#13-problemas-y-soluciones)
14. [Vocabulario](#14-vocabulario)
15. [Privacidad y licencia](#15-privacidad-y-licencia)

---

## 1. Antes de empezar

### Los seis pasos

A la izquierda están los pasos en orden. El camino habitual es este:

1. **Datos:** profesorado, grupos, materias y aulas.
2. **Carga:** qué materias tiene cada grupo, con quién y cuántas horas.
3. **Desideratas:** las horas que cada docente querría libres. Es opcional.
4. **Genera:** el programa hace el horario.
5. **Retoca:** haces cambios a mano.
6. **Exporta:** sacas el archivo para iEduca.

Puedes volver atrás siempre que quieras. Si cambias datos después de generar, el programa te avisa de que el horario ya no se corresponde.

### Los botones

Muchos botones solo tienen un icono. **Deja el ratón encima** y sale qué hacen. Los que verás más:

| Icono | Qué hace |
|---|---|
| Hoja con una flecha hacia abajo | Descarga el Excel (el azul pequeño, al lado del texto, descarga la plantilla) |
| **+** | Añade |
| Hoja con una flecha hacia arriba, en azul oscuro | Importa un archivo |
| Lápiz | Edita la fila |
| Papelera | Borra la fila (antes te pide confirmación) |
| Disquete | Guarda |

Abajo a la izquierda hay cuatro más: **Descárgalo todo (Excel)**, **Copias de seguridad**, **Registro** y **Cierra Horaria**.

### La línea de abajo del todo

Contiene la versión del programa, la licencia, el motor de horarios (con un enlace a su web) y los enlaces a este manual y al código fuente (los enlaces necesitan internet). Haz clic en **Horaria** y el número de versión para ver más detalles y copiar la versión, que va bien para informar de un error.

![Ventana con los detalles del programa](img/es/15-quant-a.png)

### Aviso de versión nueva

*Desde la versión 0.13.*

En esta misma ventana puedes marcar **Avísame cuando haya una versión nueva**. Una vez al día, el programa mira en GitHub cuál es la última. No envía ningún dato. Si hay una nueva, abajo del todo sale un enlace para descargarla: nunca se instala sola.

Si no lo marcas, el programa no se conecta nunca a internet.

A la derecha puede salir un recordatorio de guardar una [copia fuera del ordenador](#11-copias-de-seguridad).

### Los bloques

Un **bloque** es un departamento (por ejemplo, Informática) o un grupo de estudios que comparten horarios y profesorado (por ejemplo, ESO y Bachillerato).

- Los **grupos** y las **materias** son de un bloque.
- El **profesorado**, las **aulas**, las **franjas horarias** y las **reuniones** son comunes a todos.

El bloque se elige arriba a la derecha. Cada bloque se puede generar por separado o todos a la vez.

### Guardar y cerrar

En las ventanas, el cambio se guarda con el botón del disquete. Las casillas y los menús que están directamente en la pantalla, como las reglas, se guardan solos. No hay ningún botón de guardar general.

Para cerrar el programa, usa **Cierra Horaria**. Si solo cierras la pestaña del navegador, sigue abierto.

---

## 2. Instituto y curso

![Pantalla inicial, con la lista de horarios, la importación y la creación de un horario nuevo](img/es/01-institut-i-curs.png)

Es la primera pantalla. Cada instituto y curso es un horario independiente. Para volver a ella, haz clic en el recuadro de arriba a la izquierda, **Cambia de instituto o curso**.

### Elegir el idioma

Arriba a la derecha: catalán, castellano, inglés o francés. Cambia las pantallas, los mensajes y los Excel. Lo que escribe el centro (nombres de grupos, materias…) no se traduce.

### Crear un horario nuevo

En **Nuevo horario**, escribe el instituto y el curso (así: 2027-2028) y elige de qué parte:

| Parte de | Qué pasa |
|---|---|
| **De cero** | Empieza vacío, sin ningún bloque |
| **Una copia de…** | Copia un horario que ya tienes. Eliges si quieres **los datos y la carga lectiva** o **solo los datos** |
| **Un archivo descargado de Horaria** | Trae los datos de un `.xlsx` de «Descárgalo todo» o de un `.db` |

El original no se modifica nunca, y el horario nuevo empieza sin clases colocadas.

> **Consejo:** para un curso nuevo, haz una copia del curso anterior y cambia solo lo que haga falta.

### Importar un horario ya hecho

**Importa un horario ya hecho** trae un horario entero de otro ordenador:

- con un archivo **.db**, también el horario generado y los retoques;
- con el **Excel** de «Descárgalo todo», todo menos el horario generado.

Si ya tienes un horario con el mismo instituto y curso, el programa te pide otro nombre.

---

## 3. Paso 1: Datos

![Pantalla Datos, con la lista de profesorado](img/es/02-dades.png)

### Primero, los bloques

Un horario de cero no tiene ningún bloque. Crea el primero con **Nuevo bloque**, arriba a la derecha.

**El nombre importa:** si contiene «ESO» o «Batxillerat» (en catalán), el bloque empieza con los valores habituales de estos estudios; si no, con los de los ciclos formativos. Por ejemplo, «ESO y Bachillerato» funciona, pero «Bachillerato» solo, no.

| Valor de partida | ESO y Bachillerato | Ciclos |
|---|---|---|
| Turno de los grupos | Mañana | Todo el día |
| Horas seguidas de una materia | 1 | 2 |
| Docentes de guardia en cada hora | 4 | 2 |
| Los grupos empiezan cada día a primera hora | Sí | No |
| Una sesión larga puede tener el recreo en medio | No | Sí |
| Materias trimestrales | Sí | No |

Salvo las materias trimestrales, todo esto se puede cambiar después. Un bloque solo se puede borrar si no tiene grupos ni materias.

### Las cuatro listas

| Lista | Columnas | Comentarios |
|---|---|---|
| **Profesorado** | Código, Nombre, Departamento | El departamento hace falta para las reuniones de departamento. No pongas el DNI |
| **Grupos** | Código, Nombre | Los del bloque elegido |
| **Materias** | Código, Nombre, Departamento, Horas al día | «Horas al día» dice cuántas se hacen seguidas: 1, 2 o 3 |
| **Aulas** | Código, Nombre | También el gimnasio, los talleres y los laboratorios |

El **código** identifica cada cosa y no se puede repetir. Las mayúsculas no cuentan: `P1` y `p1` son el mismo código. Si tienes que exportar a iEduca, usa los mismos códigos que hay allí.

Al borrar una materia, un docente o un bloque, se borran también sus restricciones (horas que no se pueden hacer, reuniones a las que iba, reglas del bloque). Si después vuelves a usar el código, empieza de cero.

Cada lista se puede llenar con **+** o importando un archivo (véase [Importar archivos de Excel](#10-importar-archivos-de-excel)).

### Buscar, ordenar y filtrar

- **Busca…** busca en toda la lista.
- Un clic en el **título de una columna** la ordena. El segundo clic invierte el orden y el tercero lo quita.
- Bajo cada título está el **filtro** de esa columna.

Esto también funciona en «Carga», «Desideratas» y «Registro».

---

## 4. Paso 2: Carga

Tiene cinco pestañas. Empieza por comprobar las **Franjas horarias**, y después llena las **Asignaciones**.

### Franjas horarias

Son las horas del día, de lunes a viernes, iguales para todos los bloques. Cada una tiene un número, un inicio, un final y un tipo: **Clase** o **Recreo**. El número tiene que ser el mismo que tiene en iEduca.

El programa ya trae unas de partida: revisa que sean las de tu centro.

Al borrar una franja, el programa dice qué se usa en ella (clases, desideratas, reuniones…). Eso deja de contar, pero no se borra: vuelve si creas otra franja con el mismo número.

### Asignaciones

![Pestaña Asignaciones](img/es/03-carrega.png)

Cada fila dice qué materia tiene un grupo, con quién y cuántas horas a la semana.

![Ventana para editar una asignación](img/es/04-assignacio.png)

| Campo | Qué se pone |
|---|---|
| **Grupo** y **Materia** | Del bloque elegido |
| **Docente** | Se puede dejar vacío si aún no se sabe |
| **Codocentes** | Otros docentes que hacen la misma clase, separados por comas |
| **Horas semanales** | El total de la semana |
| **Reparto** | Cómo se reparten las horas: `2+1` es una sesión de dos horas y una de una. Vacío: lo decide «Horas al día» de la materia |
| **A la vez** | Una etiqueta para las filas que tienen que ir a la misma hora |
| **Trimestre** | Solo en ESO y Bachillerato, si la materia no dura todo el curso |
| **Aula** | Vacío: la del grupo |

#### Filas que van a la vez

Sirve para optativas o para clases que se tienen que hacer en el mismo momento. Pon la **misma etiqueta** (por ejemplo, `OPT1`) en todas las filas que tienen que coincidir. Tienen que tener las mismas horas y el mismo reparto.

Si estas filas parten un grupo, no toman el aula del grupo: elígela en cada fila.

#### Materias trimestrales

Cuando unas materias se relevan a lo largo del curso, pon en cada fila su trimestre y la misma etiqueta en «A la vez». Ejemplo con la etiqueta `ROT`:

| Grupo | Materia | Trimestre | A la vez |
|---|---|---|---|
| 1A | Música | 1.er | ROT |
| 1A | Plástica | 2.º | ROT |
| 1B | Plástica | 1.er | ROT |
| 1B | Música | 2.º | ROT |

Si una materia trimestral no tiene etiqueta, el programa avisa de que esa hora queda libre el resto del curso.

### Cargos

Tutoría, coordinaciones, biblioteca, guardia TIC… No tienen hora fija: el programa los pone en horas libres del horario ya generado. De cada uno se dice el docente, las horas y cómo cuenta:

| Cuenta como | Qué quiere decir |
|---|---|
| **Lectiva** | Resta de las 18 horas de clase |
| **Permanencia** | Va dentro de las 6 horas de permanencia en el centro |
| **Aparte** | No resta de ningún sitio, como las de dirección |

### Horas por grupo

![Pestaña Horas por grupo, con un desdoblamiento](img/es/05-hores-per-grup.png)

Con el lápiz se decide, para cada grupo:

- el **turno**: mañana, tarde o todo el día;
- si **empieza cada día a primera hora**;
- **a partir de qué hora y hasta cuál** tiene clase;
- las **horas semanales previstas**, para comprobar que cuadra;
- el **aula del grupo**, donde hace las clases si no se dice otra;
- si es un **desdoblamiento**.

La columna **Estado** compara las horas asignadas con las previstas: «Cuadra», «Faltan», «Sobran» o «No caben».

#### Desdoblamientos

Si un grupo es una parte de otro, en **Desdoblamiento de** pon el grupo entero de donde salen los alumnos. Así no tendrán nunca clase a la vez. Si tiene alumnos de dos grupos, pon los dos.

Los desdoblamientos de un mismo grupo sí que pueden coincidir entre ellos.

### Horas por docente

![Pestaña Horas por docente](img/es/06-hores-per-docent.png)

Suma todos los bloques. Con el lápiz se ponen las horas lectivas previstas de cada docente: 18 a jornada completa, 12 a dos tercios, 9 a media.

- **Estado** compara las clases y los cargos lectivos con las horas previstas.
- **Permanencia** dice cuántas horas tiene llenas de reuniones, guardias y cargos. El máximo son 6, o la parte proporcional si la jornada es reducida.

---

## 5. Paso 3: Desideratas

Son las horas que cada docente querría libres. **No se apuntan nunca los motivos.** Si no las recoges, pasa directamente a «Genera».

### Recogerlas con Excel

1. Haz clic en **Descarga el Excel**. Hay una fila por docente.
2. Llénalo. En cada día, pon la hora en que empiezan las clases que se quieren libres, separadas por comas: `8:40, 9:35`.
3. Haz clic en **Importa un archivo**. Las filas vacías no cambian nada.

### Ponerlas en la pantalla

![Ventana de la desiderata de un docente](img/es/07-desiderata.png)

Con el lápiz se puede pedir:

- **horas concretas**, con un máximo por docente que se elige arriba en la pantalla (de partida, 4);
- **un día o media jornada libre**;
- **no hacer la primera o la última hora**, de la mañana o de la tarde.

### Obligatorias o preferencias

- Si se marca **Obligatorio**, se cumple siempre. Si no se puede, el horario no sale.
- Si no, es una **preferencia**: el programa la cumple mientras el horario siga saliendo.

> **Consejo:** marca pocas como obligatorias. Cuantas más hay, más difícil es que salga el horario.

Después de generar, la columna **Cumplimiento** dice qué no se ha podido cumplir de cada uno: en rojo si era obligatorio, y en naranja si no.

---

## 6. Paso 4: Genera

![Pantalla Genera, con el horario de un grupo](img/es/08-genera.png)

### Comprobación antes de generar

![Comprobación antes de generar, desplegada](img/es/14-comprovacio.png)

Haz clic en **Comprobación antes de generar** para ver, en una sola lista, lo que quizás te has dejado en el bloque elegido: grupos con horas que no cuadran o sin asignaciones, clases sin docente o sin aula, y docentes con más o menos horas de las previstas. Haz clic en un título para ir donde se arregla.

Se puede generar igualmente: solo es un aviso.

### Generar

- **Genera el horario** hace el bloque elegido. Respeta las horas que el profesorado y las aulas ya tienen en los otros bloques.
- **Genera todos los bloques** los calcula juntos. Es como mejor se cumplen las reglas.

**Los grupos sin horas libres intermedias**, si está marcado, evita huecos en los horarios de los alumnos.

Puede tardar unos minutos, sobre todo si hay desideratas. Volver a generar sustituye el horario; si lo habías retocado a mano, el programa te avisa antes. Siempre se guarda una copia.

Mientras trabaja, la pantalla dice qué hace y cuánto tiempo lleva. Con el botón rojo, **Para la generación**, se detiene y se conserva el horario que había.

Mientras se genera, puedes consultarlo todo, pero no cambies los datos: si cambias alguno que interviene, el resultado se descarta y se conserva el horario que había. Tampoco se puede generar dos veces a la vez el mismo horario.

### Reglas y guardias

![Reglas del profesorado y guardias](img/es/09-regles.png)

Haz clic en **Reglas y guardias** para abrirlas.

| Regla | Para quién |
|---|---|
| Las sesiones largas pueden tener el recreo en medio | El bloque elegido |
| Horas libres entre clases, como máximo por semana | Todo el profesorado |
| El día que tiene clase, tiene al menos 2 o 3 | Todo el profesorado |
| Docentes de guardia en cada hora | El bloque elegido |
| Guardias por docente a la semana, como máximo | Todo el profesorado |

Las **guardias** se reparten solas después de colocar las clases, entre quien tiene clase ese día. Si faltan, el programa dice en cuántas horas; míralo en la pestaña **Guardias**.

### Reuniones

Durante una reunión, quien asiste no tiene clase ni guardia. Las hay de dos tipos:

- **De departamento:** elige el día y la hora para cada departamento.
- **Otras** (claustro, equipo directivo…): con **Añade una reunión** eliges el día, la hora, cuánto dura y quién asiste.

### Materias a ciertas horas

Para cada materia, desmarca las horas en que **no** se puede hacer. Haciendo clic en una hora, la cambias todos los días de golpe.

### Ver el horario

Se puede ver **por grupo**, **por docente**, **por aula** o las **guardias**. Los botones de la derecha descargan o imprimen lo que se ve, o todos los horarios de golpe.

### Comparar varias propuestas

*Desde la versión 0.13.*

![Tres propuestas de horario para elegir](img/es/18-propostes.png)

En **Propuestas** puedes elegir cuántos horarios quieres, hasta cinco. Al generar, el programa los hace uno tras otro y el horario que tienes **no cambia**. Cada uno tarda como una generación normal.

Después, abre **Propuestas de horario** y compáralas. El mejor valor de cada columna sale en verde:

| Columna | Qué cuenta |
|---|---|
| Desideratas sin cumplir | Las peticiones del profesorado que no se han podido respetar |
| Horas libres de los docentes entre clases | Las de toda la semana, sumando a todos los docentes |
| Guardias que faltan | Las horas sin suficientes docentes de guardia |
| Otros problemas | Los que en «Retoca» saldrían en rojo |

Haz clic en **Pon esta** y mírala como cualquier otro horario. Puedes poner otra tantas veces como quieras, también la que había antes. Si se tuvieran que perder retoques hechos a mano, primero te lo pregunta. Si cambias datos que intervienen, las propuestas dejan de valer y hay que volver a generarlas.

### Ver qué ha cambiado

*Desde la versión 0.12.*

![Cambios respecto al horario anterior](img/es/17-canvis.png)

Después de volver a generar, abre **Cambios respecto al horario anterior**. Dice, para cada materia y grupo, qué horas ha dejado y cuáles tiene ahora. Puedes buscar un docente o un grupo.

Si te gustaba más el de antes, haz clic en **Vuelve al horario anterior**. Los dos horarios se intercambian: si cambias de idea, puedes volver a él igual. Solo se guarda el horario de antes de la última generación; para ir más atrás, usa las [copias de seguridad](#11-copias-de-seguridad).

### Si no sale ningún horario

El programa explica el motivo en la misma pantalla, y todos los detalles quedan en el [Registro](#12-registro): qué se ha pedido, dónde se ha encallado y qué pasaría si se aflojara cada regla. Véase también [Problemas y soluciones](#13-problemas-y-soluciones).

---

## 7. Paso 5: Retoca

![Pantalla Retoca, con una clase elegida](img/es/10-retoca.png)

### Mover una clase

1. Elige si lo quieres ver **por grupo** o **por docente**, y cuál.
2. Haz clic en la clase que quieres mover.
3. Haz clic en la hora donde la quieres.

Al elegir la clase, cada hora se pinta de un color:

| Color | Qué quiere decir |
|---|---|
| **Verde** | Ningún problema |
| **Naranja** | Se puede, pero rompe algo. El programa dice qué y te deja decidir |
| **Gris** | No puede ir ahí |

Si el grupo ya tiene clase en esa hora, las dos **se intercambian**. Las filas «A la vez» y las sesiones de más de una hora se mueven enteras. Para dejarlo correr, pulsa **Esc**.

**Deshaz el último cambio** vuelve atrás.

### Fijar clases

*Desde la versión 0.12.*

![Pantalla Retoca, con dos clases fijadas](img/es/16-fixades.png)

Si una clase ya te gusta donde está, fíjala: al volver a generar, no se moverá.

1. Haz clic en la clase.
2. Haz clic en el botón de la chincheta, **Fija la clase elegida**.

Las clases fijadas llevan una chincheta. Se fija la sesión entera, con todo lo que va «A la vez». Para quitarlo, elige la clase y vuelve a hacer clic en el botón, o haz clic en **Suéltalas todas**.

- Una clase fijada la puedes mover tú, pero no se intercambia cuando mueves otra.
- Si cambias el docente o el aula en «Carga», la hora se conserva. Si quitas la asignación, el programa te avisa de que ya no está.
- Si una clase fijada no puede estar donde está (por una reunión, por ejemplo), el programa lo dice y no genera nada hasta que la mueves o la sueltas.

> **Consejo:** cuantas más clases fijes, menos margen tiene el programa para encontrar un horario.

### Mover cargos

Las horas de cargo se mueven igual, pero solo desde la vista **por docente**. Las guardias se ven pero no se mueven: se vuelven a repartir solas.

### Problemas pendientes

Arriba está la lista de todo lo que el horario del bloque no cumple, venga de un retoque o no. Haz clic en un problema para verlo en el horario: en **rojo**, lo que hay que resolver; en **naranja**, las desideratas no obligatorias que no se cumplen. Desaparece solo cuando se resuelve. La lista se puede descargar en Excel, con una columna que dice si hay que resolverlo.

---

## 8. Paso 6: Exporta a iEduca

![Pantalla Exporta](img/es/11-exporta.png)

1. **Revisa los avisos**, en marrón. Dicen, por ejemplo, si un bloque aún no tiene horario o si falta un código.
2. **Pon los códigos de iEduca** de las horas sin grupo: guardias, reuniones y cargos. Si dejas uno vacío, esas horas no salen en el archivo.
3. Si hay materias trimestrales, pon las **fechas de los trimestres**.
4. Haz clic en el botón de arriba a la derecha, **Descarga para iEduca**.
5. Importa el archivo en iEduca.

Los códigos de docentes, grupos, materias y aulas, y los números de las franjas, tienen que ser los mismos que en iEduca.

---

## 9. Descargar e imprimir

| Qué quieres | Dónde está |
|---|---|
| Una lista | **Descarga el Excel**, en cada lista. Salen solo las filas que se ven, en el mismo orden |
| Todas las listas | **Descárgalo todo (Excel)**, abajo a la izquierda |
| Un horario, o todos | «Genera», botones de la derecha: Excel o impresión |
| Un PDF | Haz clic en **Imprime** y elige «Guardar como PDF» en la ventana de impresión |
| Los problemas pendientes | «Retoca», **Problemas pendientes** |
| El archivo para iEduca | «Exporta» |

«Descárgalo todo» también lleva las desideratas, las reglas, las guardias y las reuniones, y sirve para crear otro horario.

---

## 10. Importar archivos de Excel

### Cómo se hace

1. **Descarga la plantilla** con el icono pequeño que hay al lado del texto de la lista.
2. Llénala. La fila 2 es un ejemplo y no se importa. Cada columna lleva una explicación, y hay una hoja de instrucciones.
3. Haz clic en **Importa un archivo**.

También puedes descargar la lista, modificarla y volverla a importar. Un archivo hecho en un idioma se puede importar aunque tengas elegido otro.

Se aceptan archivos `.xlsx` y listados de iEduca. Si tienes un `.xls` antiguo, guárdalo antes como `.xlsx`.

### Qué pasa con lo que ya había

| Qué importas | Qué hace |
|---|---|
| **Datos** (profesorado, grupos…) | Añade lo nuevo y actualiza lo que tiene el mismo código. No borra nada, y un campo vacío no cambia lo que había |
| **Asignaciones** | Sustituye las de cada pareja de grupo y materia que sale en el archivo |
| **Cargos** | Sustituye el cargo si ese docente ya lo tenía |
| **Horas por grupo** | Cambia solo las columnas y las celdas que llenas. Para quitar un desdoblamiento, escribe «Ninguno» |
| **Desideratas** | Cambia solo las de los docentes con alguna petición en el archivo |

Si hay un error en las asignaciones, los cargos, las horas por grupo o las desideratas, **no se importa nada** y el programa dice qué filas hay que corregir.

---

## 11. Copias de seguridad

![Pantalla Copias de seguridad](img/es/12-copies.png)

El programa las hace solo al abrirse y antes de importar, generar, modificar, borrar o recuperar. Se conservan las 30 últimas automáticas y todas las que hagas a mano.

- **Haz una copia ahora:** antes de un cambio importante.
- **Recupera:** vuelve a los datos de ese momento, también los códigos de iEduca y las fechas de los trimestres. Solo se mantienen el instituto y el curso de ahora. Antes, se guarda una copia de cómo están ahora.
- **Descarga los datos:** baja el horario entero en un archivo `.db`. El nombre lleva la fecha y la hora; el de «Descárgalo todo (Excel)», también.

Si una copia sale como **Dañada**, su archivo se ha estropeado y no se puede recuperar. Usa la de antes o la de después. El programa no la borra, y el resto de copias siguen sirviendo.

Si lo que se ha estropeado es el horario mismo, en «Instituto y curso» sale como **Dañado**. Haz clic en **Ver las copias** y recupera una.

> **Importante:** las copias están en el mismo ordenador. Por si se estropea, usa «Descarga los datos» de vez en cuando y guarda el archivo en otro sitio.

El programa te lo recuerda abajo a la derecha si no lo has hecho nunca, o si hace 14 días o más y has cambiado algo desde entonces. También cuenta «Descárgalo todo (Excel)».

### Llevar un horario a otro ordenador

1. En el ordenador de origen, haz clic en **Descarga los datos**.
2. En el otro, en la pantalla «Instituto y curso», haz clic en **Elige el archivo…** en «Importa un horario ya hecho».

No se sincronizan: si trabajáis en dos ordenadores, tened cuidado de saber cuál es la versión buena.

---

## 12. Registro

![Pantalla Registro](img/es/13-registre.png)

Apunta los cambios, las importaciones, las generaciones, las descargas y los errores. Mirar pantallas no se apunta. Se puede filtrar, ordenar y descargar.

Sirve sobre todo para saber **por qué un horario no ha salido**: busca la línea «Genera el horario» con el resultado «Error».

Se guarda solo en tu ordenador, y puede contener códigos y nombres del profesorado: cuidado si lo envías a alguien.

---

## 13. Problemas y soluciones

### No sale ningún horario

Prueba, en este orden:

1. **Lee el motivo** que sale en la pantalla.
2. En «Carga», mira si algún grupo o docente dice **No caben** o **Sobran**.
3. Quita desideratas **obligatorias**, o déjalas como preferencias.
4. Sube el máximo de **horas libres** del profesorado, o quita el mínimo de horas al día.
5. Desmarca **Los grupos sin horas libres intermedias**.
6. En «Horas por grupo», pon que algún grupo **puede empezar más tarde**.
7. Pasa clases de las **aulas** más llenas a otras.
8. Prueba **Genera todos los bloques**: quizás un bloque ya hecho no deja sitio al nuevo.

### «El aula necesita más horas de las que caben»

Hay demasiadas clases en la misma aula. Cambia el aula de algunas en «Asignaciones», o el turno de algún grupo.

### Dice que los datos han cambiado

Has modificado algo después de generar. El horario se sigue viendo, pero quizás ya no se corresponde. Vuelve a generarlo cuando acabes los cambios.

### Faltan docentes de guardia

Sube el máximo de guardias por docente o pide menos en cada hora, en «Reglas y guardias». Si alguien ya tiene llenas las horas de permanencia, no se le ponen más.

### Un archivo no se importa

El mensaje dice la fila y el motivo. Lo más habitual es un código que no existe en «Datos» o una columna con otro nombre. Usa la plantilla.

### He borrado o cambiado algo por error

Ve a **Copias de seguridad** y recupera la de antes del cambio. En «Retoca» puedes usar **Deshaz el último cambio**.

### Dice que unos códigos solo se diferencian por las mayúsculas

El horario se hizo con una versión antigua, que dejaba crear códigos como `P1` y `p1`. El programa no los junta nunca por su cuenta. Si son la misma persona, grupo, materia o aula, pasa las clases a uno de los dos y borra el otro. Mientras tanto, cada clase va al código escrito exactamente igual.

### Dice que un código no existe pero aún sale en algún sitio

Viene de una versión antigua o de un archivo modificado fuera del programa. El aviso de «Datos» dice dónde sale. Corrígelo allí. Si no lo encuentras en la pantalla, crea el código con el mismo nombre y bórralo: así se van los restos.

### No encuentro el programa abierto

Abre Horaria como siempre: si ya estaba en marcha, vuelve a salir la pestaña.

### El programa dice que no encuentra el motor FET

Los instaladores ya lo incluyen. Si has abierto el programa sin instalarlo, hace falta el paquete `fet`.

Si encuentras un error, lo puedes explicar en la página de [incidencias de GitHub](https://github.com/xavigaya/horaria/issues). Es pública: **no cuelgues nunca datos del centro ni nombres de personas**.

---

## 14. Vocabulario

| Palabra | Qué quiere decir |
|---|---|
| **Asignación** | Una materia que un docente da a un grupo, con las horas semanales |
| **Bloque** | Departamento o estudios que comparten horarios y profesorado |
| **Carga** | El conjunto de todas las asignaciones |
| **Codocencia** | Dos o más docentes en la misma clase |
| **Desdoblamiento** | Grupo formado por una parte de los alumnos de otro |
| **Desiderata** | Lo que un docente pide para su horario |
| **Franja** | Cada hora del día, de clase o de recreo |
| **Guardia** | Hora en la que un docente está disponible para sustituir a un compañero ausente |
| **Permanencia** | Horas en el centro que no son de clase: guardias, reuniones y algunos cargos |
| **Reparto** | Cómo se reparten las horas de una materia durante la semana |
| **Sesión** | Una clase seguida, de una hora o más |

---

## 15. Privacidad y licencia

Los datos se guardan solo en tu ordenador:

- **Windows:** `%LOCALAPPDATA%\Horaria\dades`
- **Linux:** `~/.local/share/horaria`

Los nombres del profesorado son datos personales. También salen en los Excel, en las copias y en el Registro: trata estos archivos con cuidado.

© 2026 xavigaya, Claude y Codex.

Horaria es software libre, con la [licencia AGPL versión 3](../LICENSE), la misma que el motor [FET](https://www.lalescu.ro/liviu/fet/), de Liviu Lalescu y Volker Dirr, que es quien coloca las clases.
