from dataclasses import dataclass
from Options import Toggle, Choice, Range, OptionDict, OptionSet, PerGameCommonOptions


# class StartingArea(Choice):
#     """Which compass area Wario starts in.
#     North is the default starting area and always has items accessible.
#     Changing this requires the corresponding area-unlock items to be in logic.
#     """
#     display_name = "Starting Area"
#     option_north = 0
#     option_west  = 1
#     option_south = 2
#     option_east  = 3
#     default = 0

class DifficultyOptions(Choice):
    """Sets whether knowledge checks and/or hard tricks may be required in logic.
    Standard: Requires no extra knowledge besides what is used to beat the vanilla game.
    Knowledge Checks: Requires the player to know basic shortcuts, 
    such as breaking hidden blocks in walls.
    Hard Tricks: Everything from "knowledge checks", and also may require the player to 
    perform more difficult tricks, such as jumping off of a thrown enemy in midair."""
    display_name = "Difficulty Options"
    option_standard = 0
    option_knowledge_checks = 1
    option_hard_tricks = 2
    default = 0


class MinorGlitches(Choice):
    """Sets whether minor glitches may be required in logic.
    Easy glitches: Simple glitches such as water walking or block clipping with flat form.
    All glitches: Everything from easy glitches as well as things like wall jumps and screen wrapping."""
    display_name = "Minor Glitches"
    option_none = 0
    option_easy_glitches = 1
    option_all_glitches = 2
    # Aliases below for compatibility with old YAMLs
    alias_true = 2
    alias_false = 0
    alias_yes = 2
    alias_no = 0
    alias_on = 2
    alias_off = 0
    default = 0


class StartWith(Choice):
    """Items Wario will start with. Starting with axe or more than two random 
    level starts is suggested so that early items aren't forcibly placed early.
    axe: Unlocks The Peaceful Village and The Vast Plain from the start.
    magnifying_glass: shows what you've collected in a level (hold B on the overworld).
    both: start with both.
    nothing: start with neither."""
    display_name = "Start With"
    option_nothing           = 0
    option_axe               = 1
    option_magnifying_glass  = 2
    option_both              = 3
    default = 3


class RandomLevelStarts(Range):
    """Extra random level-unlock items pre-collected (0 = off, 1-8 = that many)."""
    display_name = "Random Level Starts"
    range_start = 0
    range_end   = 8
    default     = 0


class RudyHitPoints(Range):
    """How many hits Wario must land on Rudy
    before he's defeated. Vanilla is 4.
    """
    display_name = "Rudy Hit Points"
    range_start = 1
    range_end   = 10
    default     = 4


class VictoryCondition(Choice):
    """Which condition unlocks the Rudy fight.
    Music Boxes: collect enough music boxes (see Music Boxes Required).
    Bosses: defeat enough bosses (see Bosses Required).
    Only the selected condition is active — the other's required count
    is ignored.
    """
    display_name = "Victory Condition"
    option_music_boxes = 0
    option_bosses      = 1
    default = 0


class MusicBoxesRequired(Range):
    """How many of the 5 music boxes Wario must collect before the
    Temple opens and Rudy becomes accessible. Only active when Victory
    Condition = Music Boxes. Set to 0 to make Temple always open.
    """
    display_name = "Music Boxes Required"
    range_start = 0
    range_end   = 5
    default     = 5


class GolfPrice(Choice):
    """Sets the coin cost for the mini-games (golf). 
    Vanilla: Tier-based cost (10 / 30 / 50 coins).
    Free: FREE GOLF!
    Cheap: Reduced tier-based cost (5 / 10 / 15 coins).
    The Golf Building courses are always free regardless of this setting.
    """
    display_name = "Golf Price"
    option_vanilla = 0
    option_free    = 1
    option_cheap   = 2
    default = 1


class GolfBuilding(Choice):
    """Controls whether the Golf Building is always open or requires crayons to open.
    Open: Golf Building can always be entered (always free to play).
    Vanilla: the Golf Building requires all 7 crayons to open (vanilla behavior).
    """
    display_name = "Golf Building"
    option_open    = 0
    option_vanilla = 1
    default = 0


