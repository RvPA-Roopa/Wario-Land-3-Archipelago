# Settings

YAML options available for the Wario Land 3 apworld. Generate a template from the Archipelago Launcher ("Generate Template Options") to get every option with its full description and default.

## Logic

| Option | Description |
|---|---|
| **Difficulty Options** | Standard / Knowledge Checks / Hard Tricks — controls how much tech and shortcut knowledge logic may require |
| **Minor Glitches** | None / Easy Glitches / All Glitches — whether glitches (water walking, block clipping, wall jumps, screen wrapping) may be required in logic |

## Goal

| Option | Description |
|---|---|
| **Victory Condition** | What unlocks the Rudy fight: Music Boxes or Bosses. Only the chosen condition counts |
| **Music Boxes Required** | How many of the 5 music boxes must be collected before the Temple opens (0–5). Used when Victory Condition is Music Boxes |
| **Bosses Required** | How many of the 10 bosses must be defeated to reach Rudy (0–10). Used when Victory Condition is Bosses |
| **Rudy Hit Points** | How many hits Rudy takes (1–10, vanilla is 4) |

## Starting items and level unlocks

| Option | Description |
|---|---|
| **Start With** | Nothing / Axe / Magnifying Glass / Both. The Axe opens The Peaceful Village and The Vast Plain from the start, which helps seeds generate. The Magnifying Glass shows what you've collected in a level (hold B on the overworld) |
| **Random Level Starts** | Starts you with the unlock items for this many random levels (0–8) |
| **Combined Items** | Off / Overworld / In Level / Both — combines multi-item requirements into single items (e.g. Blue Tablet + Green Tablet → Tablets) for more seed variety |

## Items and locations

| Option | Description |
|---|---|
| **Key Shuffle** | Vanilla / Full. Full shuffles the 100 keys with the treasures across all 200 chest and key locations (adds 100 checks) |
| **Keyring Count** | Number of levels (0–25) whose 4 keys are replaced by a single Keyring item; forces Key Shuffle = Full when above 0 |
| **Transformation Shuffle** | Off / Transformations / Transformations + QoL Forms. Shuffles transformation abilities (Zombie, Vampire, Fire, etc.) as items — once found, you can transform on command with [button combinations](Transformation_Commands.md) |
| **Big Coinsanity** | Adds 200 big-coin (musical coin) location checks — 8 per level. See [bigcoins/](bigcoins/) for maps of every coin position in every level |
| **Coin Blocksanity** | Adds 44 locations for the blocks that always drop a colour coin when broken |
| **Locked Doors** | Adds 117 Door Keys to the pool. Doors show a lock, a letter plaque and a sign; reading the sign (press UP) gives you an item |
| **Boss Defeats** | Adds 10 boss-defeat locations |
| **Shopsanity** | Adds 10 shop locations, bought with coins at a new overworld node east of the hidden temple |
| **Shop Price Tier** | Cheap (1–99 coins) / Normal (25–200) / Expensive (50–500) |
| **Enemizer** | Off / Full / Grouped. Randomizes enemies; Grouped keeps them within their type (ground, flying, water). Mostly stable — if a room crashes, use `/vanillaenemies` in the client to put that room back to vanilla |
| **Hidden Passages Revealed** | Vanilla / Hidden Blocks / Hidden Blocks and Color Coins — shows hidden passages as cracked blocks, and optionally marks the blocks that always hold a colour coin |

## Golf

| Option | Description |
|---|---|
| **Golf Price** | Vanilla / Cheap / Free mini-game pricing |
| **Golf Building** | Whether the Golf Building requires all 7 crayons or is always open (always free to play) |
| **I Hate Golf** | Auto-wins each golf mini-game the moment it starts (does not work in the Golf Building) |
| **Golf Par Hints** | Hints an item when you clear a Golf Building hole or course at par or better: Nothing, or Music Boxes / Progression / Anything, per hole or per course |

## Quality of life

