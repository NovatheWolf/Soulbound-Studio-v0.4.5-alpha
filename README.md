# Studio Plus

A multi-mod authoring and build platform for **Soulbound** and **FNF Craft** on Minecraft. Create add-on packs, customize supported mod builds and edit characters, skills, patterns, stories, items, appearances and rhythm-game content.

Originally Soulbound Studio Plus, Studio now separates **Shared**, **Soulbound** and **FNF Craft** tools. Existing Soulbound packs remain supported.

## Next release: 0.98.8-beta

[Studio releases](https://github.com/NovatheWolf/Soulbound-Studio-v0.4.5-alpha/releases)

The runnable download is **Studio-Plus-0.98.8-beta.zip**. Extract it into a fresh folder and use the launcher for your system. Existing launcher filenames still say Soulbound Studio for compatibility. The matching **GitHub-source** ZIP contains the current full source snapshot; the older files in this repository are not a substitute for that release snapshot. The next release is being prepared and is not published yet.

## Supported mods

| Target | Current checked input | Tools |
| --- | --- | --- |
| Soulbound | 2.1.14; earlier recognized builds retained | Game customization, packs, patterns, skills, recruits, stories, items and appearances |
| SoulBound+ | Optional 3.4.3 | Plus integration within Soulbound builds and Plus-only authoring controls |
| FNF Craft | 0.1.0 and 0.2.0 | Patched builds, content sync, supported chart imports, songs, characters and mob assignments |

Minecraft 1.21.1 and Java 21 are the current game targets. Import your own original mod JARs and retain their required dependencies. Studio can build supported mods separately or combine the generated Soulbound/FNF outputs. Updating the editor alone does not update the mod installed in Minecraft; install matching generated builds on clients/server.

## Shared add-on packs

New packs use **config/studio/addons/**, with a top-level **target_mod** value of **soulbound** or **fnf** in the manifest. Untagged legacy packs remain Soulbound-only. Legacy add-on folders retain migration/fallback support. Custom plugins can register additional mod adapters; unknown mods still need their own compatibility code.

## Highlights

- Universal add-on editing and separate mod tools.
- FNF asset synchronization, model/sprite appearance options, microphone battle priority, searchable mob songs and nearby audio using matching local content.
- Soulbound pattern libraries, reaction skills, recruit/character templates, custom items and world/battle sprite authoring.
- M&L and Radical action controls, a separate experimental M&L battle type, equipment and player-boss tools.
- Optional work/dimension skin categories and a fix for the 0.98.7 world-login crash.

The release ZIPs include the MULTI-MOD-FNF and APPEARANCE-CATEGORIES guides, full patch notes and the per-build history.

This is a beta. Automated checks pass for the release’s targeted fixes; live multiplayer and optional integrations still need testing. Back up worlds and packs before updating. Original mod/game assets retain their credits and licenses. Personal packs and prebuilt original game-mod JARs are not public release downloads.