class IHateGolf(Toggle):
    """Automatically win the golf mini-game as soon as it starts.
    The hole is immediately cleared without having to play.
    Has no effect in the Golf Building — those courses always run vanilla."""
    display_name = "I Hate Golf"
    default = 0


class DoorShuffle(Toggle):
    """Cross-level door randomizer (Phase 2b — hardcoded testing table
    currently, replaced per-seed once this option is on).

    When enabled, every regular door in the game is paired bijectively
    with another door in a DIFFERENT level. Walking into a door warps
    Wario to its paired door in the paired level. Walking back through
    the paired door returns him where he came from.

    Off:  Doors behave vanilla.
    On:   Doors get shuffled across levels."""
    display_name = "Door Shuffle"
    default = 0


class GolfParHints(Choice):
    """Hint an AP item when you clear a Golf Building hole or course at par or better.
    Nothing:                       Vanilla, no hints are given.
    Music Boxes (per hole/course): Hint a Music Box location — either every hole
                                   cleared at par or only after clearing all 5 holes of a course at par.
    Progression (per hole/course): Hint any item AP classifies as progression (keys, music boxes,
                                   progression treasures, forms, abilities, etc.).
    Anything    (per hole/course): Hint any unhinted, unchecked AP item.
    If the chosen category has no unhinted matches left, falls back to Anything."""
    display_name = "Golf Par Hints"
    option_nothing                = 0
    option_music_boxes_per_hole   = 1
    option_music_boxes_per_course = 2
    option_progression_per_hole   = 3
    option_progression_per_course = 4
    option_anything_per_hole      = 5
    option_anything_per_course    = 6
    default = 0


def golf_par_hints_split(combined: int) -> tuple[int, int]:
    """Split the combined GolfParHints choice into the (category, frequency)
    pair the ROM patch byte + client dispatch expect.
      category: 0=nothing, 1=music_boxes, 2=progression, 3=anything
      frequency: 0=per_hole, 1=per_course
    Odd values (1/3/5) → per_hole; even non-zero (2/4/6) → per_course."""
    if combined == 0:
        return 0, 0
    return (combined + 1) // 2, 0 if (combined & 1) else 1


class MusicShuffle(Choice):
    """Randomize the background music played in each level.
    Split: Day and night music are shuffled within their own groups (day with day, night with night).
    Full:  All music tracks are fully randomized regardless of day/night.
    """
    display_name = "Music Shuffle"
    option_vanilla = 0
    option_split   = 1
    option_full    = 2
    default = 0


class WarioLand2Music(Toggle):
    """EXPERIMENTAL. Every level plays a song from Wario Land II instead of its
    own. The songs are copied from your own Wario Land II (USA, Europe) Game
    Boy Color ROM when the game is patched: the ROM is found by itself if
    you have it set up for another Archipelago game or it is in the
    Archipelago folder; if not, set its path in host.yaml (wl3_options:
    wl2_rom_file). Without it the levels keep their normal music. Replaces
    Music Shuffle for the levels. With another game's music option also on,
    the levels are shared out between the games."""
    display_name = "Wario Land II Music"
    default = 0


class PokemonCrystalMusic(Toggle):
    """EXPERIMENTAL. The first level (Out of the Woods) plays Goldenrod City and
    every other level a random song from Pokemon Crystal, translated from
    your own Pokemon Crystal (USA, Europe) (Rev 1) ROM when the game is
    patched: the ROM is found by itself if you have it set up for another
    Archipelago game or it is in the Archipelago folder; if not, set its
    path in host.yaml (wl3_options: crystal_rom_file). Without the ROM the
    levels keep their music. With another game's music option also on, the
    levels are shared out between the games (and Goldenrod City is one song
    among the others)."""
    display_name = "Pokemon Crystal Music"
    default = 0


