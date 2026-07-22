# Soulbound Studio

Soulbound Studio is an open-source plugin host for tools that modify a user's own copy of Soulbound or build compatible resource packs. **Soulbound itself is not included.**

## Run
- Windows: double-click `Launch Soulbound Studio.bat`.
- Other platforms: run `python soulbound_studio.py`.
- Python 3.10+ is recommended. The Class Manager also requires Java 21.

## Plugins
Features live under `plugins/`. Each plugin contains its own `plugin.json`, `README.md`, `CHANGELOG.md`, and code. The main README documents Studio itself, so adding a plugin does not require rewriting this page.

Bundled plugins:
- Class Manager
- Battle Music Creator
- Resource Pack Merger

## Safety
Studio preserves original Soulbound imports and previous outputs. Patched outputs are created separately in `output/`.

Soulbound is created by Pixel. Soulbound Studio is an independent project created by Nova.


## Experimental custom classes

Class Manager can save definitions using either a complete existing tree or a hand-picked list of existing skills. Ori can also be enabled for player selection and is off by default. Custom-class compatibility injection is enabled. Custom profiles currently use an existing Soulbound class as their save-safe runtime base, while full definitions and selected skills are embedded in the output JAR.

## Player Class Menu

The bundled Player & Recruit Creation plugin keeps the original three player classes and can expose built-in recruit classes, including Ori. It requires Java 21 or newer.


## v0.4.5 player creation fix
Ori is excluded from player creation but remains available in recruit creation. Monster / Monster Cluster support remains included.
