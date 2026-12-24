# movix-drp
Rich Presence Discord pour l'app web Movix (Safari, ajoutée au Dock) sur macOS.

## Installation
1. Sur https://discord.com/developers/applications crée une application nommée **Movix** (c'est le nom affiché sur Discord) ; copie son *Application ID*. Optionnel : dans *Rich Presence > Art Assets*, ajoute une image nommée `movix`.
2. `./install.sh` (l'Application ID est déjà par défaut ; surcharge-le via `~/.config/movix-drp/config.json` si besoin).
3. Autorise `python3` (ou Terminal) dans Réglages Système > Confidentialité > Accessibilité (lecture du titre de fenêtre).
4. Relance : `launchctl kickstart -k gui/$(id -u)/com.movix.drp`

`python3 movix_drp.py --debug` affiche le titre de fenêtre lu et ce qui serait envoyé. Si le format des titres Movix diffère, ajuste `title_strip` / `idle_titles` dans la config.

## Sans permission Accessibilité
Si Réglages Système ne te laisse pas autoriser l'Accessibilité, ouvre Movix dans un onglet **Safari** normal : avec `"source": "auto"` (défaut) ou `"safari"`, l'agent lit le titre de l'onglet via AppleScript (macOS demande simplement « Autoriser à contrôler Safari » la première fois, rien dans Accessibilité).

## Pour l'app du Dock : extension Safari (recommandé)
Safari autorise les extensions dans les apps web du Dock, et l'extension lit le titre + l'état de lecture (lecture/pause, position) directement dans la page, sans Accessibilité.
1. Installe Xcode (lance-le une fois), puis : `xcode-select -s /Applications/Xcode.app`
2. `cd extension && xcrun safari-web-extension-converter . --app-name MovixDRP --macos-only --no-open --project-location ../build`
3. Ouvre `build/MovixDRP/MovixDRP.xcodeproj`, choisis ton compte dans *Signing & Capabilities* (Personal Team) pour les deux cibles, puis ▶ Run.
4. Safari > Réglages > Extensions : active **Movix DRP** et autorise movix.ninja. Dans l'app Movix du Dock : menu de l'app > Réglages > Extensions : active-la aussi.
(Extension non signée : Safari > Développement > *Autoriser les extensions non signées* si Safari la refuse.)
L'agent écoute sur `127.0.0.1:47321`.

## Titre et affiche exacts (TMDB, optionnel mais recommandé)
Les adresses Movix contiennent l'id TMDB (`/watch/anime/220542/season/1/episode/14`). Avec une clé API gratuite (themoviedb.org > Réglages > API), l'agent récupère le titre français et l'affiche exacts :
`~/.config/movix-drp/config.json` → `{"tmdb_api_key": "TA_CLE"}`. Seuls l'id et la clé sont envoyés à TMDB ; le résultat est mis en cache.