class OracleOfAgesMusic(Toggle):
    """EXPERIMENTAL. Every level plays a random song from The Legend of Zelda:
    Oracle of Ages, translated from your own Oracle of Ages (USA, Australia)
    ROM when the game is patched: the ROM is found by itself if you have it
    set up for another Archipelago game or it is in the Archipelago folder;
    if not, set its path in host.yaml (wl3_options: oracle_ages_rom_file).
    Without the ROM the levels keep their music. With another game's music
    option also on, the levels are shared out between the games."""
    display_name = "Oracle of Ages Music"
    default = 0


class OracleOfSeasonsMusic(Toggle):
    """EXPERIMENTAL. Every level plays a random song from The Legend of Zelda:
    Oracle of Seasons, translated from your own Oracle of Seasons (USA,
    Australia) ROM when the game is patched: the ROM is found by itself if
    you have it set up for another Archipelago game or it is in the
    Archipelago folder; if not, set its path in host.yaml (wl3_options:
    oracle_seasons_rom_file). Without the ROM the levels keep their music.
    With another game's music option also on, the levels are shared out
    between the games."""
    display_name = "Oracle of Seasons Music"
    default = 0


class LinksAwakeningMusic(Toggle):
    """EXPERIMENTAL. Every level plays a random song from The Legend of Zelda:
    Link's Awakening DX, translated from your own Link's Awakening DX ROM
    when the game is patched: the ROM is found by itself if you have it set
    up for another Archipelago game or it is in the Archipelago folder; if
    not, set its path in host.yaml (wl3_options: ladx_rom_file). Without the
    ROM the levels keep their music. With another game's music option also
    on, the levels are shared out between the games."""
    display_name = "Link's Awakening Music"
    default = 0


class SuperMarioLand2Music(Toggle):
    """EXPERIMENTAL. Every level plays a random song from Super Mario Land 2: 6
    Golden Coins, translated from your own Super Mario Land 2 ROM when the
    game is patched: the ROM is found by itself if you have it set up for
    another Archipelago game or it is in the Archipelago folder; if not, set
    its path in host.yaml (wl3_options: sml2_rom_file). Without the ROM the
    levels keep their music. With another game's music option also on, the
    levels are shared out between the games."""
    display_name = "Super Mario Land 2 Music"
    default = 0


class WarioLand1Music(Toggle):
    """EXPERIMENTAL. Every level plays a random song from Wario Land: Super Mario
    Land 3 (the first Wario Land), translated from your own Wario Land ROM
    when the game is patched: the ROM is found by itself if you have it set
    up for another Archipelago game or it is in the Archipelago folder; if
    not, set its path in host.yaml (wl3_options: wl1_rom_file). Without the
    ROM the levels keep their music. With another game's music option also
    on, the levels are shared out between the games."""
    display_name = "Wario Land 1 Music"
    default = 0


class EnemyPaletteShuffle(Toggle):
    """Randomize enemy sprite palettes."""
    display_name = "Enemy Palette Shuffle"
    default = 0


class LevelBGPaletteShuffle(Toggle):
    """Randomize level background (BG) palettes.
    """
    display_name = "Level/Room BG Palette Shuffle"
    default = 0


OW_PALETTE_MAPS = ("north", "west", "south", "east")
OW_PALETTE_SEASONS = ("spring", "summer", "fall", "winter")
OW_PALETTE_CHOICES = ("vanilla", "full_shuffle") + OW_PALETTE_SEASONS


class OverworldBGPaletteShuffle(OptionDict):
    """The overworld map's colours, chosen per map (north, west, south, east).
    Each map takes one of:
      vanilla: the game's own colours.
      full_shuffle: random colours.
      spring: green fields, rose blossom, pink water.
      summer: sand, a yellow mountain, turquoise water.
      fall: burnt orange fields and crimson trees.
      winter: snow, frosted trees, icy water.
      random_season: one of the four seasons, picked per seed.
    Seasons cover the map by day and by night. The title menu is only
    recoloured when all four maps are full_shuffle.
    Does NOT affect key portrait colors.
    (Example: north: spring, west: summer, south: fall, east: winter)
    """
    display_name = "Overworld Palette Shuffle"
    valid_keys = frozenset(OW_PALETTE_MAPS)
    default = {"north": "vanilla", "west": "vanilla", "south": "vanilla", "east": "vanilla"}

    @classmethod
    def from_any(cls, data):
        # one value for every map: the old on/off toggle (true = full_shuffle),
        # a single choice such as "winter", or "all" (a different season each)
        if not isinstance(data, dict):
            text = str(data).strip().lower().replace(" ", "_")
            text = {"true": "full_shuffle", "1": "full_shuffle", "false": "vanilla", "0": "vanilla"}.get(text, text)
            data = {name: text for name in OW_PALETTE_MAPS}
        return super().from_any(data)


