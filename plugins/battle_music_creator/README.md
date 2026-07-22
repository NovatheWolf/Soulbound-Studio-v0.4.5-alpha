# Battle Music Creator

Build a Soulbound battle-music resource pack from OGG files.

## Track weights

Each Lightner, Mob, and PSI track has its own whole-number weight. Higher numbers make a track more likely to be selected. A track with weight 20 is twice as likely as one with weight 10. The table ranks tracks from most likely to least likely and shows an approximate percentage within that section.

Select a track, enter its weight, and press **Apply Weight**. Weights are saved in `music/weights.json` and are used when building the resource pack.

## Preview

Use **Play Selected** to open one track in your default OGG player. Use a **Play random** button to test the weighted random choice for Lightner, Mob, PSI, or all three sections together.

## Build

Choose which sections to include and press **Build Resource Pack**. The finished ZIP is written to `output/`.
