# Installer Horaria

[Català](GUIA.md) · [Castellano](GUIA.es.md) · [English](GUIA.en.md) · Français

Il n'y a rien d'autre à installer. Le moteur qui génère les emplois du temps (FET) est inclus.

## Windows 10 ou 11 (64 bits)

1. Ouvrez `Horaria-0.10.2-Windows.exe`.
2. Si « Windows a protégé votre ordinateur » s'affiche, cliquez sur **Informations complémentaires** puis **Exécuter quand même**. Ce message apparaît car le programme n'est pas signé.
3. Suivez les étapes. Il n'est pas nécessaire d'être administrateur.
4. Ouvrez **Horaria** depuis le bureau ou le menu Démarrer. Il s'ouvre dans le navigateur.

## Linux (Debian 12, Ubuntu 24.04 ou plus récents)

1. Ouvrez un terminal dans le dossier où se trouve le fichier.
2. Tapez `sudo apt install ./horaria_0.10.2_amd64.deb`. Une connexion internet est nécessaire s'il manque un composant du système.
3. Ouvrez **Horaria** depuis le menu des applications.

## Changer la langue

La première fois, le programme est en catalan. Sur l'écran **Institut i curs** (« Établissement et année »), choisissez **Français**. Ce choix est conservé pour la prochaine fois.

## Fermer le programme

Cliquez sur **Fermer Horaria**, en bas à gauche. Si vous fermez seulement l'onglet, le programme reste ouvert ; pour y revenir, ouvrez-le comme d'habitude.

## Où sont les emplois du temps

- **Windows :** `%LOCALAPPDATA%\Horaria\dades`
- **Linux :** `~/.local/share/horaria`

Chaque personne a les siens. Ils ne sont pas supprimés lors d'une mise à jour ou d'une désinstallation.

**Pour transférer un emploi du temps sur un autre ordinateur :** téléchargez ses données (.db) depuis « Sauvegardes ». Sur l'autre ordinateur, sur l'écran initial, utilisez **Importer un emploi du temps existant** et choisissez le fichier. Tout est conservé, y compris l'emploi du temps généré.

Vous pouvez aussi copier le fichier .db directement dans le dossier ci-dessus : il apparaît dans la liste en rechargeant la page. Si le fichier existe déjà, ne le remplacez pas sans en garder une copie.

## Mettre à jour

Fermez Horaria et installez la nouvelle version par-dessus.

## Désinstaller

- **Windows :** Paramètres, Applications, Horaria, Désinstaller.
- **Linux :** `sudo apt remove horaria`