def overworld_palette_sides(option, random):
    """[north, west, south, east] -> one of OW_PALETTE_CHOICES each, from an
    OverworldBGPaletteShuffle value. Maps left out are vanilla."""
    raw = [str((option.value or {}).get(name, "vanilla")).strip().lower().replace(" ", "_")
           for name in OW_PALETTE_MAPS]
    if all(v == "all" for v in raw):
        seasons = list(OW_PALETTE_SEASONS)
        random.shuffle(seasons)
        return seasons
    out = []
    for name, v in zip(OW_PALETTE_MAPS, raw):
        if v in ("random_season", "all"):
            v = random.choice(OW_PALETTE_SEASONS)
        if v not in OW_PALETTE_CHOICES:
            raise ValueError(f"Overworld Palette Shuffle: {name}: '{v}' is not one of "
                             f"{', '.join(OW_PALETTE_CHOICES)}, random_season")
        out.append(v)
    return out


class WarioPaletteShuffle(Choice):
    """Randomize Wario's color palette.
    Off:       No changes.
    Shirt:     Randomize the shirt/highlight color (hat and eyes too).
    Overalls:  Randomize the overalls/outline color (also a few other tones).
    Both:      Randomize both independently.

    Any hex set under Wario Colors overrides the corresponding slot here.
    """
    display_name = "Wario Palette Shuffle"
    option_off      = 0
    option_shirt    = 1
    option_overalls = 2
    option_both     = 3
    default = 0


class WarioColors(OptionDict):
    """Custom hex colors for Wario shirt (also hat and eyes) and
     overalls (also a few other in-game tones).
    Values: hex like #RRGGBB / RRGGBB / #RGB / RGB. The closest GBC color is used.
    (Example: shirt: '#daff47')
    """
    display_name = "Wario Colors"
    default = {"shirt": "", "overalls": ""}



class CombinedItems(Choice):
    """Controls which multi-item requirements are combined into single items.
    Off:       No combining; multi-item requirements stay as-is.
    Overworld: Combine items that gate level access (e.g. Blue+Green Tablet → Tablets).
    In Level:  Combine items that gate chests/keys within a level (e.g. Blue+Red Chemical → Chemicals).
    Both:      Combine both overworld and in-level pairs.
    """
    display_name = "Combined Items"
    option_off       = 0
    option_overworld = 1
    option_in_level  = 2
    option_both      = 3
    default = 3


class KeyShuffle(Choice):
    """Controls how the 100 level keys (4 per level × 25 levels) are handled.
    Vanilla: Each key location is vanilla
    Full: Keys and treasures are shuffled together across all 200 locations. (This adds 100 checks)
    During syncs, it is highly recommended to couple this option with a large number of keyrings below.
    """
    display_name = "Key Shuffle"
    option_vanilla = 0
    option_full = 2
    default = 0


class KeyringCount(Range):
    """Number of levels whose 4 keys are replaced by a single Keyring item.
    0 = off (each key is its own item).
    1-24 = that many randomly-chosen levels get a Keyring (the other levels keep individual keys).
    25 = every level gets a Keyring (no individual key items in the pool).
    When above 0, Key Shuffle is forced to Full so that the remaining individual
    keys are still shuffled.
    """
    display_name = "Keyring Count"
    range_start = 0
    range_end   = 25
    default     = 0


