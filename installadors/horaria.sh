#!/bin/sh
# Obre Horaria. Les dades de cada persona són a la seva carpeta personal.
export PYTHONPATH=/usr/lib/horaria PYTHONDONTWRITEBYTECODE=1
exec /usr/bin/python3 -m app --dades "${XDG_DATA_HOME:-$HOME/.local/share}/horaria" "$@"
