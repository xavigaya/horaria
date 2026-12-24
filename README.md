# Horaria

Creador d'horaris per a l'institut. Funciona a l'ordinador, sense enviar dades enlloc.

Què ha de fer i què s'ha decidit: [REQUISITS.md](REQUISITS.md).

## Obrir l'aplicació

```
python3 -m app
```

S'obre al navegador, a http://127.0.0.1:8766. Per aturar-la, `Ctrl+C`.
Cal Python 3 amb `openpyxl`.

Les dades es desen a `dades/horari.db`. Per fer una còpia de seguretat, copia aquest fitxer.

## Comprovar que tot funciona

```
python3 -m unittest discover proves
```