class BossesRequired(Range):
    """Number of Bosses needed to access the Rudy fight.
    Bossess include: Wormwould, Shoot, Scowler, Jamano, Anonster,
    Wolfenboss, Pesce, Muddee, Doll Boy, and Yellow Belly.
    """
    display_name = "Bosses Required"
    range_start = 0
    range_end   = 10
    default     = 0


class EntranceShuffle(Choice):
    """EXPERIMENTAL — Shuffles which level is loaded when entering each
    overworld position. Position N1 might load Grasslands, S1 might
    load Out of the Woods, etc. Once you enter a position for the first
    time, the overworld hover-name reveals the actual destination —
    until then it shows "?????" so other levels aren't spoiled.

    Off:        Vanilla behaviour, no shuffle.
    On:         Shuffles the 25 regular levels among themselves. The
                Temple stays at its dedicated overworld spot.
    With Temple: Adds the Temple to the shuffle pool (26 positions).
                The Rudy fight can end up at ANY overworld position —
                you might walk into a random level and find yourself
                facing the final boss. Deeply chaotic; use knowingly.

    WARNING: The AP access logic doesn't yet route through the entrance
    shuffle, so seeds generated with any non-Off value may not be
    beatable (items may end up behind entrances they gate). Use for
    exploration/testing only until logic support ships.
    """
    display_name = "Entrance Shuffle"
    option_off         = 0
    option_on          = 1
    option_with_temple = 2
    default = 0


# ---------------------------------------------------------------------------
# Quality of Life
# ---------------------------------------------------------------------------

class NonStopChests(Toggle):
    """Stay in the level after opening a treasure chest instead of exiting to
    the overworld."""
    display_name = "Non-Stop Chests"
    default = 1


class BigCoinsanity(Toggle):
    """Adds 200 big-coin (musical coin) locations  — 8 per level — to the pool."""
    display_name = "Big Coinsanity"
    default = 0


class CoinBlocksanity(Toggle):
    """Adds 44 locations for blocks that always drop a colour coin when
    broken — the same blocks the "reveal hidden blocks and colour coins"
    option highlights. Breaking one still gives the normal coins; the AP
    check fires separately."""
    display_name = "Coin Blocksanity"
    default = 0


class LockedDoors(Toggle):
    """Adds 117 "Door Keys" to the pool. The doors will now show a locked
    door graphic on them, show a plaque with their corresponding letter above
    them, and a sign beside them. Reading the sign by pressing "UP" will
    grant you an item (a message will tell you what the sign has granted
    you)."""
    display_name = "Locked Doors"
    default = 0


class BossDefeats(Toggle):
    """Adds 10 boss-defeat locations to the pool. This option can be used
     with "Bosses_Required" as well 
     Bosses include: Wormwould, Shoot, Scowler, Jamano,
    Anonster, Wolfenboss, Pesce, Muddee, Doll Boy, Yellow Belly."""
    display_name = "Boss Defeats"
    default = 0


class Shopsanity(Toggle):
    """Adds 10 shop locations to the pool, purchasable with coins from
    the new overworld node east of the hidden temple.
    Prices scale with slot number and the shop_price_tier option."""
    display_name = "Shopsanity"
    default = 0


class ShopPriceTier(Choice):
    """Prices below are spread evenly with two towards the bottom,
    two towards the top, and six prices in the middle.

    cheap:     1-99 coins
    normal:    25-200 coins
    expensive: 50-500 coins """
    display_name = "Shop Price Tier"
    option_cheap = 0
    option_normal = 1
    option_expensive = 2
    default = 1


class Enemizer(Choice):
    """This setting is mostly stable, but isn't guaranteed to be crash-free.
    If you do run into a crash, use the command "/vanillaenemies" to revert the current room 
    (or previous room if in the overworld) back to vanilla enemies."

    off:    Enemies stay vanilla.
    full:   Enemies are fully randomized with limited restrictions.
    grouped: Enemies are randomized by type (Ground, Flying and Water-safe)

    Rooms with throw blocks are guaranteed a throwable enemy in both
    'full' and 'grouped' modes. Bosses always stay vanilla."""
    display_name = "Enemizer"
    option_off = 0
    option_full = 1
    option_grouped = 2
    # YAML-friendly aliases: `enemizer: true` from older configs still
    # maps to full randomization.
    alias_true = 1
    alias_false = 0
    alias_yes = 1
    alias_no = 0
    default = 0


