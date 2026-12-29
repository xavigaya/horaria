# Installing Horaria

[Català](GUIA.md) · [Castellano](GUIA.es.md) · English · [Français](GUIA.fr.md)

Nothing else needs to be installed. The engine that generates the timetables (FET) is included.

## Windows 10 or 11 (64-bit)

1. Open `Horaria-0.13.1-Windows.exe`.
2. If “Windows protected your PC” appears, click **More info** and **Run anyway**. It appears because the program is not signed.
3. Follow the steps. You do not need to be an administrator.
4. Open **Horaria** from the desktop or the Start menu. It opens in the browser.

## Linux (Debian 12, Ubuntu 24.04 or newer)

1. Open a terminal in the folder where you have the file.
2. Type `sudo apt install ./horaria_0.13.1_amd64.deb`. You need internet access if any system component is missing.
3. Open **Horaria** from the applications menu.

## Changing the language

The first time, the program is in Catalan. On the **Institut i curs** (“School and year”) screen, choose **English**. It is remembered for next time.

## Closing the program

Click **Close Horaria**, at the bottom left. If you only close the tab, the program stays open; to go back to it, open it as usual.

## Where the timetables are

- **Windows:** `%LOCALAPPDATA%\Horaria\dades`
- **Linux:** `~/.local/share/horaria`

Each person has their own. They are not deleted when you update or uninstall.

**To take a timetable to another computer:** download its data (.db) from “Backups”. On the other computer, on the first screen, use **Import an existing timetable** and choose the file. Everything is kept, including the generated timetable.

You can also copy the .db file straight into the folder above: it appears in the list when you reload the page. If the file already exists, do not replace it without keeping a copy.

## Updating

Close Horaria and install the new version over the old one.

## Uninstalling

- **Windows:** Settings, Apps, Horaria, Uninstall.
- **Linux:** `sudo apt remove horaria`
