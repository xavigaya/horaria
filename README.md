# Horaria

Creador d'horaris per a l'institut. Funciona a l'ordinador, sense enviar dades enlloc.

Què ha de fer i què s'ha decidit: [REQUISITS.md](REQUISITS.md).

## Obrir l'aplicació

```
python3 -m app
```

S'obre al navegador, a http://127.0.0.1:8766. Per aturar-la, `Ctrl+C`.
Cal Python 3.11 o més nou, amb `openpyxl`.

Les dades es desen a `dades/horari.db`.

## Còpies de seguretat

El programa en fa en obrir-se i abans d'importar, modificar, esborrar o recuperar. Són a `dades/copies/`.
Es conserven les 30 últimes automàtiques i totes les fetes a mà.
Per protegir-te si l'ordinador s'espatlla, fes servir «Descarrega les dades» i desa el fitxer en un altre lloc.

## Comprovar que tot funciona

```
python3 -m unittest discover proves
```
