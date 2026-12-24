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