| Option | Description |
|---|---|
| **Non-Stop Chests** | Stay in the level after opening a treasure chest instead of being kicked out to the overworld |
| **HUD** | A counter in the corner of the screen showing how many checks you've completed in the level. Start With: every level shows it. Shuffled: adds 25 Compasses to the pool, and a level shows the counter once you have its Compass. No HUD: no counter and no Compasses |
| **In-Game Messages** | Everything / Progression / Nothing — which item messages pop up in game |
| **Map Tracking** | Default / Room / Off — how often Wario's position is sent to the Universal Tracker map pack |
| **Reduce Flashing** | Disables flashing/blinking background palette cycling (auto-on with any palette shuffle); recommended for photosensitivity |
| **Trap Fill %** | Percentage (0–100) of filler items replaced with traps |
| **Trap Weights** | How likely each trap is: Fire, Yarn, Bouncy, Electric, Ice Skate, Darkness, PERFECT |
| **Local Filler %** | Percentage of your filler items kept in your own world instead of being sent to other players (useful with Big Coinsanity) |
| **Death Link** | Send and receive deaths with other players; a death sends you to the Game Over screen |
| **Death Mode** | None / Grabs / Grabs and Golf — whether enemy grabs that carry you away, and failed golf pars, also count as deaths |

## Cosmetics

| Option | Description |
|---|---|
| **Music Shuffle** | Randomize level music: vanilla / split day-night / fully random |
| **Other Games' Music** | EXPERIMENTAL. A list of other Game Boy games whose songs replace Wario Land 3's: Wario Land II, Pokemon Crystal, Oracle of Ages, Oracle of Seasons, Link's Awakening DX, Super Mario Land 2, Wario Land 1. Needs your own legally obtained ROMs of those games. See below |
| **Overworld Palette Shuffle** | Per map (north, west, south, east): vanilla, full shuffle, spring, summer, fall, winter or a random season |
| **Level/Room BG Palette Shuffle** | Randomize level/room background palettes |
| **Enemy Palette Shuffle** | Randomize enemy sprite palettes |
| **Wario Palette Shuffle** | Off / Shirt / Overalls / Both — randomize Wario's colors |
| **Wario Colors** | Your own hex colors for Wario's shirt and overalls (e.g. `shirt: '#daff47'`); overrides the shuffle for that part |

### Other Games' Music

List the games you want by name, spelled exactly as below. This example lists all seven; remove the ones you don't want (or don't have the ROM for):

```yaml
other_games_music:
  - Wario Land II
  - Pokemon Crystal
  - Oracle of Ages
  - Oracle of Seasons
  - Link's Awakening DX
  - Super Mario Land 2
  - Wario Land 1
```

The songs are copied from **your own legally obtained ROMs** of those games when your game is patched — nothing from those games is included in the apworld. A ROM is found by itself if you already have that game set up for Archipelago (with the exception of Wario Land 2, which can just be placed in your Archipelago folder with the other ROMs), or if it is in your Archipelago folder. Otherwise set its path in `host.yaml` under `wl3_options`. A game whose ROM isn't found is skipped, and its places keep their normal music.

(Only the player needs the ROMs, on the device where they open their patch file. The host doesn't need any of these games to generate the seed.)

ROM versions that work:

| Game | Version |
|---|---|
| Wario Land II | USA, Europe (the Game Boy Color release) |
| Pokemon Crystal | USA, Europe — v1.0 or v1.1 |
| Oracle of Ages / Oracle of Seasons | USA, Australia |
| Link's Awakening DX | USA, Europe — v1.0 or Rev 2 |
| Super Mario Land 2 | USA, Europe — Rev 2 (v1.0 should work but is untested) |
| Wario Land 1 (Wario Land: Super Mario Land 3) | World |

## Adjuster

The Archipelago Launcher has a **Wario Land 3 Adjuster**. It opens a patch file (`.apwl3`) that has already been generated and lets you change how your game looks and sounds, without touching the items or the logic:

- **Music** — pick the song for every level (day and night), boss, fanfare, transformation, the overworld, menus, scenes and the ending, from Wario Land 3 or any of the games above. You can listen to a song before choosing it.
- **Wario's Colors**, **Enemies**, **Levels**, **Map** — choose colors yourself.

Save, then open the patch file as usual to build your ROM with those choices.
