# Playwright Site Monitor

Outil Python de monitoring et controle de rendu de sites web avec Playwright async. Il charge une liste d'URLs depuis un fichier local ou une URL GitHub RAW publique, puis execute chaque chargement dans un contexte navigateur separe avec user-agent, viewport, locale, timezone et proxy optionnel.

Ce projet est concu pour le monitoring, les tests de disponibilite, les tests multi-IP autorises et le controle de rendu. Il n'integre pas de bypass CAPTCHA, pas de clic automatique, pas de simulation de vues, pas de logique anti-detection agressive et n'ignore pas volontairement les regles des sites.

## Installation sur VPS Debian/Ubuntu IONOS

Connectez-vous au serveur, installez Python et les dependances systeme de base:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git
```

Placez le projet sur le serveur, puis creez un environnement virtuel:

```bash
cd /chemin/du/projet
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

Installez Chromium et les dependances Playwright:

```bash
playwright install --with-deps chromium
```

Evitez d'executer Chromium en root. Sur un VPS, creez de preference un utilisateur dedie au monitoring.

## Configuration

Copiez le modele d'environnement:

```bash
cp .env.example .env
cp urls.example.json urls.json
```

Variables disponibles:

```env
GITHUB_URLS_RAW_URL=
LOCAL_URLS_FILE=urls.json
PROXIES_FILE=proxies.txt
PROXIES=
PROXY_MODE=round_robin
MAX_CONCURRENCY=2
REQUEST_DELAY_SECONDS=3
PAGE_TIMEOUT_MS=60000
WAIT_UNTIL=domcontentloaded
TAKE_SCREENSHOTS=false
HEADLESS=true
LOCALE=fr-FR
TIMEZONE=Europe/Paris
```

Si `GITHUB_URLS_RAW_URL` est renseignee, la liste d'URLs est lue depuis cette URL RAW. Sinon, le script lit `LOCAL_URLS_FILE`.

## Exemple de urls.json

```json
[
  {
    "name": "Example",
    "url": "https://example.com",
    "enabled": true
  }
]
```

Seules les URLs `http` et `https` valides sont chargees. Les entrees avec `enabled: false` sont ignorees.

## Exemple de proxies.txt

```txt
http://ip:port
http://user:pass@ip:port
socks5://ip:port
socks5://user:pass@ip:port
```

Les proxies peuvent aussi etre fournis via la variable `PROXIES`, separes par virgule, point-virgule, espace ou retour ligne.

Avant chaque utilisation, un proxy est teste avec:

```txt
https://api.ipify.org?format=json
```

Si le proxy echoue, il est marque invalide dans les logs et le script tente le proxy suivant. Si aucun proxy n'est configure, les sites sont charges sans proxy.

## Lancement

Lancement standard:

```bash
python main.py
```

Options CLI:

```bash
python main.py --urls urls.json
python main.py --proxies proxies.txt
python main.py --concurrency 3
python main.py --screenshots
python main.py --proxy-mode random
```

## Logs et resultats

Chaque execution cree:

```txt
logs/app_YYYY-MM-DD_HH-MM-SS.log
logs/results_YYYY-MM-DD_HH-MM-SS.csv
logs/results_YYYY-MM-DD_HH-MM-SS.json
```

Colonnes CSV:

```txt
timestamp, site_name, url, final_url, success, status, title, load_time_ms,
proxy, outgoing_ip, user_agent, viewport, error
```

Si `TAKE_SCREENSHOTS=true` ou `--screenshots` est utilise, les captures sont stockees dans:

```txt
logs/screenshots/
```

## Conseils pour petit VPS

Gardez une concurrence faible au depart:

```env
MAX_CONCURRENCY=1
REQUEST_DELAY_SECONDS=5
PAGE_TIMEOUT_MS=60000
WAIT_UNTIL=domcontentloaded
```

`networkidle` est plus strict et peut etre plus lent sur des sites chargeant beaucoup de scripts. Pour un petit VPS, commencez avec `domcontentloaded`, puis augmentez progressivement la concurrence si le CPU et la RAM restent stables.

## Utilisation responsable

Utilisez uniquement cet outil sur des sites que vous etes autorise a monitorer ou tester. Respectez les conditions d'utilisation, les limites de charge, les politiques d'acces et les fichiers `robots.txt` des sites concernes. Configurez toujours des delais et une concurrence adaptes pour eviter une charge abusive.
