# Données et accès

Le dépôt contient le programme et des cas de démonstration. Conservez les cours, les journaux, les feuilles de suivi et les profils de navigateur dans des emplacements privés distincts.

| Fonction | Données concernées | Contrôle à effectuer |
| --- | --- | --- |
| Transfert local | Vidéos copiées sur Drive et liens de partage | Vérifiez que le contenu peut être accessible à toute personne disposant du lien. |
| Express | Noms, identifiants, tailles, dates et liens des vidéos | Testez la lecture avec le compte autorisé. Les permissions existantes restent en place. |
| Plan assisté | Noms des fichiers et extraits de PDF, selon le mode | Utilisez des contenus autorisés. Retirez les données personnelles avant l’analyse. |
| Brouillon EPG | Plan, couverture, ressources et PDF associés | Confirmez le bon module et la langue avant publication. |
| Suivi | Nom, inscription, historique, cellule et conversation | Relisez l’identité, le texte proposé et la destination avant chaque action. |

## Poste de travail

- Le lanceur écoute sur `127.0.0.1`. Gardez le service sur le poste de l’opérateur.
- Protégez les dossiers utilisateurs et les sauvegardes. Un journal peut contenir des informations nominatives et des liens donnant accès aux cours.
- Placez les paramètres Sheets et le client OAuth dans le [dossier personnel](docs/CONFIGURATION.md). Le jeton de renouvellement OAuth utilise le gestionnaire d’identifiants du poste. L’autorisation Sheets couvre les feuilles accessibles au compte connecté.
- Vérifiez le contenu de l’index Git avec `git diff --cached` avant chaque envoi. Les exclusions Git ne protègent pas les fichiers déjà suivis.

## Signaler un incident

Prévenez en privé le responsable du dépôt ou l’administration EPG. Indiquez l’étape, la version et les conditions de reproduction avec des exemples fictifs. Retirez les noms, les liens privés et les secrets de toute capture. Si un secret a été exposé, révoquez-le auprès du service concerné et vérifiez les accès avant de rétablir la connexion.
