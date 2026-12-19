# EPG Course Automation — V0.17 (Windows)


## Nouveau : Drive → EPG Express

Pour une playlist **déjà présente dans Google Drive**, ce raccourci évite le téléchargement, la copie des vidéos, le transfert et les scripts Console. Le mode **Playlist locale** de V0.15 reste disponible avec son processus complet, les PDF et le suivi individuel.

1. Lancez `START_EPG.bat`, choisissez **Drive → EPG Express** dans la barre latérale, sélectionnez votre compte Google Drive rclone et collez le lien du dossier Google Drive.
2. Facultatif : renseignez le nombre de vidéos attendu (par exemple 30). Cliquez sur **Analyser / reprendre la playlist**. Le dossier doit contenir directement les vidéos numérotées `001 - ...`, `002 - ...`, etc. Une numérotation absente, dupliquée ou discontinue bloque l’import. La liste, les identifiants et les URLs `/preview` sont affichés.
3. Cliquez sur **Proposer les titres, la description et les objectifs avec ChatGPT**, ou renseignez le plan sans IA. Modifiez les titres du module, les chapitres, les vidéos et leurs descriptions dans le tableau, puis validez. Le mode Express impose exactement un chapitre par vidéo, dans l’ordre. Le volume horaire est facultatif ; aucune durée n’est inventée. Un code distinct dérivé du titre et du dossier est proposé si nécessaire.
4. La couverture locale 1600 × 900 utilise le **logo officiel fourni par EPG**, le séparateur orange et E-LEARNING. L’option premium permet d’importer une image générée séparément dans ChatGPT ; le prompt et le logo sont disponibles dans l’application.
5. Si un brouillon existe déjà, saisissez son URL et recopiez exactement son titre, son code et ses chapitres dans le plan avant de le verrouiller. L’inspection en lecture seule détecte les éléments inattendus. Sinon, confirmez qu’aucun brouillon correspondant n’existe. Vérifiez l’accès Drive aux vidéos depuis un compte étudiant, puis cliquez sur **CRÉER / REPRENDRE LE BROUILLON EPG**. Connectez-vous à EPG dans Chrome si demandé.
6. L’application relit la playlist avant l’import, vérifie le module, crée les chapitres, ajoute les ressources vidéo de type Lien externe et relit chaque URL sur EPG. Elle n’effectue aucune publication automatique. Une fois le brouillon complet et vérifié, les confirmations de publication, affectation, suivi et WhatsApp sont proposées comme avant.

**Reprise :** collez à nouveau le même lien et sélectionnez le même compte rclone. Le journal Express est stocké dans `%USERPROFILE%\.epg_course\express\<identifiant-du-dossier>\.epg-course.json`. Ne l’effacez pas après une erreur ; vérifiez les écritures incertaines. La playlist est verrouillée par identifiants, noms, tailles et dates de modification. Toute modification détectée bloque la reprise. Si une création de module a été interrompue, retrouvez son URL EPG avant d’essayer à nouveau. Le journal est propre à cet ordinateur et ne protège pas contre des actions parallèles effectuées ailleurs.

**Pré-requis et limites :** Google Drive doit déjà être configuré dans rclone (`rclone config`), Chrome doit être installé et le compte EPG autorisé. Ce mode ne modifie ni les fichiers Drive ni leurs permissions. Les fichiers doivent être accessibles aux étudiants ; la présence d’un lien ne garantit pas la lecture ni un éventuel besoin de clé de ressource. Codex connecté à ChatGPT est facultatif (le plan manuel reste possible) ; une génération IA peut consommer le quota. Le contenu pédagogique est proposé à partir des noms de fichiers, pas après visionnage des vidéos. La couverture locale est graphique, pas une image photoréaliste générée par IA. Les autres opérations restent soumises aux confirmations distinctes de V0.15.


## Après l’import

Pour le suivi Google Sheets, renseignez le fichier local [sheets.json](CONFIGURATION.md) et redémarrez l’application.

Consultez [DEMARRAGE_FR.txt](../DEMARRAGE_FR.txt) pour l’installation et la configuration Google. Cette version reprend les journaux V0.14.3. Ouvrez le même dossier de cours, y compris pour un brouillon déjà complet.

Le bouton d’import s’arrête au brouillon. La section **Après l’import** vous laisse confirmer séparément la publication, l’affectation individuelle, la mise à jour de la colonne N du suivi et l’envoi sur WhatsApp Web. Le nom et le numéro de module proviennent du dossier. Le titre est celui du plan enregistré. Une erreur de langue se corrige avant publication.

