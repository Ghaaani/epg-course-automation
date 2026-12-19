# Validation du dépôt

Les vérifications du 19 décembre 2026 ont été effectuées localement sous Linux avec Chromium en mode sans interface, Node.js, FFmpeg et FFprobe. Les formulaires distants et les échanges sont simulés.

| Code testé | Python | Réussis | Échecs | Ignorés |
| --- | --- | ---: | ---: | ---: |
| Interface et bilan v0.17 | 3.12 | 191 | 0 | 0 |
| Interface et bilan v0.17 | 3.13 | 191 | 0 | 0 |
| Archive v0.16 avant adaptation | 3.12 | 182 | 0 | 0 |
| Import v0.15 avec configuration locale | 3.12 | 175 | 0 | 0 |
| Import v0.16 avec configuration locale | 3.12 | 187 | 0 | 0 |
| Import v0.16 avec configuration locale | 3.13 | 187 | 0 | 0 |

Le [relevé historique de l’archive](TESTS_V0.16.txt) mentionne neuf tests ignorés faute de Chromium. Ces scénarios ont été exécutés lors des vérifications ci-dessus. Les cinq tests supplémentaires portent sur la configuration locale du tableur, y compris l’absence de cible et le refus des identifiants invalides.

## Contrôles restant à réaliser sur un poste de l’école

- [ ] Ouvrir le lanceur Windows et vérifier la connexion à l’adresse locale.
- [ ] Sur un cours de démonstration autorisé, vérifier les comptes rclone, Chrome et EPG.
- [ ] Vérifier les formulaires actuels et les permissions de lecture d’une vidéo et d’un PDF.
- [ ] Contrôler la cible Sheets avec une ligne de test et la sélection d’un contact de démonstration avant de confirmer une action.

Les résultats locaux ne couvrent ni une exécution hébergée sur GitHub Actions ni un envoi, une inscription ou une publication sur les services de production.
