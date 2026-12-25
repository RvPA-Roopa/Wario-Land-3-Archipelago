"""
Wario Land 3 Archipelago World definition.

Randomizes all 100 treasure chests across 25 levels.
Output: a .apwl3 patch file — double-click it in the BizHawk client to auto-patch.
"""

import base64
import os
from typing import Any, ClassVar, Dict, List

import settings as ap_settings
from BaseClasses import Item, ItemClassification, Tutorial
from Fill import fill_restrictive

from worlds.AutoWorld import WebWorld, World

from .items import (
    BASE_ITEM_ID,
    MAX_LOCKED_DOORS,
    COMBINED_ITEMS,
    COMBINED_ITEMS_OVERWORLD,
    COMBINED_ITEMS_IN_LEVEL,
    CREST_DEFAULT_EXTRA_COUNTS,
    CREST_EXTRA_COUNTS,
    INDIVIDUAL_OVERWORLD_NAMES,
    INDIVIDUAL_IN_LEVEL_NAMES,
    INDIVIDUAL_MULTI_ITEM_NAMES,
    ITEM_TABLE,
    KEY_BASE_ITEM_ID,
    KEY_ITEM_TABLE,
    KEYRING_BASE_ITEM_ID,
    KEYRING_ITEM_TABLE,
    PROGRESSIVE_COUNTS,
    PROGRESSIVE_ITEMS,
    TRAP_AP_IDS_SET,
    TRAP_DISGUISE_POOL,
    TRAP_ITEMS,
    FORM_DISPLAY_TREASURE,
    TRANSFORM_SACRIFICED_TREASURES,
    TRANSFORM_UNLOCK_ITEMS,
    TRANSFORM_UNLOCK_PROGRESSIVE_COUNTS,
    QOL_FORM_EXTRA_COPIES,
    ROOM_KEY_BASE_ITEM_ID,
    ROOM_KEY_ITEMS,
    COMPASS_ITEMS,
    SIDE_GRANTED_ITEMS,
    TREASURE_TABLE,
    WL3ItemData,
)
from .locations import BASE_LOC_ID, BOSS_DEFEAT_LOCATION_TABLE, COIN_BLOCK_LOCATION_TABLE, COIN_LOCATION_TABLE, DOOR_SIGN_LOCATION_TABLE, KEY_LOCATION_TABLE, LOCATION_TABLE, SHOP_LOCATION_TABLE
from Options import OptionGroup
from .options import (WL3Options, KeyShuffle, CombinedItems, BossDefeats,
                      GolfPrice, GolfBuilding, IHateGolf,
                      GolfParHints, golf_par_hints_split,
                      StartWith, ReduceFlashing, NonStopChests, InGameMessages,
                      MapTracking, LevelHUD,
                      TrapFill, TrapWeights, LocalFillPercent,
                      MusicShuffle, OtherGamesMusic,
                      EnemyPaletteShuffle, LevelBGPaletteShuffle,
                      OverworldBGPaletteShuffle,
                      WarioPaletteShuffle, WarioColors,
                      DifficultyOptions, MinorGlitches,
                      RudyHitPoints, EntranceShuffle,
                      Shopsanity, ShopPriceTier)
from .regions import create_regions
from .rom import WL3ProcedurePatch, write_tokens, KEY_COLOR_PALS, COMBINED_ITEM_PAL
from .rules import MUSIC_BOXES, set_rules
from .tracker_maps import (MAP_PAGE_GROUPS, OVERWORLD_MAP_INDEX, OVERWORLD_BOSSES_MAP,
                           ITEM_PAGE_ITEMS,
                           ITEM_PAGE_LAYOUTS, MAP_ITEM_LAYOUTS, MAP_ITEM_LAYOUTS_RIGHT,
                           MAP_ITEM_LAYOUTS_BOTTOM, ROOM_PANELS, MARKER_ICON, MARKER_FORM_ICONS,
                           WARIO_MARKER_RISE)
from . import client as _client  # noqa: F401 — registers WL3Client with AutoBizHawkClientRegister


# Level unlock groups eligible for random starts.
# Each tuple unlocks a level with a sphere-0 grey chest; music box unlocks excluded.
RANDOM_START_ELIGIBLE = [
    ("Blue Tablet", "Green Tablet"),                 # Desert Ruins
    ("Top Half of Scroll", "Bottom Half of Scroll"), # The Volcano's Base
    ("Skull Ring Red", "Skull Ring Blue"),            # Tower of Revival
    ("Trident", "Yellow Book"),                      # The Steep Canyon
    ("Sky Key",),                                    # Above the Clouds
    ("Ornamental Fan",),                             # The Stagnant Swamp
    ("Blue Book", "Magic Wand"),                     # The Frigid Sea
    ("Torch",),                                      # Forest of Fear
]
RANDOM_START_ELIGIBLE_COMBINED = [
    ("Tablets",),
    ("Scroll",),
    ("Skull Ring",),
    ("Trident & Yellow Book",),
    ("Sky Key",),
    ("Ornamental Fan",),
    ("Blue Book & Magic Wand",),
    ("Torch",),
]

# All 10 boss chest locations
BOSS_CHEST_LOCATIONS = [
    "The Grasslands - Grey Chest",         # Wormwould
    "A Town in Chaos - Red Chest",         # Shoot
    "Sea Turtle Rocks - Grey Chest",       # Scowler
    "The Stagnant Swamp - Green Chest",    # Jamano
    "Out of the Woods - Blue Chest",       # Anonster
    "The Pool of Rain - Green Chest",      # Wolfenboss
    "Bank of the Wild River - Green Chest", # Pesce
    "The Stagnant Swamp - Red Chest",      # Muddee
    "The Volcano's Base - Grey Chest",     # Doll Boy
    "Desert Ruins - Blue Chest",           # Yellow Belly
]

class WL3Item(Item):
    game = "Wario Land 3"


class WL3WebWorld(WebWorld):
    theme = "ocean"
    tutorials = [
        Tutorial(
            tutorial_name="Setup Guide",
            description="How to set up Wario Land 3 Randomizer with Archipelago",
            language="English",
            file_name="setup_en.md",
            link="setup/en",
            authors=["RVPA"],
        )
    ]
    option_groups = [
        OptionGroup("Shopsanity", [Shopsanity, ShopPriceTier]),
        OptionGroup("Golf", [GolfPrice, GolfBuilding, IHateGolf,
                             GolfParHints]),
        OptionGroup("Quality of Life", [ReduceFlashing,
                                       NonStopChests, InGameMessages,
                                       MapTracking, LevelHUD,
                                       TrapFill, TrapWeights, LocalFillPercent,
                                       RudyHitPoints]),
        OptionGroup("Cosmetics", [MusicShuffle, OtherGamesMusic,
                                  OverworldBGPaletteShuffle,
                                  LevelBGPaletteShuffle, EnemyPaletteShuffle,
                                  WarioPaletteShuffle, WarioColors]),
        # OptionGroup("Entrance Rando (experimental)", [EntranceShuffle]),
    ]


class WL3Settings(ap_settings.Group):
    class RomFile(ap_settings.UserFilePath):
        """Path to the unmodified Wario Land 3 (USA/EUR) GBC ROM."""
        copy_to   = "warioland3.gbc"
        description = "Wario Land 3 ROM File"
        md5s      = []

    class UTPackPath(ap_settings.FilePath):
        """Level map pack (WL3AP.zip from tools/build_tracker_pack.py) for
        Universal Tracker's map tab. Empty: asked for the first time the
        tracker opens; cancel that and no map tab is shown."""
        required = False
        ut_dialog_name = "Select the Wario Land 3 map pack (WL3AP.zip)"

    class WL2RomFile(ap_settings.UserFilePath):
        """Optional: your Wario Land II (USA, Europe) Game Boy Color ROM,
        for the Other Games' Music option. Empty: the ROM is looked for among the
        other Archipelago games' ROMs in host.yaml and in the Archipelago folder."""
        required = False
        description = "Wario Land II ROM File (optional)"
        md5s = []

    rom_file:  RomFile = RomFile(RomFile.copy_to)
    class CrystalRomFile(ap_settings.UserFilePath):
        """Optional: your Pokemon Crystal (USA, Europe) (v1.0 or Rev 1) ROM, for the
        Other Games' Music option. Empty: the ROM is looked for among the
        other Archipelago games' ROMs in host.yaml and in the Archipelago folder."""
        required = False
        description = "Pokemon Crystal ROM File (optional)"
        md5s = []

    class OracleAgesRomFile(ap_settings.UserFilePath):
        """Optional: your Zelda: Oracle of Ages (USA, Australia) ROM, for the
        Other Games' Music option. Empty: the ROM is looked for among the
        other Archipelago games' ROMs in host.yaml and in the Archipelago folder."""
        required = False
        description = "Oracle of Ages ROM File (optional)"
        md5s = []

    class OracleSeasonsRomFile(ap_settings.UserFilePath):
        """Optional: your Zelda: Oracle of Seasons (USA, Australia) ROM, for
        the Other Games' Music option. Empty: the ROM is looked for among the
        other Archipelago games' ROMs in host.yaml and in the Archipelago folder."""
        required = False
        description = "Oracle of Seasons ROM File (optional)"
        md5s = []

    class LadxRomFile(ap_settings.UserFilePath):
        """Optional: your Zelda: Link's Awakening DX ROM, for the Other
        Awakening Music option. Empty: the ROM is looked for among the
        other Archipelago games' ROMs in host.yaml and in the Archipelago folder."""
        required = False
        description = "Link's Awakening DX ROM File (optional)"
        md5s = []

    class Sml2RomFile(ap_settings.UserFilePath):
        """Optional: your Super Mario Land 2: 6 Golden Coins ROM, for the
        Other Games' Music option. Empty: the ROM is looked for among the
        other Archipelago games' ROMs in host.yaml and in the Archipelago folder."""
        required = False
        description = "Super Mario Land 2 ROM File (optional)"
        md5s = []

    class Wl1RomFile(ap_settings.UserFilePath):
        """Optional: your Wario Land: Super Mario Land 3 ROM, for the Other
        Land 1 Music option. Empty: the ROM is looked for among the
        other Archipelago games' ROMs in host.yaml and in the Archipelago folder."""
        required = False
        description = "Wario Land: Super Mario Land 3 ROM File (optional)"
        md5s = []

    wl2_rom_file: WL2RomFile | str = ""
    crystal_rom_file: CrystalRomFile | str = ""
    oracle_ages_rom_file: OracleAgesRomFile | str = ""
    oracle_seasons_rom_file: OracleSeasonsRomFile | str = ""
    ladx_rom_file: LadxRomFile | str = ""
    sml2_rom_file: Sml2RomFile | str = ""
    wl1_rom_file: Wl1RomFile | str = ""
    ut_pack_path: UTPackPath | str = UTPackPath()
    # (.apwl3 files are opened by the standard BizHawk client, through
    # WL3Client.patch_suffix: it patches, starts EmuHawk and connects to the
    # room. Auto-start is bizhawkclient_options.rom_start, as for every
    # BizHawk game; the rom_start that used to be here is no longer read.)