Une recherche ou une prévisualisation ne déclenche aucune écriture sur ces services. L’affectation est vérifiée avant de proposer le suivi et la notification. Ces deux dernières opérations peuvent ensuite être validées indépendamment. Une opération interrompue reste dans le journal local jusqu’à vérification. Un compte EPG autorisé, les droits de modification du tableau et le compte WhatsApp de l’école sont requis pour les services correspondants.

## Import de la playlist

1. Double-cliquez sur **START_EPG.bat**.
2. Indiquez le dossier de votre cours (le dossier parent contenant `Videos` et `Pdfs` si le cours contient les deux). Vérifiez la destination Google Drive (par exemple `Cours:PlateformeEPG`) et la langue.
3. Cliquez sur **LANCER TOUT LE PROCESSUS** (ou **REPRENDRE / LANCER TOUT LE PROCESSUS** si un journal existe).

L'application enchaîne automatiquement :

- détection des fichiers et association des PDF ;
- extraction locale du texte des PDF et création/validation du plan via Codex connecté à votre compte ChatGPT ;
- miniature locale 1600 × 900, sans génération IA ni API d'images ;
- enregistrement du prompt premium dans `EPG_thumbnail_prompt.txt` ;
- copie des vidéos sans compression ni conversion ;
- transfert Google Drive, vérification de taille et MD5, création des liens de lecture ;
- création ou reprise du brouillon EPG, chapitres, vidéo puis PDF natif, vérifications.

Les compteurs reflètent le journal du cours. Le message de traitement indique l'étape en cours ; les compteurs sont actualisés après l'opération ou en cas d'erreur. La page affiche le lien du brouillon à la fin. **Aucune publication automatique.** Vérifiez le plan, la lecture HD en tant qu'étudiant et l'ouverture des PDF avant de publier.

En lançant le processus, vous autorisez l'envoi à Codex des noms des fichiers et des extraits de PDF associés, la création du brouillon et les liens Google Drive accessibles en lecture à toute personne possédant le lien. Ne traitez que des contenus dont vous êtes autorisé à partager les extraits et les vidéos. Les PDF complets ne sont pas envoyés à Codex ni à Drive.

La première connexion au compte ChatGPT/Codex et à EPG reste nécessaire ; si la plateforme demande une connexion dans Chrome, connectez-vous. Les anomalies, quotas et erreurs de contrôle peuvent interrompre le processus. Ne supprimez pas le journal pour les contourner.

## V0.14.3 — Corriger la langue d’un brouillon complet

Si vous avez choisi la mauvaise langue et que les ressources sont déjà importées :

1. Fermez l’ancienne application, ouvrez cette version avec `START_EPG.bat` et sélectionnez **exactement le même dossier de cours**. Conservez `.epg-course.json`.
2. Dans la liste **Langue**, choisissez **Français** ou **English**, puis cliquez sur **PRÉPARER LA TRADUCTION**. Codex traduit le plan déjà enregistré sans changer le code, le volume horaire, les chapitres, leur ordre ou les numéros des vidéos.
3. Contrôlez la prévisualisation (titre, description, objectifs, titres et descriptions des chapitres, titres des ressources) puis cliquez sur **APPLIQUER LA TRADUCTION AU BROUILLON**.
4. L’application inspecte d’abord le brouillon, l’inventaire complet, les liens SRC et les PDF enregistrés, ainsi que tous les formulaires de modification. Elle met à jour le texte et la langue du module et les titres des vidéos et PDF existants, sans créer un deuxième module. Elle s’arrête si un formulaire, un contenu ou une identité ne correspond pas au journal ; envoyez alors les captures des formulaires correspondants.
5. Si l’opération est interrompue, ouvrez le même dossier et utilisez **REPRENDRE LA TRADUCTION**. N’éditez pas le cours en parallèle. Le journal conserve le plan source, les liens de modification et le plan traduit. Une valeur déjà traduite est reconnue sans second enregistrement. Une sauvegarde du journal avant les écritures est conservée.
6. Après confirmation, téléchargez la nouvelle miniature (ou générez une couverture premium avec le prompt actualisé) et remplacez la couverture dans EPG via **Modifier le contenu**.

