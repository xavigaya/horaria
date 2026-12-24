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

## Passos

1. **Dades:** blocs, professorat, grups, matèries i aules.
2. **Càrrega:** qui fa cada matèria, amb quin grup i quantes hores; hores per grup i per docent; franges horàries.
   En importar un Excel de càrrega, se substitueix la de les parelles grup i matèria que hi surten.

## Còpies de seguretat

El programa en fa en obrir-se i abans d'importar, modificar, esborrar o recuperar. Són a `dades/copies/`.
Es conserven les 30 últimes automàtiques i totes les fetes a mà.
Per protegir-te si l'ordinador s'espatlla, fes servir «Descarrega les dades» i desa el fitxer en un altre lloc.

## Comprovar que tot funciona

```
python3 -m unittest discover proves
```