# Universal Tracker item icons beside the map. False = maps only. The icons
# are what makes the map page slow (tested 2026-11-22: smooth without any,
# very laggy with ~220), so tracker_maps.py lists only a few.
SHOW_TRACKER_ITEMS = True


def _tracker_map_index(data: Any) -> int:
    """Universal Tracker auto-tabbing: the client's published level (1-25;
    0 outside a level, 26 the Golf Building) -> its map's place in maps.json
    (the levels in order, then the overworld). -1 keeps the tab that's open."""
    if isinstance(data, int):
        if 1 <= data <= 25:
            return data - 1
        if data == 0:
            return OVERWORLD_MAP_INDEX
        return -1
    # nothing published yet (the game client isn't connected): show the
    # overworld rather than an empty white page
    return OVERWORLD_MAP_INDEX


def _tracker_wario_marker(index: int, data: Any) -> Any:
    """Universal Tracker's position icon: the client's published position
    ([level 1-25, x, y, facing right 1 / left 0, form] in level pixels;
    client.py _position_loop)
    -> where to draw Wario's marker on the map tab that's open (the icon is
    centred on the spot). None hides it: another level's map, the overworld,
    or a spot outside every room on the map."""
    try:
        values = [int(v) for v in data]
        level, x, y = values[:3]
    except (TypeError, ValueError):
        return None
    right = values[3] if len(values) > 3 else 1
    form = values[4] if len(values) > 4 else 0      # (a client from before the forms: plain Wario)
    # his picture in the form he is in; a form without one: plain Wario's;
    # a pack without any of them: the pin
    icons = MARKER_FORM_ICONS.get(form) or MARKER_FORM_ICONS.get(0)
    icon = icons[0 if right else 1] if icons else MARKER_ICON
    if not 1 <= level <= len(ROOM_PANELS) or index != level - 1:
        return None
    for x0, y0, x1, y1, px, py in ROOM_PANELS[index]:
        if x0 <= x < x1 and y0 <= y - 1 < y1:           # (y: his feet, the row under him)
            return px + x - x0, py + y - y0 - WARIO_MARKER_RISE, icon
    return None


def _launch_adjuster(*args) -> None:
    """Launcher: the Wario Land 3 Adjuster, in a process of its own (it is
    a tkinter window, and the Launcher is not)."""
    from .adjuster import main
    try:
        from worlds.LauncherComponents import launch as launch_component
    except ImportError:                 # Archipelago before 0.6.0
        from worlds.LauncherComponents import launch_subprocess as launch_component
    launch_component(main, name="Wario Land 3 Adjuster", args=args)


def _add_launcher_components() -> None:
    try:
        from worlds.LauncherComponents import Component, Type, components
    except ImportError:
        return
    if any(c.display_name == "Wario Land 3 Adjuster" for c in components):
        return
    kwargs = {"func": _launch_adjuster, "component_type": Type.ADJUSTER}
    try:                                # its picture in the Launcher's list (the gold music box)
        from worlds.LauncherComponents import icon_paths
        icon_paths["wl3_adjuster"] = "ap:%s/data/adjuster_icon.png" % __name__
        kwargs["icon"] = "wl3_adjuster"
    except ImportError:
        pass
    try:
        components.append(Component("Wario Land 3 Adjuster", description=
                                    "Choose the songs and colors of a Wario Land 3 patch (.apwl3) after generation.",
                                    **kwargs))
    except TypeError:                   # no description yet in this Archipelago
        components.append(Component("Wario Land 3 Adjuster", **kwargs))


_add_launcher_components()