Le correctif ne s’applique qu’aux brouillons complets vérifiés, pas aux modules publiés ou aux imports partiels. Le dossier Drive, les noms de stockage, les identifiants, les SRC, les PDF existants et le statut de brouillon restent inchangés. La langue des fichiers vidéo et du contenu des PDF n’est pas modifiée : la fonction traduit les métadonnées pédagogiques générées. Une couverture distante premium n’est jamais écrasée automatiquement. Le correctif n’envoie que le plan existant à Codex, sans renvoyer les fichiers ou leurs extraits. Si Codex est indisponible, importez manuellement un JSON traduit de même structure. Les routes/formulaires de modification sont volontairement stricts ; l’édition automatique est bloquée si l’interface EPG diffère.

## Miniature (sans intervention obligatoire)

La couverture locale est créée avec Pillow : palette et illustration géométrique selon le sujet reconnu, titre, langue, nombre de vidéos et de chapitres. C'est une couverture graphique déterministe, pas une photographie IA. Une couverture déjà validée pour le plan est conservée. Une ancienne proposition non validée ne bloque plus le lancement ; elle n'est pas sélectionnée automatiquement et son fichier reste conservé.

Si vous souhaitez une image plus élaborée, ouvrez **Miniature et prompt premium (facultatif)** :
- copiez le prompt, ou téléchargez `EPG_thumbnail_prompt.txt` ;
- ouvrez ChatGPT, joignez éventuellement la référence EPG téléchargeable et le logo officiel, et générez votre couverture ;
- importez PNG/JPG/WebP, examinez l'aperçu puis cliquez **Enregistrer cette miniature**. Image normalisée en JPG 1600 × 900 sous 5 Mo, sans déformation ni recadrage ; les formats non 16:9 ont des marges.
- si le brouillon n'existe pas encore, la couverture sélectionnée sera utilisée automatiquement lors de l'import ;
- si le brouillon existe déjà, téléchargez l'image et remplacez-la dans EPG via « Modifier le contenu ». Une nouvelle image locale ne change pas automatiquement la couverture distante. Ne relancez pas l'import pour ce seul changement.

## Utilisation étape par étape (facultatif)

Activez le bouton bascule **Mode étape par étape** pour afficher :
1. Générer et valider le plan.
2. Créer la miniature locale.
3. Préparer les vidéos.
4. Transférer les vidéos vers Google Drive.
5. Générer les liens SRC.
6. Importer / reprendre sur EPG.

Les étapes dépendantes restent désactivées tant que leurs prérequis ne sont pas satisfaits. Le mode avancé contient également un plan JSON manuel de secours, une inspection du brouillon (lecture seule), la configuration Drive, le bouton de connexion Chrome, les contrôles de connexion et les indications pédagogiques/visuelles facultatives.

Vous n'avez pas besoin de remplir les indications pédagogiques pour un cours dont les PDF sont lisibles. Elles permettent uniquement d'orienter le résultat.

## Deux playlists en même temps

Utilisez deux onglets indépendants du même serveur local `http://127.0.0.1:8501` (ou deux instances sur des ports distincts). Choisissez **deux dossiers sources différents** avec des cours de titre/code et destinations finales distincts, puis lancez chacun. Les opérations locales et les transferts Drive peuvent se chevaucher. Les imports EPG s'effectuent successivement : un verrou entre les instances évite d'ouvrir simultanément le même profil Chrome EPG. Un cours peut donc attendre automatiquement que Chrome soit libre. Ne lancez pas V0.13 et V0.14 en même temps sur le même profil. Ne modifiez pas les dossiers en cours de traitement.

Le verrou du dossier source empêche deux instances V0.14 de traiter le même cours simultanément. Un verrou est libéré quand le processus se termine ; il n'est pas nécessaire d'effacer les fichiers de verrou.

## Reprendre après une erreur (y compris délai PDF)

La V0.14 porte le délai de navigation à 120 s et le délai d'enregistrement à 180 s. Si le clic d'enregistrement d'une ressource expire, l'application attend jusqu'à 30 s supplémentaires pour la redirection, puis vérifie l'état réel du brouillon. Si la ressource est confirmée, elle continue sans second envoi. Sinon elle conserve l'état incertain et s'arrête pour éviter un doublon.

