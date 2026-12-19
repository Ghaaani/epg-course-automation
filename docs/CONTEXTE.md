# Préparer une playlist pour la plateforme EPG

L’équipe prépare régulièrement des séries de vidéos. La difficulté principale consiste à conserver leur ordre et à reprendre le bon brouillon en cas d’interruption. Une vidéo existante sur Drive et sa ressource sur la plateforme représentent deux résultats différents.

## Exemple de travail

Pour un dossier Drive de 30 vidéos numérotées, choisissez **Drive → EPG Express** et saisissez 30 comme nombre attendu. L’analyse recherche les numéros manquants ou répétés et vérifie les identifiants Drive. Le plan doit associer une vidéo à chaque chapitre. Après un contrôle de lecture, créez le brouillon ou donnez son URL pour le reprendre. Les permissions Drive restent celles du dossier source.

Pour une playlist sur le PC, gardez les PDF associés dans le dossier de travail. Contrôlez les associations avant de lancer le traitement. Cette voie peut créer des liens Drive accessibles à toute personne qui les possède. Demandez l’accord du responsable du contenu avant le partage. Les noms de fichiers et les extraits de PDF peuvent être transmis au service de génération assistée.

## Lire le bilan

| État | Interprétation et action |
| --- | --- |
| Lien à préparer | La vidéo locale attend encore son adresse de lecture. Vérifiez le transfert. |
| À importer | La ressource ne possède aucune confirmation enregistrée. |
| À contrôler | Le dernier enregistrement reste incertain. Examinez le brouillon avant de relancer. |
| Vérifié | Le journal contient une confirmation. Testez encore la lecture et les droits du compte étudiant. |

Le bilan résume le journal local. Il ne relit pas la plateforme. Un numéro de vidéo n’est pas nécessairement le numéro d’un chapitre dans un plan local qui regroupe plusieurs vidéos. Le CSV exporte la liste entière, même si l’écran affiche uniquement les éléments restants. Gardez le journal original pour la reprise.

## Pourquoi ces choix

[CourseForge](https://github.com/Akash-csee/CourseForge) organise une playlist en parcours. [Video Lesson](https://github.com/EduardoKrausME/moodle-mod_lessonvideo) distingue l’avancement de chaque chapitre. Pour EPG, la bonne unité de contrôle est la ressource. Une vidéo et son PDF peuvent réussir séparément. La démonstration reproduit ce cas sans ouvrir de compte ni toucher à une classe.

## Passer la main

Conservez le journal et les fichiers ensemble sur un espace autorisé. Notez le dernier contrôle et le lien du brouillon dans le suivi interne. Vérifiez séparément la publication, le destinataire de l’affectation, la cellule de suivi et le message proposé. Les [procédures de reprise](EXPLOITATION.md) précisent comment traiter une interruption. Les développeurs trouveront la carte des modules dans [Architecture](ARCHITECTURE.md). Le module de lecture [review.py](../review.py) ne déclenche aucune opération distante.