class WL3World(World):
    """Wario Land 3 — randomizes all 100 treasure chests."""

    game                 = "Wario Land 3"
    options_dataclass    = WL3Options
    topology_present     = True
    web                  = WL3WebWorld()
    settings:            ClassVar[WL3Settings]

    # Universal Tracker rebuilds this world from the seed's slot data alone
    # (generate_early reads it back), so it needs no YAML and always tracks
    # with the options the seed was made with.
    ut_can_gen_without_yaml = True

    @staticmethod
    def interpret_slot_data(slot_data: Dict[str, Any]) -> Dict[str, Any]:
        return slot_data

    # Universal Tracker: the game client publishes the names of the bosses
    # beaten so far under this data storage key (client.py
    # _publish_bosses_beaten). It turns each one's event (rules.py
    # set_rules: only in seeds won by bosses without boss-defeat checks)
    # from "in reach" to done.
    found_entrances_datastorage_key = ("wl3_bosses_beaten_{player}",)

    def reconnect_found_entrances(self, storage_key: str, storage_value: Any) -> None:
        from .rules import boss_event_name
        if getattr(self.multiworld, "enforce_deferred_connections", "off") == "off":
            return
        for boss in storage_value or []:
            try:
                event = self.multiworld.get_location(boss_event_name(str(boss)), self.player)
            except KeyError:
                continue                    # no such event in this seed
            event.access_rule = lambda state: True

    def _tracker_world(self) -> Dict[str, Any]:
        """Universal Tracker's map tab: the level maps with every check at
        its spot, and the overworld. The maps are renders of the game's own
        art, so they aren't in the apworld: the player points the
        ut_pack_path setting at the pack once. This is set per seed (on the
        world, not the class: UT falls back to the world when the class has
        none) because the pack holds two sets of level maps, with and without
        padlocks on the locked doors."""
        # Which maps: padlocks on the level maps only with Locked Doors, and
        # the overworld with its row of boss pictures only when the seed is
        # won by beating bosses. Under each picture: the boss-defeat check
        # with Boss Defeats on; without it, the boss's event (rules.py
        # set_rules), so the row still shows which bosses are in reach.
        from .options import VictoryCondition
        bosses = int(self.options.victory_condition) == VictoryCondition.option_bosses
        suffix, ow_map = "", "overworld"
        if bosses:
            suffix, ow_map = "_bosses", OVERWORLD_BOSSES_MAP
        maps_file = "maps/maps" + ("_locked" if self.options.locked_doors else "") + suffix + ".json"
        groups = [(title, ow_map) if maps == "overworld" else (title, maps)
                  for title, maps in MAP_PAGE_GROUPS]
        items: Dict[str, Any] = {}
        if ITEM_PAGE_ITEMS and SHOW_TRACKER_ITEMS:
            # the item tracker: icons light up as items arrive, beside the
            # map and on a tab of their own (icons come from the pack too)
            items = {
                "item_page_items":            ITEM_PAGE_ITEMS,
                # No separate item tab ("item_page_item_layouts":
                # ITEM_PAGE_LAYOUTS): its icons are built even while the tab
                # is hidden, and every greyable icon costs frame time. Left
                # out 2026-11-22 to see if that is the map page's lag.
                "map_page_item_layouts_left": MAP_ITEM_LAYOUTS,
                "map_page_item_layouts_right": MAP_ITEM_LAYOUTS_RIGHT,
                "map_page_item_layouts_bottom": MAP_ITEM_LAYOUTS_BOTTOM,
            }
        return {
            **items,
            "external_pack_key":  "ut_pack_path",
            "map_page_maps":      maps_file,
            "map_page_locations": "locations/locations.json",
            "map_page_groups":    groups,
            # auto-tabbing: the game client publishes the level Wario is in
            # (client.py _publish_current_level) under this data storage key
            "map_page_setting_key": "wl3_current_level_{player}",
            "map_page_index":       _tracker_map_index,
            # Wario's marker on the level map, from the position the client
            # publishes with the level
            "location_setting_key": "wl3_position_{player}",
            "location_icon_coords": _tracker_wario_marker,
        }

    item_name_to_id      = {
        **{name: data.ap_id for name, data in ITEM_TABLE.items()},
        **{name: data.ap_id for name, data in KEY_ITEM_TABLE.items()},
        **{name: data.ap_id for name, data in KEYRING_ITEM_TABLE.items()},
    }
    location_name_to_id  = {
        **{name: data.ap_id for name, data in LOCATION_TABLE.items()},
        **{name: data.ap_id for name, data in KEY_LOCATION_TABLE.items()},
        # Coin locations are always in the name→id map (so the AP server
        # recognizes them); they're only added as actual locations on the
        # multiworld side when world.options.bigcoinsanity is on.
        **{name: data.ap_id for name, data in COIN_LOCATION_TABLE.items()},
        # 10 boss-defeat locations, added to the multiworld only when the
        # boss_defeats option is enabled (see create_regions).
        **{name: data.ap_id for name, data in BOSS_DEFEAT_LOCATION_TABLE.items()},
        # 10 shopsanity locations, added to the multiworld only when the
        # shopsanity option is enabled (see create_regions).
        **{name: data.ap_id for name, data in SHOP_LOCATION_TABLE.items()},
        # 44 coin-block locations, added to the multiworld only when the
        # coin_blocksanity option is enabled (see create_regions).
        **{name: data.ap_id for name, data in COIN_BLOCK_LOCATION_TABLE.items()},
        # Door signposts (see DOOR_SIGN_LOCATION_TABLE).
        **{name: data.ap_id for name, data in DOOR_SIGN_LOCATION_TABLE.items()},
    }

    item_name_groups = {
        "Grab":      {"Progressive Grab"},
        "Flippers":  {"Progressive Flippers"},
        "Overalls":  {"Progressive Overalls"},
        "Music Box": {"Red Music Box", "Blue Music Box", "Yellow Music Box", "Green Music Box", "Gold Music Box"},
        "Compasses": set(COMPASS_ITEMS),
    }

    # ------------------------------------------------------------------
    # Item creation
    # ------------------------------------------------------------------

    def create_item(self, name: str) -> WL3Item:
        if name in KEY_ITEM_TABLE:
            data = KEY_ITEM_TABLE[name]
            return WL3Item(name, ItemClassification.progression, data.ap_id, self.player)
        if name in KEYRING_ITEM_TABLE:
            data = KEYRING_ITEM_TABLE[name]
            return WL3Item(name, ItemClassification.progression, data.ap_id, self.player)
        data = ITEM_TABLE[name]
        return WL3Item(name, data.classification, data.ap_id, self.player)

    def generate_early(self) -> None:
        # Filler items that rolled "stay local" in create_items — placed at
        # random own-world locations by pre_fill below. List, not set,
        # because we may keep duplicates.
        self._local_filler_items: List[WL3Item] = []

        # Universal Tracker: take the options that shape the logic from the
        # seed's slot data (logic_settings; "door_signs" is Locked Doors in
        # seeds made before it was listed there).
        ut_slot_data = getattr(self.multiworld, "re_gen_passthrough", {}).get(self.game)
        ut_logic = (ut_slot_data or {}).get("logic") or {}
        for name, value in (ut_logic.get("options") or {}).items():
            if hasattr(self.options, name):
                getattr(self.options, name).value = value
        if ut_slot_data and "locked_doors" not in (ut_logic.get("options") or {}):
            self.options.locked_doors.value = int(bool(ut_slot_data.get("door_signs", False)))
        self.tracker_world = self._tracker_world()

        # Pick which levels get Keyring treatment. If keyring_count > 0, force
        # key_shuffle to Full so the non-keyringed levels' keys are still in
        # the pool and shuffled.
        count = int(self.options.keyring_count)
        self.keyringed_level_names: set = set()
        if count > 0:
            if self.options.key_shuffle == KeyShuffle.option_vanilla:
                self.options.key_shuffle.value = KeyShuffle.option_full
            level_names = [data.level_name for data in KEYRING_ITEM_TABLE.values()]
            n = min(count, len(level_names))
            self.keyringed_level_names = set(self.random.sample(level_names, n))
        if "keyringed_level_names" in ut_logic:
            self.keyringed_level_names = set(ut_logic["keyringed_level_names"])

        # Enemizer can drop form-dependent enemies (Snakes need Flute,
        # Webbers need a charge form, etc.) into rooms outside their
        # vanilla logical context. Force Transformation Shuffle on so
        # the form items are placed in logic and AP guarantees the
        # player has access to the right form before reaching those
        # rooms.
        if self.options.enemizer and not self.options.transformation_shuffle:
            self.options.transformation_shuffle.value = 1

        # Entrance Shuffle — precompute the permutation here so set_rules
        # can route each level's access requirement through the shuffled
        # positions. Stored on self so both write_tokens (rom.py) and
        # set_rules (rules.py) read the same map without re-shuffling.
        #   entrance_map[pos] = target_owlevel_idx
        #   - pos 0..24 = regular overworld positions
        #   - pos 25    = Temple slot (only mixed into pool under with_temple)
        #   - target 0..24 = load that regular level; target 25 = load Temple
        # Entrance shuffle temporarily disabled — always identity map.
        # Re-enable by restoring the block below and re-adding
        # entrance_shuffle to WL3Options in options.py.
        self.entrance_map = list(range(26))

        # Shopsanity — pick the 10 randomized slot prices ONCE here so
        # both write_tokens (rom.py, patches ROM) and fill_slot_data
        # (surfaces prices to the client for shop-entry hints) read the
        # same list. Bands per tier: 2 slots near min (bottom 15%), 2 near
        # max (top 15%), 6 randomly in the middle. Slot order shuffled.
        def _pick_prices(rng, lo: int, hi: int) -> list:
            span = hi - lo
            low_edge = lo + span * 15 // 100
            high_edge = hi - span * 15 // 100
            prices = []
            prices += [rng.randint(lo, low_edge)                for _ in range(2)]
            prices += [rng.randint(high_edge, hi)               for _ in range(2)]
            prices += [rng.randint(low_edge + 1, high_edge - 1) for _ in range(6)]
            rng.shuffle(prices)
            return prices

        tier = int(self.options.shop_price_tier)
        if   tier == 0: self.shop_prices = _pick_prices(self.random, 1, 50)
        elif tier == 2: self.shop_prices = _pick_prices(self.random, 50, 500)
        else:           self.shop_prices = _pick_prices(self.random, 25, 200)
        # Sort ascending so slot 1 is always cheapest, slot 10 most expensive.
        self.shop_prices.sort()
        # opt = int(self.options.entrance_shuffle)
        # if opt != 0:
        #     pool_size = 26 if opt == 2 else 25   # with_temple mixes Temple
        #     indices = list(range(pool_size))
        #     self.random.shuffle(indices)
        #     for pos, target in enumerate(indices):
        #         self.entrance_map[pos] = target


    def create_items(self) -> None:
        items: List[WL3Item] = []
        skip_items = set()
        filler_items = ["1 Coin"] * 15 + ["50 Coins"] * 10 + ["25 Coins"] * 5 + ["10 Coins"]

        sw = int(self.options.start_with)   # 0=nothing / 1=axe / 2=magnifying_glass / 3=both
        if sw in (StartWith.option_axe, StartWith.option_both):
            skip_items.add("Axe")
            self.multiworld.push_precollected(self.create_item("Axe"))

        if sw in (StartWith.option_magnifying_glass, StartWith.option_both):
            skip_items.add("Magnifying Glass")
            self.multiworld.push_precollected(self.create_item("Magnifying Glass"))

        # Transformation Shuffle: 12 filler treasures are replaced by Form items.
        if self.options.transformation_shuffle:
            skip_items |= TRANSFORM_SACRIFICED_TREASURES

        ci_mode = int(self.options.combined_items)
        combine_overworld = ci_mode in (CombinedItems.option_overworld, CombinedItems.option_both)
        combine_in_level  = ci_mode in (CombinedItems.option_in_level,  CombinedItems.option_both)

        random_starts = int(self.options.random_level_starts)
        if random_starts > 0:
            eligible = RANDOM_START_ELIGIBLE_COMBINED if combine_overworld else RANDOM_START_ELIGIBLE
            count = min(random_starts, len(eligible))
            picks = self.random.sample(eligible, count)
            for group in picks:
                for name in group:
                    skip_items.add(name)
                    self.multiworld.push_precollected(self.create_item(name))

        # Determine which individuals to skip and which combineds to add.
        skip_individuals: set = set()
        add_combined: dict = {}
        if combine_overworld:
            skip_individuals |= INDIVIDUAL_OVERWORLD_NAMES
            add_combined.update(COMBINED_ITEMS_OVERWORLD)
        if combine_in_level:
            skip_individuals |= INDIVIDUAL_IN_LEVEL_NAMES
            add_combined.update(COMBINED_ITEMS_IN_LEVEL)

        # Base pool: regular treasures minus anything absorbed by combines.
        for name in TREASURE_TABLE:
            if name in skip_individuals or name in skip_items:
                continue
            items.append(self.create_item(name))

        # Add combined items.
        for name in add_combined:
            if name not in skip_items:
                items.append(self.create_item(name))

        # Progressive items (always added)
        for name, count in PROGRESSIVE_COUNTS.items():
            for _ in range(count):
                items.append(self.create_item(name))

        # Transform unlock items — player-activated abilities (Select+button).
        # All are progression; placed in logic by rules.py.
        # When on, 12 filler treasures are removed from the pool (see
        # TRANSFORM_SACRIFICED_TREASURES in items.py) and replaced by Forms.
        # Progressive Vampire has 2 copies (tier 1 = Vampire, tier 2 = Bat).
        if self.options.transformation_shuffle:
            for name in TRANSFORM_UNLOCK_ITEMS:
                count = TRANSFORM_UNLOCK_PROGRESSIVE_COUNTS.get(name, 1)
                # "Transformations + QoL Forms": the extra form upgrades.
                if self.options.transformation_shuffle.value == 2:
                    count += QOL_FORM_EXTRA_COPIES.get(name, 0)
                for _ in range(count):
                    items.append(self.create_item(name))

        # Door keys — one copy each, with the Locked Doors option. A door with a signpost
        # brings its own location (DOOR_SIGN_LOCATION_TABLE), so its key is
        # added with the signposts below, outside the base 100; any other
        # door key takes one of the base 100's filler slots.
        sign_doors = {data.door_index for data in DOOR_SIGN_LOCATION_TABLE.values()}
        signed_door_keys = [name for name, data in ROOM_KEY_ITEMS.items()
                            if data.ap_id - ROOM_KEY_BASE_ITEM_ID in sign_doors]
        locked_doors = bool(self.options.locked_doors)
        for name in (ROOM_KEY_ITEMS if locked_doors else ()):
            if name not in signed_door_keys:
                items.append(self.create_item(name))

        # Fill remaining slots to reach 100 using coin bundles. Use the existing
        # bundle distribution tables as the starting point, then top up with 1-coin fillers.
        if combine_overworld:
            base_counts = dict(CREST_EXTRA_COUNTS)
        else:
            base_counts = dict(CREST_DEFAULT_EXTRA_COUNTS)
        base_total = sum(base_counts.values())
        slots_remaining = 100 - len(items)
        if slots_remaining >= base_total:
            # Use the full distribution table; top up with extra filler
            for name, count in base_counts.items():
                for _ in range(count):
                    items.append(self.create_item(name))
            for _ in range(slots_remaining - base_total):
                items.append(self.create_item(self.random.choice(filler_items)))
        else:
            # Less slots than the table wants — fill with extra filler
            for _ in range(slots_remaining):
                items.append(self.create_item(self.random.choice(filler_items)))

        assert len(items) == 100, f"Expected 100 items, got {len(items)}"

        # Key shuffle: add all 100 key items to the pool
        # Full: pool is 200 with free placement across all locations
        # Keyring levels: skip 4 individual keys, add 1 Keyring + 3 filler instead.
        if self.options.key_shuffle != KeyShuffle.option_vanilla:
            for name, data in KEY_ITEM_TABLE.items():
                if data.level_name in self.keyringed_level_names:
                    continue
                items.append(self.create_item(name))
            for level_name in self.keyringed_level_names:
                items.append(self.create_item(f"{level_name} Keyring"))
                # 3 filler items to preserve pool size (keyring replaces 4 keys)
                for _ in range(3):
                    items.append(self.create_item(self.random.choice(filler_items)))

        # Big Coinsanity: 200 new coin locations need 200 new filler items so
        # the pool stays balanced. Use different Crests — same filler
        # as other slot-padding above. These become trap candidates downstream.
        if self.options.bigcoinsanity:
            for _ in range(200):
                items.append(self.create_item(self.random.choice(filler_items)))

        # Boss Defeats: 10 new boss-defeat locations need 10 new filler items.
        # Same pattern as bigcoinsanity — random filler, trap candidates
        # downstream.
        if self.options.boss_defeats:
            for _ in range(10):
                items.append(self.create_item(self.random.choice(filler_items)))

        # Shopsanity: 10 new shop-slot locations need 10 new filler items.
        # Same pattern as boss_defeats — random filler, trap candidates
        # downstream. Players buy each slot with in-game coins.
        if self.options.shopsanity:
            for _ in range(10):
                items.append(self.create_item(self.random.choice(filler_items)))

        # Coin Blocksanity: 44 new coin-block locations need 44 new filler
        # items. Same pattern as bigcoinsanity — random filler, trap
        # candidates downstream.
        if self.options.coin_blocksanity:
            for _ in range(44):
                items.append(self.create_item(self.random.choice(filler_items)))

        # Door signposts: one location per signposted door, filled by that
        # door's key (filler if a signpost's door has no key item).
        if locked_doors:
            for name in signed_door_keys:
                items.append(self.create_item(name))
            for _ in range(len(DOOR_SIGN_LOCATION_TABLE) - len(signed_door_keys)):
                items.append(self.create_item(self.random.choice(filler_items)))

        # HUD on Shuffled: a Compass a level, each in a filler item's place.
        # A Compass no filler is left for is given from the start.
        if self.options.hud == LevelHUD.option_shuffled:
            filler_indices = [i for i, it in enumerate(items)
                              if it.classification == ItemClassification.filler]
            self.random.shuffle(filler_indices)
            for name in COMPASS_ITEMS:
                if filler_indices:
                    items[filler_indices.pop()] = self.create_item(name)
                else:
                    self.multiworld.push_precollected(self.create_item(name))

        # Trap replacement: swap a % of filler items for random trap items.
        # Runs after key shuffle so keyring-padding fillers are also candidates.
        # Trap Weights builds the pick pool — each trap name is repeated
        # `weight` times so random.choice naturally picks proportionally.
        # Weight 0 → excluded; if every trap weight is 0 the loop is a
        # no-op (same end state as Trap Fill % = 0).
        trap_pct = int(self.options.trap_fill)
        weights = self.options.trap_weights.value
        trap_names: list[str] = []
        for n in TRAP_ITEMS.keys():
            w = int(weights.get(n, 1))    # missing key → default weight 1
            if w > 0:
                trap_names.extend([n] * w)
        if trap_pct > 0 and trap_names:
            filler_indices = [
                i for i, it in enumerate(items)
                if it.classification == ItemClassification.filler
            ]
            num_traps = (len(filler_indices) * trap_pct + 50) // 100
            if num_traps > 0:
                victim_indices = self.random.sample(filler_indices, num_traps)
                for idx in victim_indices:
                    trap_name = self.random.choice(trap_names)
                    items[idx] = self.create_item(trap_name)

        # Local Filler %: per-instance roll on each filler item — if it
        # rolls local, set aside for pre_fill to place at a random
        # own-world location instead of letting AP shuffle it across
        # the multiworld. Same approach as papermario's LocalConsumables.
        local_pct = int(self.options.local_fill_percent)
        if local_pct > 0:
            keep = []
            for item in items:
                if item.classification == ItemClassification.filler \
                        and self.random.randint(1, 100) <= local_pct:
                    self._local_filler_items.append(item)
                else:
                    keep.append(item)
            items = keep

        self.multiworld.itempool += items

    # ------------------------------------------------------------------
    # Region / location creation
    # ------------------------------------------------------------------

    def generate_basic(self) -> None:
        # 16 random bytes that tie this ROM to this room: written into the ROM (rom.py), registered with the room as a
        # login name for this slot (modify_multidata), and used by the client
        # to log in (client.py set_auth). A ROM from another seed has bytes
        # the room doesn't know, so the server refuses it.
        self.auth = self.random.randbytes(16)
        # The levels' music from other games (rom.py write_tokens puts the
        # plan in the patch).
        from .rom import plan_music
        self.music_plan = plan_music(self)

    def modify_multidata(self, multidata: Dict[str, Any]) -> None:
        token = base64.b64encode(self.auth).decode("ascii")
        multidata["connect_names"][token] = multidata["connect_names"][self.player_name]

    def create_regions(self) -> None:
        regions = create_regions(self)
        self.multiworld.regions += list(regions.values())

    # ------------------------------------------------------------------
    # Rules
    # ------------------------------------------------------------------

    def set_rules(self) -> None:
        set_rules(self)

    # ------------------------------------------------------------------
    # Pre-fill — restrict music box placement if requested
    # ------------------------------------------------------------------

    def pre_fill(self) -> None:
        ks = self.options.key_shuffle
        if ks == KeyShuffle.option_vanilla:
            # Lock each key item to its own location (not in item pool).
            for loc_name, loc_data in KEY_LOCATION_TABLE.items():
                loc = self.multiworld.get_location(loc_name, self.player)
                key_item_name = f"{loc_data.level_name} {loc_data.color_name} Key"
                item = WL3Item(key_item_name, ItemClassification.progression,
                               KEY_ITEM_TABLE[key_item_name].ap_id, self.player)
                loc.place_locked_item(item)
        # Full: keys are in the pool and placed freely by AP.

        # Local Filler %: place the items we set aside in create_items at
        # random EMPTY own-world locations. Empty = no locked item yet
        # (so we don't clobber vanilla keys placed above) and no AP item
        # event already assigned. Locations that don't fit are left for
        # AP's normal fill — and any leftover local items spill back into
        # the multiworld pool so generation can never fail from this.
        if self._local_filler_items:
            empty_locs = [
                loc for loc in self.multiworld.get_locations(self.player)
                if loc.item is None
            ]
            self.random.shuffle(empty_locs)
            placed = 0
            for loc in empty_locs:
                if not self._local_filler_items:
                    break
                if not loc.can_fill(self.multiworld.state,
                                    self._local_filler_items[-1], False):
                    continue
                loc.place_locked_item(self._local_filler_items.pop())
                placed += 1
            # Any local items we couldn't place return to the multiworld
            # pool so the seed still generates.
            self.multiworld.itempool += self._local_filler_items
            self._local_filler_items = []

        # (MusicBoxShuffle option removed — music boxes now always shuffle
        # anywhere in the multiworld. If per-boss placement is needed later
        # it can be re-added as a sub-option.)

        # Bootstrap only runs when starting access is tight. The chain places
        # 5 specific items at 5 specific grey chests, which makes early-game
        # uniform across seeds — only pay that variety cost when needed.
        #
        # Skip when: start_with grants Axe (Axe alone unlocks Peaceful Village +
        #            Vast Plain → 3 levels accessible at start)
        #         OR random_level_starts >= 3 (3+ random level groups precollected)
        # Run otherwise (no axe AND rls <= 2).
        sw = int(self.options.start_with)
        swa = sw in (StartWith.option_axe, StartWith.option_both)
        rls = int(self.options.random_level_starts)
        if swa or rls >= 3:
            return

        # Sphere-0 is just one location ("Out of the Woods - Grey Chest"), so
        # AP main fill can't always find a working placement order — gens fail.
        # Hand-place a chain of level-unlock keys (Axe / Ornamental Fan /
        # Sky Key / Torch / Jar) starting at OOTW Grey, then chaining through
        # each unlocked level's grey chest. Each placement is at a chest that
        # was opened by an earlier placement, so the chain is self-consistent
        # (the player picks up key N at sphere-N's grey chest, which they
        # reached via key N-1).
        #
        # We do NOT pre-place ability items — once these 5 keys open 5 levels,
        # AP has plenty of sphere room to handle abilities organically.
        if ks:
            pflocation = "Key"
        else:
            pflocation = "Chest"
        _LEVEL_KEY_UNLOCKS: Dict[str, List[str]] = {
            "Axe":            ["The Peaceful Village - Grey " + pflocation,
                               "The Vast Plain - Grey " + pflocation],
            "Ornamental Fan": ["The Stagnant Swamp - Grey " + pflocation],
            "Sky Key":        ["Above the Clouds - Grey " + pflocation],
            "Torch":          ["Forest of Fear - Grey " + pflocation],
            "Jar":            ["A Town in Chaos - Grey " + pflocation],
        }

        pool    = self.multiworld.itempool
        rng     = self.multiworld.random
        # Locations opened so far (start with sphere-0). When we place a key
        # at one, its unlocks join the queue.
        remaining = ["Out of the Woods - Grey " + pflocation]

        while remaining:
            loc_name = remaining.pop(0)
            loc = self.multiworld.get_location(loc_name, self.player)
            if loc.item is not None:
                continue  # already filled (e.g., by music-box pre-fill)

            # IMPORTANT: identify by enumerate-index, NOT by item object —
            # AP's Item.__eq__ compares (name, player), so pool.remove(chosen)
            # on a duplicate-name item could remove a DIFFERENT instance,
            # leaving `chosen` simultaneously locked at a location AND in the
            # pool. (Level keys are unique-named so it doesn't bite us today,
            # but it would the moment any duplicate-name item joins the chain.)
            candidate_idxs = [i for i, item in enumerate(pool)
                              if item.player == self.player
                              and item.name in _LEVEL_KEY_UNLOCKS]
            if not candidate_idxs:
                break  # no more level-keys to place; stop the chain

            chosen_idx = rng.choice(candidate_idxs)
            chosen = pool.pop(chosen_idx)
            loc.place_locked_item(chosen)

            # Queue the locations this item now unlocks for the next iteration.
            for next_loc_name in _LEVEL_KEY_UNLOCKS[chosen.name]:
                nxt = self.multiworld.get_location(next_loc_name, self.player)
                if nxt.item is None:
                    remaining.append(next_loc_name)

    # ------------------------------------------------------------------
    # Output — produce a .apwl3 patch file
    # ------------------------------------------------------------------

    def generate_output(self, output_directory: str) -> None:
        patch = WL3ProcedurePatch(
            player=self.player,
            player_name=self.multiworld.player_name[self.player],
        )
        write_tokens(self, patch)
        out_name = self.multiworld.get_out_file_name_base(self.player)
        patch.write(os.path.join(output_directory,
                                 f"{out_name}{WL3ProcedurePatch.patch_file_ending}"))

    def _build_chest_assignments(self) -> List[int]:
        """Return a 100-element list of in-game treasure IDs.

        Index: (owlevel - 1) * 4 + color_index  (matches CHEST_TABLE_OFFSET layout)
        For progressive items, tier is determined by which copy of the item
        this is (sorted by location index so tier 1 lands in the earlier chest).
        """
        chest_table = [0] * 100

        # Collect progressive item placements: name → sorted list of loc_index
        progressive_placements: Dict[str, List[int]] = {
            name: [] for name in PROGRESSIVE_ITEMS
        }

        for loc_name, loc_data in LOCATION_TABLE.items():
            location = self.multiworld.get_location(loc_name, self.player)
            item = location.item
            if item is None or item.player != self.player:
                # Foreign item — show a gem so the player sees what they're sending
                if item is not None:
                    cls = item.classification
                    if cls in (ItemClassification.progression,
                               ItemClassification.progression_skip_balancing):
                        chest_table[loc_data.loc_index] = 0x4E  # Red Gem
                    elif cls == ItemClassification.useful:
                        chest_table[loc_data.loc_index] = 0x50  # Blue Gem
                    else:
                        chest_table[loc_data.loc_index] = 0x4F  # Green Gem
                continue

            item_data = ITEM_TABLE.get(item.name)
            if item_data is None:
                # Key items (keysanity): write the AP-encoded key id
                # ($80 | (owlevel-1)*4 + color). SetTreasureTransitionParam
                # detects bit 7 and dispatches to wKeyInventory + shows the
                # pickup message (offline grant). LoadLevelTreasures also
                # remaps bit-7 → TREASURE_DUMMY in the working copy so the
                # chest popup tile/palette lookups stay in range.
                if item.name in KEY_ITEM_TABLE:
                    key_data = KEY_ITEM_TABLE[item.name]
                    chest_table[loc_data.loc_index] = (
                        0x80 | ((key_data.owlevel - 1) * 4 + key_data.color_index)
                    )
                # Keyring items: show the 4-keys "keyring" icon (TREASURE_KEYRING $66).
                elif item.name in KEYRING_ITEM_TABLE:
                    chest_table[loc_data.loc_index] = 0x66  # TREASURE_KEYRING
                continue

            # Trap items: show as red gem. tier_ids[0] is a TRAP_* constant,
            # NOT a treasure ID, so we must never write it to the chest table.
            if item_data.ap_id in TRAP_AP_IDS_SET:
                # Random treasure ID as visual disguise — the player can't
                # tell from the chest popup whether it's a real item or a
                # trap. ROM dispatches the trap via TrapChestTable, which
                # short-circuits before the regular grant flow.
                chest_table[loc_data.loc_index] = self.random.choice(TRAP_DISGUISE_POOL)
                continue

            # Transform unlock items: tier_ids are (byte_idx, bit_idx) pairs,
            # NOT treasure IDs. Show as the sacrificed treasure's icon so each
            # Form has a unique visual (see FORM_DISPLAY_TREASURE).
            if item.name in TRANSFORM_UNLOCK_ITEMS:
                chest_table[loc_data.loc_index] = FORM_DISPLAY_TREASURE[item.name]
                continue

            if item.name in PROGRESSIVE_ITEMS:
                progressive_placements[item.name].append(loc_data.loc_index)
            else:
                chest_table[loc_data.loc_index] = item_data.tier_ids[0]

        # Progressive ability chests always use tier 1 ID in ROM. The ROM
        # upgrades to tier 2 by itself on the second pickup
        # (GrantTreasureByID, treasure_clear.asm), whichever chest is first.
        for prog_name, loc_indices in progressive_placements.items():
            tier_ids = PROGRESSIVE_ITEMS[prog_name].tier_ids
            for loc_idx in loc_indices:
                chest_table[loc_idx] = tier_ids[0]

        return chest_table

    def _build_trap_chest_table(self) -> List[int]:
        """Return a 100-element list of TRAP_* IDs (1-5) per chest slot, or 0 for
        non-trap chests. Indexed identically to the regular chest table.
        Patched into ROM TrapChestTable; SetTreasureTransitionParam reads it
        and queues the trap on chest open instead of granting an item, so
        traps fire even with the AP client disconnected (offline solo seeds).
        """
        from .items import SIDE_TABLE_CODES  # AP item id → TRAP_* / door-key code
        trap_table = [0] * 100
        for loc_name, loc_data in LOCATION_TABLE.items():
            location = self.multiworld.get_location(loc_name, self.player)
            item = location.item
            if item is None or item.player != self.player:
                continue
            item_data = ITEM_TABLE.get(item.name)
            if item_data is None:
                continue
            trap_id = SIDE_TABLE_CODES.get(item_data.ap_id)
            if trap_id is not None:
                trap_table[loc_data.loc_index] = trap_id
        return trap_table

    def _build_trap_key_table(self) -> List[int]:
        """Like _build_trap_chest_table but for KEY locations (Full keysanity).
        SaveKeyToInventory reads ROM TrapKeyTable; non-zero entries queue the
        trap and skip the regular key/treasure inventory write.
        """
        from .items import SIDE_TABLE_CODES
        trap_table = [0] * 100
        for loc_name, loc_data in KEY_LOCATION_TABLE.items():
            location = self.multiworld.get_location(loc_name, self.player)
            item = location.item
            if item is None or item.player != self.player:
                continue
            item_data = ITEM_TABLE.get(item.name)
            if item_data is None:
                continue
            trap_id = SIDE_TABLE_CODES.get(item_data.ap_id)
            if trap_id is not None:
                idx = (loc_data.owlevel - 1) * 4 + loc_data.color_index
                trap_table[idx] = trap_id
        return trap_table

    def _build_trap_coin_table(self) -> List[int]:
        """Like _build_trap_chest_table but for COIN locations (bigcoinsanity).
        GrantCoinItem reads ROM TrapCoinTable[(owlevel-1)*8 + coin_idx]; non-zero
        entries queue the trap and skip the regular item grant.
        """
        from .items import SIDE_TABLE_CODES
        trap_table = [0] * 200
        if not self.options.bigcoinsanity:
            return trap_table
        for loc_name, loc_data in COIN_LOCATION_TABLE.items():
            location = self.multiworld.get_location(loc_name, self.player)
            item = location.item
            if item is None or item.player != self.player:
                continue
            item_data = ITEM_TABLE.get(item.name)
            if item_data is None:
                continue
            trap_id = SIDE_TABLE_CODES.get(item_data.ap_id)
            if trap_id is not None:
                trap_table[loc_data.loc_index] = trap_id
        return trap_table

    def _build_key_assignments(self) -> List[int]:
        """Return a 100-element list of in-game item IDs for the LevelKeyPool table.

        Index: (owlevel - 1) * 4 + color_index  (matches KEY_TABLE_OFFSET layout)

        Vanilla: identity mapping (each key location gives its own key).
        Simple/Full keysanity:
          - Own WL3 key item   → ROM key ID (0x80 + pool_index); ROM sets key inventory.
          - Own WL3 treasure   → ROM treasure ID; ROM skips key inventory (bit-7 check).
          - Foreign/empty      → Red Gem placeholder (0x4E); ROM skips, AP client delivers.
        """
        if self.options.key_shuffle == KeyShuffle.option_vanilla:
            # Even in vanilla mode traps can be plando'd at key locations —
            # detect those and swap the vanilla key ID for a disguise
            # treasure so the pickup popup doesn't render as a normal key.
            key_table = [0x80 + i for i in range(100)]
            for loc_name, loc_data in KEY_LOCATION_TABLE.items():
                location = self.multiworld.get_location(loc_name, self.player)
                item = location.item
                if item is None or item.player != self.player:
                    continue
                item_data = ITEM_TABLE.get(item.name)
                if item_data is None:
                    continue
                idx = (loc_data.owlevel - 1) * 4 + loc_data.color_index
                if item_data.ap_id in TRAP_AP_IDS_SET:
                    key_table[idx] = self.random.choice(TRAP_DISGUISE_POOL)
                elif item.name in SIDE_GRANTED_ITEMS:
                    # plando'd door key or compass: its icon; TrapKeyTable grants it
                    key_table[idx] = item_data.tier_ids[0]
            return key_table

        key_table = [0] * 100
        for loc_name, loc_data in KEY_LOCATION_TABLE.items():
            location = self.multiworld.get_location(loc_name, self.player)
            item = location.item
            idx = (loc_data.owlevel - 1) * 4 + loc_data.color_index

            if item is None or item.player != self.player:
                # Foreign item — AP client delivers it; give ROM a safe no-op gem
                if item is not None:
                    cls = item.classification
                    if cls in (ItemClassification.progression,
                               ItemClassification.progression_skip_balancing):
                        key_table[idx] = 0x4E  # Red Gem
                    elif cls == ItemClassification.useful:
                        key_table[idx] = 0x50  # Blue Gem
                    else:
                        key_table[idx] = 0x4F  # Green Gem
                else:
                    key_table[idx] = 0x4F
                continue

            if item.name in KEY_ITEM_TABLE:
                key_item_data = KEY_ITEM_TABLE[item.name]
                key_table[idx] = 0x80 + (key_item_data.owlevel - 1) * 4 + key_item_data.color_index
            elif item.name in KEYRING_ITEM_TABLE:
                # Keyring at a key location → show 4-keys portrait (TREASURE_KEYRING $66)
                key_table[idx] = 0x66
            elif item.name in TRANSFORM_UNLOCK_ITEMS:
                # Form at a key location → use the sacrificed treasure's icon.
                # tier_ids are (byte_idx, bit_idx), NOT a treasure ID, so we
                # must never write tier_ids[0] for Forms.
                key_table[idx] = FORM_DISPLAY_TREASURE[item.name]
            else:
                item_data = ITEM_TABLE.get(item.name)
                if item_data is None:
                    key_table[idx] = 0x4F
                elif item_data.ap_id in TRAP_AP_IDS_SET:
                    # Trap at a key location — random treasure ID as visual
                    # disguise (tier_ids[0] is the TRAP_* constant, not a
                    # treasure ID). ROM dispatches the trap via TrapKeyTable.
                    key_table[idx] = self.random.choice(TRAP_DISGUISE_POOL)
                else:
                    # Own treasure at key location — ROM safely skips inventory update
                    key_table[idx] = item_data.tier_ids[0]

        return key_table

    def _build_coin_assignments(self) -> "tuple[List[int], List[int]]":
        """Return (LevelCoinItems, CoinPaletteOverrides), each 200 bytes.

        Index: (owlevel - 1) * 8 + coin_index  (matches LEVEL_COIN_ITEMS_OFFSET layout)

        LevelCoinItems byte:
          - $FF                       → no portrait, show plain spinning-coin sprite
          - $00-$7F (treasure ID)     → load that treasure's portrait (16x16, 4 tiles)
          - $65 (TREASURE_DUMMY)      → key portrait (used when item is a key)
          - $66 (TREASURE_KEYRING)    → keyring portrait
        CoinPaletteOverrides byte:
          - $FF                → use the displayed treasure's default palette
          - 4-9 (OBPAL constant) → force this palette
        Coins are filler-by-design: the ROM does NOT grant the item directly on
        pickup (the AP client does). These tables are purely for visual portrait.
        """
        from .locations import COIN_LOCATION_TABLE
        from .items import COMBINED_ITEMS, KEY_ITEM_TABLE, KEYRING_ITEM_TABLE
        OBPAL_TREASURE_YELLOW = 4

        coin_items = bytearray([0xFF] * 200)
        coin_pals  = bytearray([0xFF] * 200)

        # Bigcoinsanity off — no items at coin locations, leave defaults ($FF).
        # All coins render as plain spinning sprites, no portraits.
        if not self.options.bigcoinsanity:
            return list(coin_items), list(coin_pals)

        for loc_name, loc_data in COIN_LOCATION_TABLE.items():
            idx = loc_data.loc_index
            location = self.multiworld.get_location(loc_name, self.player)
            item = location.item
            if item is None or item.player != self.player:
                # Foreign / empty — show generic gem so the player still sees a
                # portrait indicating "you're sending this to someone."
                if item is not None:
                    cls = item.classification
                    if cls in (ItemClassification.progression,
                               ItemClassification.progression_skip_balancing):
                        coin_items[idx] = 0x4E  # Red Gem
                    elif cls == ItemClassification.useful:
                        coin_items[idx] = 0x50  # Blue Gem
                    else:
                        coin_items[idx] = 0x4F  # Green Gem
                continue

            # Own item — pick a display treasure ID.
            if item.name in KEY_ITEM_TABLE:
                # Key item at a coin → write the AP-encoded key id
                # ($80 | (owlevel-1)*4 + color). The ROM uses this for two
                # things: GrantCoinItem checks bit 7 and dispatches to
                # wKeyInventory (offline grant), and LoadCoinTreasureTiles
                # remaps bit-7-set ids to TREASURE_DUMMY for the portrait,
                # so the visual stays the key icon. CoinPaletteOverrides
                # gives it the right color.
                key_data = KEY_ITEM_TABLE[item.name]
                coin_items[idx] = 0x80 | ((key_data.owlevel - 1) * 4 + key_data.color_index)
                coin_pals[idx] = KEY_COLOR_PALS[key_data.color_index]
            elif item.name in KEYRING_ITEM_TABLE:
                # Keyring → 4-keys icon (yellow palette).
                coin_items[idx] = 0x66
                coin_pals[idx] = OBPAL_TREASURE_YELLOW
            elif item.name in TRANSFORM_UNLOCK_ITEMS:
                # Form unlock → use the sacrificed treasure's icon.
                coin_items[idx] = FORM_DISPLAY_TREASURE[item.name]
            elif item.name in COMBINED_ITEMS:
                # Combined item → COMBINED_ITEM_PAL (matches chest treatment).
                item_data = ITEM_TABLE.get(item.name)
                coin_items[idx] = item_data.tier_ids[0] if item_data else 0x4F
                coin_pals[idx]  = COMBINED_ITEM_PAL
            else:
                item_data = ITEM_TABLE.get(item.name)
                if item_data is None:
                    coin_items[idx] = 0x4F
                elif item_data.ap_id in TRAP_AP_IDS_SET:
                    # Trap → random treasure-ID disguise (same as chests/keys).
                    coin_items[idx] = self.random.choice(TRAP_DISGUISE_POOL)
                else:
                    coin_items[idx] = item_data.tier_ids[0]
                    # Coin bundle → force denomination palette so the sprite
                    # renders in yellow/red/green/silver regardless of the
                    # coin slot's default palette.
                    from .rom import COIN_BUNDLE_PALS
                    if item.name in COIN_BUNDLE_PALS:
                        coin_pals[idx] = COIN_BUNDLE_PALS[item.name]

        return list(coin_items), list(coin_pals)

    def _build_coin_block_assignments(self) -> "tuple[List[int], List[int]]":
        """Return (LevelColourCoinBlockItems, ColourCoinBlockPaletteOverrides),
        each 200 bytes. Index: (owlevel - 1) * 8 + block_index (matches
        COIN_BLOCK_LOCATION_TABLE's loc_index / LEVEL_COLOUR_COIN_BLOCK_ITEMS_OFFSET
        layout). Same encoding and logic as _build_coin_assignments — see that
        docstring — just over the 44 coin-block locations instead of the 200
        musical-coin locations, and a separate table/space so coin-block
        slots never collide with musical-coin slots.

        GrantColourCoinBlockItem reads LevelColourCoinBlockItems (plus
        TrapColourCoinBlockTable) to grant the AP-placed item locally on
        block pickup, alongside the vanilla +10 coins and the AP location
        check (unlike coins, which are visual-portrait-only — see that
        docstring). ColourCoinBlockPaletteOverrides is reserved for the
        portrait system once that lands; not yet read by the ROM.
        """
        from .locations import COIN_BLOCK_LOCATION_TABLE

        block_items = bytearray([0xFF] * 200)
        block_pals  = bytearray([0xFF] * 200)

        if not self.options.coin_blocksanity:
            return list(block_items), list(block_pals)

        for loc_name, loc_data in COIN_BLOCK_LOCATION_TABLE.items():
            idx = loc_data.loc_index
            item = self.multiworld.get_location(loc_name, self.player).item
            block_items[idx], block_pals[idx] = self._side_item_display(item)

        return list(block_items), list(block_pals)

    def _side_item_display(self, item) -> "tuple[int, int]":
        """(item id, OBPAL override) for a coin-block or door-sign slot, in
        the LevelCoinItems encoding GrantCoinLikeItem reads ($FF = nothing,
        bit 7 = key item, $66 = keyring, else treasure id). Foreign items
        show a gem by classification so the player still sees that
        something is being sent; traps get a random treasure disguise (the
        side table is what actually queues them)."""
        from .items import COMBINED_ITEMS, KEY_ITEM_TABLE, KEYRING_ITEM_TABLE
        OBPAL_TREASURE_YELLOW = 4
        if item is None:
            return 0xFF, 0xFF
        if item.player != self.player:
            cls = item.classification
            if cls in (ItemClassification.progression,
                       ItemClassification.progression_skip_balancing):
                return 0x4E, 0xFF  # Red Gem
            if cls == ItemClassification.useful:
                return 0x50, 0xFF  # Blue Gem
            return 0x4F, 0xFF      # Green Gem
        if item.name in KEY_ITEM_TABLE:
            key_data = KEY_ITEM_TABLE[item.name]
            return (0x80 | ((key_data.owlevel - 1) * 4 + key_data.color_index),
                    KEY_COLOR_PALS[key_data.color_index])
        if item.name in KEYRING_ITEM_TABLE:
            # Keyring → 4-keys icon. Which level's keys it gives is in the
            # slot kind's own keyring-targets table (rom.py).
            return 0x66, OBPAL_TREASURE_YELLOW
        if item.name in TRANSFORM_UNLOCK_ITEMS:
            return FORM_DISPLAY_TREASURE[item.name], 0xFF
        item_data = ITEM_TABLE.get(item.name)
        if item.name in COMBINED_ITEMS:
            return (item_data.tier_ids[0] if item_data else 0x4F), COMBINED_ITEM_PAL
        if item_data is None:
            return 0x4F, 0xFF
        if item_data.ap_id in TRAP_AP_IDS_SET:
            return self.random.choice(TRAP_DISGUISE_POOL), 0xFF
        from .rom import COIN_BUNDLE_PALS
        return item_data.tier_ids[0], COIN_BUNDLE_PALS.get(item.name, 0xFF)

    def _build_sign_messages(self) -> bytes:
        """SignMessages: per door index, SIGN_MSG_LINES lines of
        SIGN_MSG_COLS SignFont glyphs — "I'VE LEFT YOUR <item> FOR YOU." (or
        "<player>'S <item>") word-wrapped. The box shows 3 at a time and
        scrolls with A; it adds "-OLD MAN" itself (door_art.asm)."""
        lines_per, cols = 6, 16
        space = 0x24
        glyphs = {ch: i for i, ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")}
        glyphs.update({" ": 0x24, "-": 0x25, "&": 0x26, "'": 0x27, ".": 0x28,
                       ",": 0x29, "!": 0x2A, "?": 0x2B})

        def wrap(text: str, widths: "List[int]") -> "List[str]":
            def width() -> int:  # of the line being filled (extras get cut below)
                return widths[min(len(lines), len(widths) - 1)]

            lines, line = [], ""
            for word in text.split():
                while len(word) > width():  # hard-split words longer than a line
                    if line:
                        lines.append(line)
                        line = ""
                    lines.append(word[:width()])
                    word = word[len(lines[-1]):]
                if not line:
                    line = word
                elif len(line) + 1 + len(word) <= width():
                    line += " " + word
                else:
                    lines.append(line)
                    line = word
            if line:
                lines.append(line)
            if len(lines) > len(widths):
                lines = lines[:len(widths)]
                lines[-1] = lines[-1][:widths[-1] - 3].rstrip() + "..."
            return lines

        data = bytearray([space] * (MAX_LOCKED_DOORS * lines_per * cols))
        for loc_name, loc_data in (DOOR_SIGN_LOCATION_TABLE.items() if self.options.locked_doors else ()):
            item = self.multiworld.get_location(loc_name, self.player).item
            if item is None:
                continue
            if item.player == self.player:
                owner = "YOUR"
            else:
                owner = f"{self.multiworld.player_name[item.player]}'S"
            text = wrap(f"I'VE LEFT {owner} {item.name} FOR YOU.".upper(), [cols] * lines_per)
            base = loc_data.door_index * lines_per * cols
            for row, line in enumerate(text):
                for col, ch in enumerate(line[:cols]):
                    data[base + row * cols + col] = glyphs.get(ch, space)
        return bytes(data)

    def _build_sign_assignments(self) -> "tuple[List[int], List[int]]":
        """Return (SignItems, TrapSignTable), MAX_LOCKED_DOORS bytes each,
        indexed by door index. GrantSignItem reads them when a door's
        signpost is read (BlockFunc_ReadSign)."""
        from .items import SIDE_TABLE_CODES
        sign_items = [0xFF] * MAX_LOCKED_DOORS
        trap_table = [0] * MAX_LOCKED_DOORS
        for loc_name, loc_data in (DOOR_SIGN_LOCATION_TABLE.items() if self.options.locked_doors else ()):
            item = self.multiworld.get_location(loc_name, self.player).item
            sign_items[loc_data.door_index] = self._side_item_display(item)[0]
            if item is not None and item.player == self.player:
                item_data = ITEM_TABLE.get(item.name)
                if item_data is not None:
                    trap_table[loc_data.door_index] = SIDE_TABLE_CODES.get(item_data.ap_id, 0)
        return sign_items, trap_table

    def _build_trap_coin_block_table(self) -> List[int]:
        """Like _build_trap_coin_table but for coin-block locations (coin
        blocksanity). GrantColourCoinBlockItem reads ROM
        TrapColourCoinBlockTable[(owlevel-1)*8 + block_idx]; non-zero entries
        queue the trap and skip the regular item grant (the vanilla +10
        coins and the AP location check still fire either way).
        """
        from .items import SIDE_TABLE_CODES
        trap_table = [0] * 200
        if not self.options.coin_blocksanity:
            return trap_table
        from .locations import COIN_BLOCK_LOCATION_TABLE
        for loc_name, loc_data in COIN_BLOCK_LOCATION_TABLE.items():
            location = self.multiworld.get_location(loc_name, self.player)
            item = location.item
            if item is None or item.player != self.player:
                continue
            item_data = ITEM_TABLE.get(item.name)
            if item_data is None:
                continue
            trap_id = SIDE_TABLE_CODES.get(item_data.ap_id)
            if trap_id is not None:
                trap_table[loc_data.loc_index] = trap_id
        return trap_table

    def _build_boss_item_assignments(self) -> "tuple[List[int], List[int], List[int]]":
        """Return (LevelBossItems, BossKeyringTargets, TrapBossTable), each 10 bytes.

        Index: boss_index (0-9) — matches SetBossDefeatedBit ordering.

        Encoding is identical to LevelCoinItems / LevelKeyPool (so GrantBossItem
        can dispatch through the same three-way switch as GrantCoinItem):
          - $FF                       → no offline grant (foreign / boss_defeats
                                        disabled). AP client will still deliver
                                        via the boss-defeat check if online.
          - $00-$65 (treasure ID)     → GrantTreasureByID; also handles gems
                                        ($4E-$54) as no-op placeholders.
          - $66 (TREASURE_KEYRING)    → BossKeyringTargets[idx] holds target
                                        owlevel; grant all 4 keys.
          - bit 7 set                 → key item, decoded to wKeyInventory bit.
          - trap                      → LevelBossItems holds a gem disguise;
                                        TrapBossTable[idx] holds the trap id
                                        (1-5). GrantBossItem checks trap FIRST.

        Bosses are progression-adjacent (they're on the intended goal path), so
        placing traps here is possible but rare. Foreign items get a gem
        disguise so the local "you sent X" popup still fires cleanly.
        """
        from .items import COMBINED_ITEMS, KEY_ITEM_TABLE, KEYRING_ITEM_TABLE, TRAP_AP_IDS, SIDE_TABLE_CODES

        boss_items    = bytearray([0xFF] * 10)
        keyring_tgts  = bytearray([0xFF] * 10)
        trap_table    = bytearray([0x00] * 10)

        # Option OFF — leave all defaults so no offline grant fires. The
        # client also skips boss-defeat polling when this option is off.
        if not self.options.boss_defeats:
            return list(boss_items), list(keyring_tgts), list(trap_table)

        for loc_name, loc_data in BOSS_DEFEAT_LOCATION_TABLE.items():
            idx = loc_data.boss_index
            location = self.multiworld.get_location(loc_name, self.player)
            item = location.item
            if item is None or item.player != self.player:
                # Foreign — pick a gem disguise so ShowTreasureMsg still fires
                # locally (indicating "you sent this to someone") without
                # trying to grant a real treasure. GrantTreasureByID skips
                # $4E-$54 via its .chk_gem branch.
                if item is not None:
                    cls = item.classification
                    if cls in (ItemClassification.progression,
                               ItemClassification.progression_skip_balancing):
                        boss_items[idx] = 0x4E  # Red Gem
                    elif cls == ItemClassification.useful:
                        boss_items[idx] = 0x50  # Blue Gem
                    else:
                        boss_items[idx] = 0x4F  # Green Gem
                continue

            # Own item.
            if item.name in KEY_ITEM_TABLE:
                key_data = KEY_ITEM_TABLE[item.name]
                boss_items[idx] = 0x80 | ((key_data.owlevel - 1) * 4 + key_data.color_index)
            elif item.name in KEYRING_ITEM_TABLE:
                boss_items[idx] = 0x66
                keyring_tgts[idx] = KEYRING_ITEM_TABLE[item.name].owlevel
            elif item.name in TRANSFORM_UNLOCK_ITEMS:
                boss_items[idx] = FORM_DISPLAY_TREASURE[item.name]
            elif item.name in COMBINED_ITEMS:
                item_data = ITEM_TABLE.get(item.name)
                boss_items[idx] = item_data.tier_ids[0] if item_data else 0x4F
            else:
                item_data = ITEM_TABLE.get(item.name)
                if item_data is None:
                    boss_items[idx] = 0x4F
                elif item_data.ap_id in TRAP_AP_IDS_SET:
                    boss_items[idx] = self.random.choice(TRAP_DISGUISE_POOL)
                    trap_table[idx] = TRAP_AP_IDS[item_data.ap_id]
                else:
                    boss_items[idx] = item_data.tier_ids[0]
                    # door keys: placeholder above + code in TrapBossTable
                    trap_table[idx] = SIDE_TABLE_CODES.get(item_data.ap_id, 0)

        return list(boss_items), list(keyring_tgts), list(trap_table)

    # ------------------------------------------------------------------
    # Slot data
    # ------------------------------------------------------------------

    # Options set_rules / create_regions read: the debug tools' Logic page
    # rebuilds this seed's rules from them (slot_data "logic", and logic.json
    # in the patch for the offline tool).
    LOGIC_OPTION_NAMES = ("combined_items", "difficulty", "minor_glitches", "enemizer", "key_shuffle",
                          "bigcoinsanity", "coin_blocksanity", "boss_defeats", "shopsanity", "locked_doors",
                          "victory_condition", "bosses_required", "music_boxes_required")

    def logic_settings(self) -> Dict[str, Any]:
        return {
            "options": {name: int(getattr(self.options, name).value) for name in self.LOGIC_OPTION_NAMES},
            "entrance_map": list(getattr(self, "entrance_map", range(26))),
            "keyringed_level_names": sorted(getattr(self, "keyringed_level_names", set())),
        }

    def fill_slot_data(self) -> Dict[str, Any]:
        from BaseClasses import ItemClassification
        from .items import ITEM_TABLE, KEY_ITEM_TABLE, KEYRING_ITEM_TABLE

        loc_items = {}
        all_locs = {**LOCATION_TABLE, **KEY_LOCATION_TABLE}
        # When coinsanity is on, the 200 big-coin locations also need to
        # appear in loc_items so the client can fire "SENT X TO Player"
        # messages when those coins are collected. Without this, picking
        # up a big coin whose location holds another player's item
        # silently skips _show_sent_msg.
        if self.options.bigcoinsanity:
            all_locs = {**all_locs, **COIN_LOCATION_TABLE}
        if self.options.boss_defeats:
            all_locs = {**all_locs, **BOSS_DEFEAT_LOCATION_TABLE}
        if self.options.shopsanity:
            all_locs = {**all_locs, **SHOP_LOCATION_TABLE}
        if self.options.coin_blocksanity:
            all_locs = {**all_locs, **COIN_BLOCK_LOCATION_TABLE}
        if self.options.locked_doors:
            all_locs = {**all_locs, **DOOR_SIGN_LOCATION_TABLE}
        for loc_name, loc_data in all_locs.items():
            loc = self.multiworld.get_location(loc_name, self.player)
            if loc.item is not None:
                loc_items[str(loc_data.ap_id)] = {
                    "item": loc.item.name,
                    "player": loc.item.player,
                    "ap_id": loc.item.code,  # offline-grant lookup (shopsanity)
                }

        # Names of every item the apworld classifies as progression — the
        # client uses this to filter candidates for golf_par_hints == progression.
        # Includes regular treasures, keys/keyrings, and progressive items.
        progression_names: list = []
        for name, data in ITEM_TABLE.items():
            if data.classification == ItemClassification.progression:
                progression_names.append(name)
        for name, data in KEY_ITEM_TABLE.items():
            cls = getattr(data, "classification", ItemClassification.progression)
            if cls == ItemClassification.progression:
                progression_names.append(name)
        for name, data in KEYRING_ITEM_TABLE.items():
            cls = getattr(data, "classification", ItemClassification.progression)
            if cls == ItemClassification.progression:
                progression_names.append(name)

        return {
            # This slot's ROM token (generate_basic): the client refuses a
            # ROM that doesn't carry it (client.py _rom_belongs_to_room).
            "auth":                    base64.b64encode(self.auth).decode("ascii"),
            "death_link":              bool(self.options.death_link),
            "death_mode":              int(self.options.death_mode),
            "combined_items":          int(self.options.combined_items),
            # golf_par_hints is a single combined choice (7 values). Split into
            # legacy (category, frequency) pair so the client's dispatch code
            # keeps working unchanged.
            "golf_par_hints":          golf_par_hints_split(int(self.options.golf_par_hints))[0],
            "golf_par_hint_frequency": golf_par_hints_split(int(self.options.golf_par_hints))[1],
            "in_game_messages":        int(self.options.in_game_messages),
            "map_tracking":            int(self.options.map_tracking),
            "boss_defeats":            bool(self.options.boss_defeats),
            "coin_blocksanity":        bool(self.options.coin_blocksanity),
            "door_signs":              bool(self.options.locked_doors),  # client watches wDoorSignFlags
            "shopsanity":              bool(self.options.shopsanity),
            "shop_price_tier":         int(self.options.shop_price_tier),
            "shop_prices":             list(self.shop_prices),
            "progression_item_names":  progression_names,
            "loc_items":               loc_items,
            "logic":                   self.logic_settings(),
        }