Ouvrez le même dossier et cliquez sur **REPRENDRE / LANCER TOUT LE PROCESSUS**. Les contrôles d'intégrité et les liens déjà créés sont vérifiés. Une ressource déjà présente est vérifiée, jamais recréée à l'aveugle. Si la création initiale d'un module est incertaine, retrouvez son URL et renseignez-la sous Réglages avancés. V0.14.1 : si une ressource est en attente, une nouvelle pression sur Reprendre autorise une seule tentative supplémentaire de CETTE ressource, après deux inventaires concordants du brouillon et une attente (30 s pour les journaux anciens ; au moins 180 s depuis le précédent envoi horodaté et au moins 20 s entre les inspections). Une ressource retrouvée est vérifiée sans nouvel envoi. Si un inventaire est ambigu, si la ressource autrefois confirmée a disparu ou si l'état du chapitre est incertain, la reprise reste bloquée. Si le nouvel envoi échoue, le journal conserve le verrou et le message de validation EPG disponible. Ce contrôle d’interface réduit le risque de doublons mais ne remplace pas une garantie d’idempotence côté serveur. Ne faites aucun autre import ou édition concurrente du même module. Ne supprimez pas les verrous du journal. L’import laisse le module en brouillon. La publication est une étape distincte soumise à confirmation.

## Fichiers et associations PDF (compatibilité V0.13)

Sélectionnez le dossier parent pour les cours combinés. Exemple :

    Final/
      Videos/
        EPG_M05_CH01.mp4
        EPG_M05_CH02.mp4
      Pdfs/
        EPG_M05_CH01_support.pdf
        EPG_M05_CH02_support.pdf

Les noms de base exacts restent acceptés. Les suffixes PDF reconnus : `_support`, `_support_de_cours`, `_cours`, `_document`, `_PDF`, `_lesson`, `_course_material` (espace, tiret, point et soulignement acceptés). Aucun original n'est renommé. Les identifiants de module et de chapitre restent intacts. Les correspondances manquantes/ambiguës bloquent le processus ; les PDF supplémentaires sans vidéo sont signalés et exclus. Si les PDF ont été ajoutés à un cours vidéo seul non commencé, le lancement peut actualiser les associations et archiver l'ancien journal. Un cours déjà préparé/importé ne peut pas être automatiquement converti.

PyMuPDF extrait au maximum les 8 premières pages, 5 000 caractères par PDF, 90 000 caractères au total. Aucun OCR intégré ; les PDFs scannés sans texte, protégés ou illisibles peuvent nécessiter un plan manuel. Les titres doivent être vérifiés ; un code de module généré n'est pas garanti unique. Un plan utilisé pour préparer ou importer un cours reste verrouillé. Un ancien plan générique non préparé peut être régénéré à partir des PDF.

Un cours de 13 vidéos et 13 PDF doit créer 13 chapitres et 26 ressources. Les PDF (≤20 000 000 octets) sont importés directement dans EPG, après la vidéo de chaque chapitre. L'empreinte SHA-256 locale de chaque PDF est contrôlée. Si le formulaire de modification fournit un lien de téléchargement EPG sûr et non ambigu, le SHA-256 distant est vérifié ; sinon le type, titre, nom de fichier et taille affichée sont vérifiés. Ces métadonnées ne garantissent pas l'intégrité distante octet par octet. L'ordre réel vidéo/PDF est vérifié, mais un ordre inattendu n'est pas corrigé automatiquement. Les originaux restent intacts.

## Google Drive et qualité

V0.14.2 : les noms de comptes rclone sont détectés localement. Si un seul compte est configuré, il devient la destination proposée ; avec plusieurs comptes, vérifiez le nom affiché. L'application ne verrouille plus une destination avant d'avoir réussi l'inventaire de lecture initial. Un ancien journal qui a mémorisé un compte absent de la configuration, sans aucune écriture ou ressource confirmée, peut être corrigé en choisissant le compte valide. Le journal précédent est sauvegardé. Si des écritures ont été tentées ou des liens confirmés, le verrou reste actif. Ne changez pas de compte en cours de transfert. Si les compteurs locaux sont à zéro mais que le cours a déjà été créé sur EPG, renseignez **l'URL exacte du brouillon existant** dans Réglages avancés avant la reprise ; le programme doit retrouver le module, pas en créer un nouveau.

Lot par défaut : 5 vidéos, 2 transferts simultanés, blocs de 64 Mio. Les réglages avancés permettent 1/5/10 vidéos par lot, 1/2/3/5 transferts, 32/64/128 Mio. Chaque vidéo préparée est copiée sans réencodage ; rclone utilise une copie immutable, vérifie la taille et le MD5. Une vidéo distante identique confirmée n'est pas réenvoyée. Ne modifiez pas les fichiers pendant le transfert. Les liens restent associés aux IDs Drive confirmés.