class HiddenPassagesRevealed(Choice):
    """Reveal hidden blocks and blocks that always contain color coins in-game.

    - vanilla: nothing revealed or recolored (default WL3 behavior).
    - hidden_blocks: hidden passages are revealed with their corresponding cracked/
      non-cracked blocks. Hidden throw/fire/yarn blocks aren't included.
    - hidden_blocks_and_color_coins: same as hidden_blocks, plus blocks that
    guarantee color coin drops."""
    display_name = "Hidden Passages Revealed"
    option_vanilla = 0
    option_hidden_blocks = 1
    option_hidden_blocks_and_color_coins = 2
    default = 0


class TransformationShuffle(Choice):
    """Shuffle transformation abilities (Zombie, Vampire, Fire, etc.) as items.
    Off: behaves as vanilla.
    Transformations: Allows you to use transformation abilities on-demand
    via Select+button combos; the forms are placed in logic.
    Transformations + QoL Forms: Same as above, plus extra form upgrades that the
    original game doesn't have. For now: a second Roll Form (hold the roll 
    buttons in the air to keep rolling instead of falling)."""
    display_name = "Transformation Shuffle"
    option_off = 0
    option_transformations = 1
    option_transformations_and_qol_forms = 2
    alias_false = 0
    alias_true = 1
    alias_on = 1
    default = 0


class TrapFill(Range):
    """Percentage of filler items replaced with transformation traps.
    When a trap is received, Wario is set on fire the next safe frame.
    0 = no traps (default), 100 = every filler item is a trap.
    """
    display_name = "Trap Fill %"
    range_start = 0
    range_end   = 100
    default     = 0


class TrapWeights(OptionDict):
    """Weighted option for traps. When a filler item is replaced with a trap, 
    the chosen trap is picked from a weighted pool (i.e. 3 = 3x more).
    """
    display_name = "Trap Weights"
    default = {
        "Fire Trap":       1,
        "Yarn Trap":       1,
        "Bouncy Trap":     1,
        "Electric Trap":   1,
        "Ice Skate Trap":  1,
        "Darkness Trap":   1,
        "PERFECT Trap":    1,
    }


class LocalFillPercent(Range):
    """Percentage of your filler items kept in your OWN world instead of
    being shuffled into the multiworld. This helps by preventing other worlds
    from being flooded with your filler items, particularly with "Big Coinsanity" on.
    """
    display_name = "Local Filler %"
    range_start = 0
    range_end   = 100
    default     = 0


class DeathLink(Toggle):
    """Send and receive deaths to/from other players. This will trigger the "Game Over" screen when you die, forcing you to restart the level. If Death Mode is set to "Grabs" or "Grabs and Golf", then certain enemy grabs or golf failures will also trigger deaths. You can still receive deaths from other players even if your own Death Mode is set to None.
    screen from being captured by Rudy. You can include "Death Mode" below to add more
    death link options locally.
    """
    display_name = "Death Link"
    default = 0


class DeathMode(Choice):
    """Controls what locally counts as a death. 
    None: deaths are never triggered, unless death link is on and is from other players.
    Grabs: enemy grabs that teleport you  (e.g. RoboMouse, Scowler, Rudy) 
    instead trigger a Game Over death.
    Grabs and Golf: same as Grabs, plus failing a golf hole par triggers a death
    """
    display_name = "Death Mode"
    option_none           = 0
    option_grabs          = 1
    option_grabs_and_golf = 2
    default = 0


class ReduceFlashing(Toggle):
    """Disables flashing/blinking background palette cycling in certain rooms
    (e.g. underground areas, Warped Void). Recommended for photosensitivity.
    This option is automatically on if any palette shuffle is active, since palette 
    cycling can be very visually jarring when combined with random palettes."""
    display_name = "Reduce Flashing"
    default = 0


