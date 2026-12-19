# Architecture

L’application s’exécute sur le poste Windows de l’opérateur. Streamlit affiche les choix et les résultats dans un navigateur local. Playwright pilote des profils Chrome dédiés lorsqu’une opération EPG ou WhatsApp le demande. Chaque playlist possède son propre journal.

```mermaid
flowchart TD
    A[Interface Streamlit] --> B{Source des vidéos}
    B -->|Poste local| C[Analyser les vidéos et les PDF]
    B -->|Drive Express| D[Lire les métadonnées Drive]
    C --> E[Valider le plan et la couverture]
    D --> F[Valider un chapitre par vidéo]
    E --> G[Transférer et partager les vidéos]
    F --> H[Revérifier le dossier Drive]
    G --> I[Créer ou reprendre le brouillon EPG]
    H --> I
    I --> J[Contrôler les ressources]
    J --> K[Publication sur confirmation]
    K --> L[Affectation sur confirmation]
    L --> M[Suivi Sheets]
    L --> N[Notification WhatsApp]
```

Les deux dernières étapes sont indépendantes. Chacune demande une validation de l’opérateur. La vérification des liens ne suffit pas à vérifier la lecture intégrale d’une vidéo.

## Où intervenir

| Composant | Responsabilité |
| --- | --- |
| [app.py](../app.py) et [workflow.py](../workflow.py) | Interface principale, étapes locales et reprise du traitement. |
| [core.py](../core.py) et [locks.py](../locks.py) | Inventaire, validation du plan, journal, préparation et transferts rclone. Les verrous coordonnent les opérations locales. |
| [interface_express.py](../interface_express.py) et [drive_express.py](../drive_express.py) | Lecture du dossier distant, contrôle des numéros et des identifiants, sélection du plan et nouvelle lecture avant import. |
| [codex_ai.py](../codex_ai.py) et [pdf_context.py](../pdf_context.py) | Extraction locale d’extraits PDF, appel du client Codex et contrôle de la structure du plan. |
| [thumbnail.py](../thumbnail.py) et [ai_thumbnail.py](../ai_thumbnail.py) | Génération locale des couvertures et gestion des propositions de miniature. |
| [epg.py](../epg.py) et [language_change.py](../language_change.py) | Formulaires, vérification des ressources et traduction d’un brouillon complet. |
| [interface_suivi.py](../interface_suivi.py) et [suivi.py](../suivi.py) | Identité du cours, confirmations et suivi des opérations incertaines. |
| [diffusion_epg.py](../diffusion_epg.py) | Publication et affectation avec vérification du module et de l’étudiant. |
| [suivi_sheets.py](../suivi_sheets.py) et [avis_whatsapp.py](../avis_whatsapp.py) | Lecture ciblée du tableau, ajout en colonne N et notification à la conversation validée. |

## Règles à préserver

- Un parcours Express attend des numéros consécutifs de 1 à N et un identifiant Drive distinct par vidéo. Les sous-dossiers ne sont pas parcourus.
- L’import crée un brouillon ou reprend celui qui a été identifié. Une création dont le résultat reste inconnu nécessite une vérification.
- Les données du cours et le journal restent associés. Déplacer les sources ou effacer l’historique pendant une opération peut empêcher la reprise.
- Les étapes de diffusion nécessitent une confirmation distincte. Pour une opération en attente, vérifiez d’abord son résultat sur le service concerné.
