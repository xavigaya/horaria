# Instal·lar Horaria

No cal instal·lar res més a part. El motor que genera els horaris (FET) ja hi va inclòs.

## Windows 10 o 11 (64 bits)

1. Obre `Horaria-0.8.0-Windows.exe`.
2. Si surt «Windows ha protegit l'ordinador», clica **Més informació** i **Executa igualment**. Surt perquè el programa no està signat.
3. Segueix els passos. No cal ser administrador.
4. Obre **Horaria** des de l'escriptori o el menú d'inici. S'obre al navegador.

## Linux (Debian 12, Ubuntu 24.04 o més nous)

1. Obre un terminal a la carpeta on tens el fitxer.
2. Escriu `sudo apt install ./horaria_0.8.0_amd64.deb`. Cal internet si falta alguna peça del sistema.
3. Obre **Horaria** des del menú de programes.

## Tancar el programa

Clica **Tanca Horaria**, a baix a l'esquerra. Si només tanques la pestanya, el programa continua obert; per tornar-hi, obre'l com sempre.

## On són els horaris

- **Windows:** `%LOCALAPPDATA%\Horaria\dades`
- **Linux:** `~/.local/share/horaria`

Cada persona té els seus. No s'esborren en actualitzar ni en desinstal·lar.

**Per portar un horari a un altre ordinador:** descarrega'n les dades (.db) des de «Còpies de seguretat». A l'altre ordinador, crea un «Nou horari» i, a «Parteix de», tria el fitxer descarregat.

## Actualitzar

Tanca Horaria i instal·la la versió nova a sobre.

## Desinstal·lar

- **Windows:** Configuració, Aplicacions, Horaria, Desinstal·la.
- **Linux:** `sudo apt remove horaria`