class InGameMessages(Choice):
    """Which in-game pop-up messages the client should display.
    Everything: show every message — your own item pickups, items received from
    other players, and items you sent to other players (default).
    Progression: only show received items that are Progression-classified.
    Items you SEND to other players still show (so you can see what they're
    getting); items YOU receive show only when they're flagged Progression.
    Nothing: don't display any in-game messages at all (received, own, or sent)."""
    display_name = "In-Game Messages"
    option_everything   = 0
    option_progression  = 1
    option_nothing      = 2
    default = 0


class MapTracking(Choice):
    """For the Universal Tracker map pack. How often Wario's position is updated.
    Default: 2 times per second. Helpful if you want to know Wario's position
    on the map at all times.
    Room: Only updates when Wario enters a new room.
    Off: Wario's position isn't shown at all on the map.
    (You can change these settings at any time in the client by using:
    /defaulttracking, /roomtracking, and /notracking.)
    """
    display_name = "Map Tracking"
    option_default = 0
    option_room    = 1
    option_off     = 2
    default = 0


@dataclass
class WL3Options(PerGameCommonOptions):
    # Logic Options — put first so they read as the top-of-yaml difficulty knobs.
    difficulty:                   DifficultyOptions
    minor_glitches:               MinorGlitches
    # Victory condition — chose the wincon type first, then set its
    # threshold in the matching *_required option.
    victory_condition:            VictoryCondition
    music_boxes_required:         MusicBoxesRequired
    bosses_required:              BossesRequired
    # starting_area:              StartingArea
    start_with:                   StartWith
    random_level_starts:          RandomLevelStarts
    combined_items:               CombinedItems
    key_shuffle:                  KeyShuffle
    keyring_count:                KeyringCount
    transformation_shuffle:       TransformationShuffle
    wario_land_2_music:           WarioLand2Music
    pokemon_crystal_music:        PokemonCrystalMusic
    oracle_of_ages_music:         OracleOfAgesMusic
    oracle_of_seasons_music:      OracleOfSeasonsMusic
    links_awakening_music:        LinksAwakeningMusic
    super_mario_land_2_music:     SuperMarioLand2Music
    wario_land_1_music:           WarioLand1Music
    rudy_hit_points:              RudyHitPoints
    door_shuffle:                 DoorShuffle
    # QoL
    golf_price:                   GolfPrice
    golf_building:                GolfBuilding
    i_hate_golf:                  IHateGolf
    golf_par_hints:               GolfParHints
    reduce_flashing:              ReduceFlashing
    non_stop_chests:              NonStopChests
    in_game_messages:             InGameMessages
    map_tracking:                 MapTracking
    bigcoinsanity:                BigCoinsanity
    coin_blocksanity:             CoinBlocksanity
    locked_doors:                 LockedDoors
    boss_defeats:                 BossDefeats
    shopsanity:                   Shopsanity
    shop_price_tier:              ShopPriceTier
    enemizer:                     Enemizer
    hidden_passages_revealed:     HiddenPassagesRevealed
    trap_fill:                    TrapFill
    trap_weights:                 TrapWeights
    local_fill_percent:           LocalFillPercent
    death_link:                   DeathLink
    death_mode:                   DeathMode
    # Cosmetics
    music_shuffle:                MusicShuffle
    overworld_bg_palette_shuffle: OverworldBGPaletteShuffle
    level_bg_palette_shuffle:     LevelBGPaletteShuffle
    enemy_palette_shuffle:        EnemyPaletteShuffle
    wario_palette_shuffle:        WarioPaletteShuffle
    wario_colors:                 WarioColors
    # NOTE: entrance_shuffle option is intentionally NOT wired here —
    # temporarily disabled while its access-logic gap is worked on. The
    # EntranceShuffle class + all ROM-side shuffle code stay intact so
    # this can be re-enabled by adding the line back.
    # entrance_shuffle:             EntranceShuffle