Si FFprobe est installé, le seuil de résolution par défaut est 480p (petit côté), réglable sur 720p ou 1080p ; sinon le seuil est désactivé et l'application l'indique. Installez FFmpeg si nécessaire : `winget install -e --id Gyan.FFmpeg`. Aucun fichier n'est converti. L'intégrité binaire ne garantit pas la résolution de lecture dans Drive, qui peut encore traiter la version HD : vérifiez la lecture après traitement.

## Mise à jour depuis V0.13 ou V0.14.x

1. Fermez le CMD de l'ancienne application (Ctrl+C), ainsi que ses sessions Chrome automatisées.
2. Extrayez la nouvelle archive complète. Vous pouvez remplacer les fichiers de l'application dans son dossier existant et conserver `.venv`, ou extraire dans un nouveau dossier.
3. Double-cliquez sur START_EPG.bat. L'application installe/vérifie ses dépendances.
4. Indiquez le même dossier de cours. Conservez `.epg-course.json`, `EPG_PREPARED`, les miniatures et le même remote Drive. N'effacez pas les données d'un cours commencé. Le profil Chrome EPG dédié dans votre dossier utilisateur est conservé.

Aucune réinstallation de rclone, Chrome ou Codex n'est requise si V0.13 fonctionnait déjà.

## Installation unique (nouveau PC)

- Python 3.12 ou 3.13 pour Windows et Google Chrome.
- Installez rclone (`winget install Rclone.Rclone`) et configurez votre remote via `rclone config`, Google Drive et autorisation OAuth. Vérifiez avec `rclone lsd Cours:` (adaptez au nom réel du remote).
- Installez Node.js LTS puis, en CMD :

    npm install -g @openai/codex@latest
    codex login
    codex login status

  Choisissez **Sign in with ChatGPT** et vérifiez « Logged in using ChatGPT ». Si connexion par clé API, faites `codex logout` puis `codex login`. Ne configurez aucune clé API. Si Codex demande une initialisation du sandbox Windows, suivez les instructions officielles ; ne désactivez pas le sandbox.
- Relancez START_EPG.bat. Lors de la première connexion EPG, connectez-vous dans le Chrome dédié. Un bouton dans Réglages avancés permet aussi de se connecter.

Le plan utilise le quota inclus dans votre abonnement ChatGPT (Codex CLI officiel) ; aucun service d'image ni API facturée n'est configuré. Les quotas peuvent interrompre la génération. Aucun achat de crédits, appel API de secours ou contournement automatique n'est ajouté. Les variables d'authentification API sont écartées et la connexion ChatGPT est contrôlée avant l'appel. L'exécution utilise un contexte temporaire et le sandbox. Les extraits PDF sont traités comme données non fiables et le JSON est vérifié.

## Tests et limites

Lancez `python -m unittest discover -v` dans l’environnement de l’application. Définissez `EPG_TEST_CHROMIUM` avec le chemin complet de Chrome pour inclure les scénarios navigateur. Les tests de parcours utilisent des formulaires et des conversations simulés. Le test Streamlit inclut les confirmations et la reprise. Les comptes réels et les installations Windows peuvent présenter des formulaires, règles d’accès ou libellés différents.

Le journal et les contrôles de l’interface réduisent le risque de doublons. Un autre poste, une action simultanée ou un historique WhatsApp incomplet peuvent échapper à ces contrôles. Si l’application ne peut pas vérifier une réponse, examinez le service concerné avant de renouveler une confirmation. Aucun module ni aucune affectation ne sont supprimés automatiquement.

Les onglets et en-têtes du suivi sont contrôlés avant l’écriture. Les liens et styles de texte de la cellule sont repris lors de l’ajout. Les cellules avec formule, puces ou validation sont laissées à l’intervention de l’administrateur. Une personne peut toujours modifier la cellule entre la dernière lecture et l’écriture. Le code n’accède pas au carnet d’adresses du téléphone.

Documentation Google pour la maintenance de l’intégration
- [Application de bureau et autorisation](https://developers.google.com/workspace/sheets/api/quickstart/python)
- [Cellules et mise en forme du texte](https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets/cells)
- [Mise à jour limitée à une cellule](https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets/request#UpdateCellsRequest)
