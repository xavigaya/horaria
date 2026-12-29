# Instalar Horaria

[Català](GUIA.md) · Castellano · [English](GUIA.en.md) · [Français](GUIA.fr.md)

No hay que instalar nada más aparte. El motor que genera los horarios (FET) ya va incluido.

## Windows 10 u 11 (64 bits)

1. Abre `Horaria-0.10.2-Windows.exe`.
2. Si sale «Windows protegió su PC», haz clic en **Más información** y **Ejecutar de todas formas**. Sale porque el programa no está firmado.
3. Sigue los pasos. No hace falta ser administrador.
4. Abre **Horaria** desde el escritorio o el menú de inicio. Se abre en el navegador.

## Linux (Debian 12, Ubuntu 24.04 o más nuevos)

1. Abre un terminal en la carpeta donde tienes el archivo.
2. Escribe `sudo apt install ./horaria_0.10.2_amd64.deb`. Hace falta internet si falta alguna pieza del sistema.
3. Abre **Horaria** desde el menú de programas.

## Cambiar el idioma

La primera vez, el programa sale en catalán. En la pantalla **Institut i curs** («Instituto y curso»), elige **Castellano**. Se recuerda para la próxima vez.

## Cerrar el programa

Haz clic en **Cierra Horaria**, abajo a la izquierda. Si solo cierras la pestaña, el programa sigue abierto; para volver, ábrelo como siempre.

## Dónde están los horarios

- **Windows:** `%LOCALAPPDATA%\Horaria\dades`
- **Linux:** `~/.local/share/horaria`

Cada persona tiene los suyos. No se borran al actualizar ni al desinstalar.

**Para llevar un horario a otro ordenador:** descarga los datos (.db) desde «Copias de seguridad». En el otro ordenador, en la pantalla inicial, usa **Importa un horario ya hecho** y elige el archivo. Lo conserva todo, también el horario generado.

También puedes copiar el archivo .db directamente en la carpeta de aquí arriba: sale en la lista al recargar la página. Si el archivo ya existe, no lo sustituyas sin tener una copia.

## Actualizar

Cierra Horaria e instala la versión nueva encima.

## Desinstalar

- **Windows:** Configuración, Aplicaciones, Horaria, Desinstalar.
- **Linux:** `sudo apt remove horaria`
