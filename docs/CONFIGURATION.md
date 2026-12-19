# Configuration du suivi Google Sheets

Le suivi automatique est facultatif. Vous pouvez préparer et importer un cours sans donner accès à un tableur. Le bouton de suivi manuel reste disponible après affectation.

## Choisir le classeur

Ouvrez le classeur de suivi avec le compte Google autorisé. Sélectionnez l’onglet **À distance plateforme**. Vérifiez les en-têtes de la première ligne. La colonne C doit contenir « Nom et prénom » et l’en-tête de N doit commencer par « Modules étudiés ». L’application affiche les informations de K et L pour vous aider à distinguer les homonymes.

Dans une adresse de la forme `https://docs.google.com/spreadsheets/d/IDENTIFIANT/edit#gid=123`, copiez la partie entre `/d/` et `/edit` pour le champ `spreadsheet_id`. Le champ `gid` correspond au numéro de l’onglet. Il peut valoir zéro.

## Préparer le poste Windows

1. Fermez l’application dans sa fenêtre de commande avec **Ctrl+C**.
2. Dans l’Explorateur, ouvrez `%USERPROFILE%` et créez le dossier `.epg_course` s’il manque.
3. Copiez [sheets.example.json](../sheets.example.json) dans ce dossier personnel. Nommez la copie `sheets.json`. Remplacez la valeur d’exemple par l’identifiant réel entre guillemets et indiquez le numéro de l’onglet sans guillemets. Enregistrez en UTF-8. Affichez les extensions pour éviter un fichier `.json.txt`.
4. Suivez la section « Configurer Google Sheets une fois » du [guide Windows](../DEMARRAGE_FR.txt) pour obtenir un client OAuth de bureau. Placez son fichier `credentials.json` dans ce même dossier personnel. Gardez les deux fichiers hors du dépôt.
5. Relancez `START_EPG.bat`. Dans le suivi d’une affectation, ouvrez le lien du tableau et vérifiez l’onglet avant de demander la lecture. Lors de la première connexion, choisissez le compte de l’école disposant du droit de modification.

L’application lit la destination au démarrage. Si le fichier est absent ou invalide, la connexion automatique reste inactive. Après une correction, arrêtez et relancez le processus. Si la connexion a expiré, utilisez **Reconnecter Google Sheets**.

## Vérifier le résultat

Sur un dossier de démonstration autorisé, relisez le nom, la filière, le numéro de ligne, le texte précédent et l’ajout proposé. La confirmation vise uniquement la cellule N de la ligne choisie. Un module identique peut être validé sans nouvel ajout. Si un titre est en conflit, vérifiez le tableau manuellement.

Si la réponse réseau est incertaine, ouvrez la cellule et vérifiez son contenu avant de résoudre l’étape dans l’application. Conservez le journal de la playlist.
