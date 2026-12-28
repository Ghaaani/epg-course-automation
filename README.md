# EPG Course Automation

![Chaque vidéo trouve son PDF avant l’import](preview.webp)

[Tester le contrôle des fichiers](https://ghaaani.github.io/epg-course-automation/) · [English documentation](README.en.md)

## Contrôler les paires vidéo et PDF

Dans la démo, chaque vidéo s’attache à son PDF. Comparez **Cas à régler** et **Exemple complet**, ou collez vos propres noms de fichiers. Chaque problème se règle sur sa ligne et peut être annulé. **Copier le plan du module** donne la liste des leçons à coller dans un message. La page existe en français et en anglais. Seuls les noms sont analysés localement. Le rapport CSV contient ces noms et doit rester privé si vous utilisez des données internes.

Dans l’application Windows, ouvrez le dossier parent de `Videos` et `PDFs`. Un nom de base commun reste valide. Pour les leçons générées, un identifiant complet permet d’associer `EPG_DESIGN_V01_FR.mp4` à `EPG_DESIGN_V01_Composition.pdf`. Ne mélangez pas deux supports pour une même leçon. La reprise vérifie l’intégrité des documents. Un code incompatible ou ambigu exige une correction manuelle. La démo ne transfère aucun fichier et ne lit pas le contenu des documents.

Pour servir le simulateur, utilisez `python -m http.server 8000 --directory docs`. Les cinq tests de régression se lancent avec `python -m unittest test_course_identity -v`. Le contrôle avant import s’inspire de l’étape de revue de [Moodle](https://docs.moodle.org/503/en/Course_restore).

## Application Windows

**v0.17 · Windows · Python 3.12 ou 3.13 · Streamlit**

L’équipe de l’École Polytechnique des Génies (EPG) peut transformer une playlist en brouillon de cours avec un plan, une couverture, des chapitres et des ressources. L’application conserve un journal local pour reprendre un import interrompu.

[Contexte du projet](docs/CONTEXTE.md) · [Guide complet](docs/GUIDE.md) · [Démarrage Windows](DEMARRAGE_FR.txt) · [Suivi Google Sheets](docs/CONFIGURATION.md) · [Maintenance](CONTRIBUTING.md) · [Versions](CHANGELOG.md)

## In English

EPG Course Automation turns a playlist of course videos into a draft course on the school's e-learning platform, with an outline, a cover image, chapters and attached PDF resources. It reads numbered videos from a Google Drive folder, or uploads local videos to Drive first, and keeps a local log so an interrupted import can resume where it stopped. A no-account demo shows both an interrupted and a finished import.

**Built with** Python, Streamlit, rclone for Google Drive, Playwright for the browser steps, PyMuPDF for the PDFs, Pillow for the covers and the Codex CLI for the optional generated outline, with an offline test suite on Python 3.12 and 3.13 in GitHub Actions. The online file check is a separate page in HTML, CSS and JavaScript modules, with `localStorage`, Web Audio and Clipboard, hosted on GitHub Pages. The interface and the guides below are in French.

## Essai sans compte

Lancez l’application avec **START_EPG.bat** et choisissez **Démonstration**. Comparez les situations « Import interrompu » et « Import terminé ». Le bilan CSV présente les ressources à traiter sans inclure de nom, de lien, de titre ou de donnée étudiante. Le premier démarrage installe les dépendances. Vous pouvez explorer cet exemple sans configurer Drive, EPG ou Codex.

![Exemple de reprise avec une vidéo et un PDF à traiter](docs/demo.jpg)

## Choisir le parcours

| Vos fichiers | Mode à ouvrir | Ce que fait l’application |
| --- | --- | --- |
| Vidéos déjà numérotées dans un dossier Google Drive | **Drive → EPG Express** | Lit les métadonnées du dossier, propose un chapitre par vidéo et prépare les liens de lecture. Les permissions Drive restent inchangées. |
| Vidéos sur le PC, avec ou sans supports PDF | **Playlist locale** | Prépare les fichiers, transfère les vidéos sur Drive, crée des liens de partage et joint les PDF associés au brouillon EPG. |

> **Avant un transfert local**, vérifiez que les vidéos peuvent être visionnées par toute personne disposant du lien. Pour la génération assistée, vérifiez aussi que les noms de fichiers et les extraits PDF peuvent être transmis à Codex. [Données et accès](SECURITY.md)

## Démarrer sous Windows

1. Extrayez le projet dans un dossier distinct de vos cours. Installez Python 3.12 ou 3.13 avec le lanceur `py`, Google Chrome et rclone.
2. Dans un terminal, lancez `rclone config` et configurez Google Drive. Vérifiez la présence du compte avec `rclone listremotes --long`.
3. Pour générer un plan automatiquement, installez Node.js LTS puis exécutez `npm install -g @openai/codex` et `codex login`. Choisissez la connexion ChatGPT. Le mode Express permet aussi de saisir le plan à la main.
4. Double-cliquez sur [START_EPG.bat](START_EPG.bat). Le lanceur prépare l’environnement Python et démarre l’application sur [127.0.0.1:8501](http://127.0.0.1:8501). Gardez la fenêtre de commande ouverte.
5. Choisissez le parcours dans la barre latérale. Utilisez le profil Chrome dédié pour vous connecter à EPG lorsque l’application le demande.

### Premier essai avec deux vidéos

Dans un dossier de démonstration Drive, placez `001 - Introduction.mp4` et `002 - Exercice.mp4`. Ouvrez **Drive → EPG Express**, sélectionnez le compte, collez le lien du dossier et saisissez **2** comme nombre attendu. Cliquez sur **Analyser / reprendre la playlist**.

Vérifiez que les deux lignes sont dans l’ordre et que les liens pointent vers deux vidéos distinctes. Vous pouvez arrêter cet essai avant la création du brouillon. Pour continuer, relisez le plan et la couverture, contrôlez la lecture depuis un compte étudiant autorisé et vérifiez si un brouillon existe déjà.

## Après l’import

L’import se termine au **brouillon**. Vérifiez la langue, les chapitres, la lecture et les PDF. La publication, l’affectation individuelle, la mise à jour du tableau de suivi et l’envoi WhatsApp demandent des confirmations distinctes. Le suivi automatique nécessite une [configuration locale](docs/CONFIGURATION.md).

## Reprendre un travail

Rouvrez le même dossier local ou sélectionnez le même compte et le même lien Drive en mode Express. Gardez le fichier `.epg-course.json`. Si une création est incertaine, retrouvez son URL sur EPG avant de relancer. [Procédure de reprise et limites](docs/EXPLOITATION.md)

## Développer et tester

Les tests utilisent des exemples fictifs et des pages simulées. Dans l’environnement de l’application, exécutez `python -m unittest discover -v`. Le [guide de contribution](CONTRIBUTING.md) indique comment inclure Chrome, Node.js et FFmpeg.

- [Architecture des modules](docs/ARCHITECTURE.md)
- [Contrôles avant livraison](docs/VALIDATION.md)
- [Configuration des tests GitHub Actions](.github/workflows/tests.yml)

## Licence

Le code est distribué sous [licence MIT](LICENSE). Le nom et le logo de l’EPG appartiennent à l’école et ne sont pas couverts par cette licence.

The code is released under the [MIT License](LICENSE). The EPG name and logo belong to the school and are not covered by the license.
