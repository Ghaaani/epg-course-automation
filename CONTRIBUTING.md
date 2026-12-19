# Développer et tester

Commencez par lire [l’architecture](docs/ARCHITECTURE.md) et les [règles de traitement des données](SECURITY.md). Utilisez un dossier de test vierge et des identités fictives.

## Préparer les tests sous Windows

Dans PowerShell, à la racine du dépôt, exécutez les commandes suivantes. Adaptez le chemin si Chrome est installé ailleurs.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:EPG_TEST_CHROMIUM = "$env:ProgramFiles\Google\Chrome\Application\chrome.exe"
Test-Path $env:EPG_TEST_CHROMIUM
.\.venv\Scripts\python.exe -m unittest discover -v
```

Vérifiez que `Test-Path` renvoie `True`. Installez Node.js, FFmpeg et FFprobe dans le PATH pour couvrir les expressions régulières JavaScript et la sonde vidéo. Sur un système de fichiers insensible à la casse, un test de collision de noms peut être ignoré. Les tests utilisent des doubles pour les services et des pages de démonstration pour les parcours Playwright.

## Exécuter sous Linux

Avec Python 3.12 ou 3.13, Node.js, FFmpeg et Chromium disponibles, lancez les commandes suivantes.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
export EPG_TEST_CHROMIUM="$(command -v chromium)"
test -x "$EPG_TEST_CHROMIUM" && "$EPG_TEST_CHROMIUM" --version
.venv/bin/python -m unittest discover -v
```

Pour vérifier seulement le parcours Express, lancez `python -m unittest -v test_drive_express test_express_ui` dans l’environnement activé. Pour une modification du suivi, ciblez `test_settings`, `test_suivi`, `test_suivi_ui` et `test_diffusion_web`.

## Avant une proposition de modification

1. Ajoutez un test qui reproduit le problème. Pour une opération distante, couvrez les réponses incertaines et la reprise sans doublon.
2. Exécutez la suite complète. Précisez les éventuels tests ignorés et leur cause.
3. Vérifiez `git diff --check`, puis relisez les modifications indexées. Écartez les journaux, identifiants, profils, fichiers de cours et captures de production.
4. Documentez le changement et les consignes de migration éventuelles. Indiquez dans la demande de fusion les contrôles effectués et les limites restantes.

Le [workflow GitHub Actions](.github/workflows/tests.yml) prévoit des exécutions Linux sous Python 3.12 et 3.13 sur les propositions de modification, les envois vers `main` et le déclenchement manuel. Aucun identifiant de production n’est nécessaire.
