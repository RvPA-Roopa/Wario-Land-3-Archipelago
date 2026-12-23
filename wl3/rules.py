"""
Access rules for Wario Land 3.

Level unlock table:
  Axe                              → N2, N3
  Blue Music Box                   → N4, N5
  Garlic                           → N6
  Blue Tablet + Green Tablet       → W1
  Top Half of Scroll + Bottom Half → W2
  Jar                              → W3, W4
  Red Music Box                    → W5
  Tusk Blue+Red + Green Flower     → W6, E4
  Gear 1 + Gear 2                  → S1
  Yellow Music Box                 → S2
  Skull Ring Red + Blue            → S3
  Trident + Yellow Book            → S4
  Green Music Box                  → S5
  Sky Key                          → S6
  Ornamental Fan                   → E1
  Blue Book + Magic Wand           → E2
  Lantern + Magical Flame          → E3
  Warp Compact                     → E5
  Treasure Map                     → E6
  Torch                            → E7
"""

from typing import TYPE_CHECKING, List

from BaseClasses import CollectionState, LocationProgressType

from .locations import BOSS_DEFEAT_LOCATION_TABLE, COIN_LOCATION_TABLE, COLOR_NAMES, KEY_LOCATION_TABLE, LOCATION_TABLE
from .options import (KeyShuffle, DifficultyOptions, MinorGlitches)

if TYPE_CHECKING:
    from . import WL3World

MUSIC_BOXES = [
    "Yellow Music Box",
    "Blue Music Box",
    "Green Music Box",
    "Red Music Box",
    "Gold Music Box",
]

# ---------------------------------------------------------------------------
# Helper predicates
# ---------------------------------------------------------------------------

def has(item: str, state: CollectionState, player: int) -> bool:
    return state.has(item, player)


def has_all(items: List[str], state: CollectionState, player: int) -> bool:
    return all(state.has(i, player) for i in items)


def has_overalls_1(state, player): return state.count("Progressive Overalls", player) >= 1
def has_overalls_2(state, player): return state.count("Progressive Overalls", player) >= 2
def has_grab_1(state, player):     return state.count("Progressive Grab", player) >= 1
def has_grab_2(state, player):     return state.count("Progressive Grab", player) >= 2
def has_flippers_1(state, player): return state.count("Progressive Flippers", player) >= 1
def has_flippers_2(state, player): return state.count("Progressive Flippers", player) >= 2
def has_vampire_1(state, player): return state.count("Progressive Vampire", player) >= 1
def has_vampire_2(state, player): return state.count("Progressive Vampire", player) >= 2


# ---------------------------------------------------------------------------
# Level unlock predicates
# ---------------------------------------------------------------------------

def unlock_n2_n3(state, player):  return has("Axe", state, player)
def unlock_n4_n5(state, player):  return has("Blue Music Box", state, player)
def unlock_n6(state, player):     return has("Garlic", state, player)
def unlock_w1(state, player):     return has("Blue Tablet", state, player) and has("Green Tablet", state, player)
def unlock_w1c(state, player):    return has("Tablets", state, player)
def unlock_w2(state, player):     return has("Top Half of Scroll", state, player) and has("Bottom Half of Scroll", state, player)
def unlock_w2c(state, player):    return has("Scroll", state, player)
def unlock_w3_w4(state, player):  return has("Jar", state, player)
def unlock_w5(state, player):     return has("Red Music Box", state, player)
def unlock_w6_e4(state, player):  return has("Tusk Blue", state, player) and has("Tusk Red", state, player) and has("Green Flower", state, player)
def unlock_w6_e4c(state, player): return has("Tusk Set", state, player)
def unlock_s1(state, player):     return has("Gear 1", state, player) and has("Gear 2", state, player)
def unlock_s1c(state, player):    return has("Gears", state, player)
def unlock_s2(state, player):     return has("Yellow Music Box", state, player)
def unlock_s3(state, player):     return has("Skull Ring Red", state, player) and has("Skull Ring Blue", state, player)
def unlock_s3c(state, player):    return has("Skull Ring", state, player)
def unlock_s4(state, player):     return has("Trident", state, player) and has("Yellow Book", state, player)
def unlock_s4c(state, player):    return has("Trident & Yellow Book", state, player)
def unlock_s5(state, player):     return has("Green Music Box", state, player)
def unlock_s6(state, player):     return has("Sky Key", state, player)
def unlock_e1(state, player):     return has("Ornamental Fan", state, player)
def unlock_e2(state, player):     return has("Blue Book", state, player) and has("Magic Wand", state, player)
def unlock_e2c(state, player):    return has("Blue Book & Magic Wand", state, player)
def unlock_e3(state, player):     return has("Lantern", state, player) and has("Magical Flame", state, player)
def unlock_e3c(state, player):    return has("Lantern & Magical Flame", state, player)
def unlock_e5(state, player):     return has("Warp Compact", state, player)
def unlock_e6(state, player):     return has("Treasure Map", state, player)
def unlock_e7(state, player):     return has("Torch", state, player)


# Map level name → level unlock predicate (None = always accessible)
LEVEL_RULES: dict = {
    "Out of the Woods":       None,
    "The Peaceful Village":   unlock_n2_n3,
    "The Vast Plain":         unlock_n2_n3,
    "Bank of the Wild River": unlock_n4_n5,
    "The Tidal Coast":        unlock_n4_n5,
    "Sea Turtle Rocks":       unlock_n6,
    "Desert Ruins":           unlock_w1,
    "The Volcano's Base":     unlock_w2,
    "The Pool of Rain":       unlock_w3_w4,
    "A Town in Chaos":        unlock_w3_w4,
    "Beneath the Waves":      unlock_w5,
    "The West Crater":        unlock_w6_e4,
    "The Grasslands":         unlock_s1,
    "The Big Bridge":         unlock_s2,
    "Tower of Revival":       unlock_s3,
    "The Steep Canyon":       unlock_s4,
    "Cave of Flames":         unlock_s5,
    "Above the Clouds":       unlock_s6,
    "The Stagnant Swamp":     unlock_e1,
    "The Frigid Sea":         unlock_e2,
    "Castle of Illusions":    unlock_e3,
    "The Colossal Hole":      unlock_w6_e4,
    "The Warped Void":        unlock_e5,
    "The East Crater":        unlock_e6,
    "Forest of Fear":         unlock_e7,
}

# ---------------------------------------------------------------------------
# Per-chest access rules (additional requirements beyond the level unlock)
# Each entry: [grey_rule, red_rule, green_rule, blue_rule]
# None = no additional requirement for that chest color
# ---------------------------------------------------------------------------

def _c(*fns):
    def rule(s, p):
        return all(f(s, p) for f in fns)
    return rule

def _o(*fns):
    def rule(s, p):
        return any(f(s, p) for f in fns)
    return rule

def _has(item):
    return lambda s, p: has(item, s, p)

def add_rule(location_dict, rule_id, *fns) -> None:
    new = _o(*fns)
    if isinstance(location_dict, list):
        existing = location_dict[rule_id]
    elif isinstance(location_dict, dict):
        existing = location_dict.get(rule_id)
    location_dict[rule_id] = new if existing is None else _c(existing, new)

#Function for places in the rules where we can't use None
def no_requirements(): return _c() #all() of nothing returns true

# In-level change rule helpers
has_storm_pouch  = _o(_has("Storm Pouch"), _c(_has("Pouch"), _has("Eye of the Storm")))
has_chemicals    = _o(_has("Chemicals"), _c(_has("Blue Chemical"), _has("Red Chemical")))
has_glass_eyes   = _o(_has("Glass Eyes"), _c(_has("Left Glass Eye"), _has("Right Glass Eye")))
has_golden_eyes  = _o(_has("Golden Eyes"), _c(_has("Golden Left Eye"), _has("Golden Right Eye")))
has_sun_medallion = _o(_has("Sun Medallion"), _c(_has("Sun Medallion Top"), _has("Sun Medallion Bottom")))
has_key_cards    = _o(_has("Key Cards"), _c(_has("Key Card Red"), _has("Key Card Blue")))

# Player ability rule helpers
can_pound_cracked_blocks = _o(has_overalls_1, _has("Fat Form"), _has("Snowman Form"))
can_pound_solid_blocks = _o(has_overalls_2, _has("Fat Form"))
can_pound_large_solid_blocks = _o(_c(has_overalls_2, _has("Garlic")), _has("Fat Form"))
can_jump_high = _o(_has("Puffy Form"), _has("Bouncy Form"), _has("High Jump Boots"), has_vampire_2)
can_fly = _o(has_vampire_2, _has("Puffy Form"))
can_shake_screen = _o(has_overalls_2, _has("Fat Form"), _has("Snowman Form"))
can_pass_through_fire = _o(has_vampire_1, _has("Zombie Form"), _has("Fire Form"), _has("Fire Drencher"))
can_bounce = _o(has_vampire_2, _has("Bouncy Form"), _has("Puffy Form"))
can_kill_frogs = _o(has_vampire_1, _has("Fire Form"), _has("Fat Form"), _has("Zombie Form"), _has("Ice Skatin' Form"))
can_sink_in_water = _o(_has("Fat Form"), _has("Flat Form"))
can_pass_spikes = _o(_has("Zombie Form"),has_vampire_1,_has("Fire Form"),_has("Snowman Form"),_has("Flat Form"),_has("Ice Skatin' Form"))
can_fall_through_air_currents = _o(has_vampire_1, _has("Flat Form"), _has("Zombie Form"), _has("Fire Form"), _has("Fat Form"), _has("Bouncy Form"), _has("Ice Skatin' Form"), _has("Snowman Form"), _has("Yarn Form"), _has("Invisible Form")) #Literally only used in West Crater Blue Chest Logic but it looks so much nicer to have it spelled out descriptively here
can_break_one_tile_high_blocks = _o(_c(_has("Flat Form"), _has("Spiked Helmet")), _has("Roll Form"))
can_pound_in_one_tile_high_spots = _o(_has("Fat Form"), _has("Snowman Form"))

# Chest and Key Color Constants
GREY = 0
RED = 1
GREEN = 2
BLUE = 3

# Coin Number Constants because I'm tired of off-by-oneing the indexes
COIN_1 = 0
COIN_2 = 1
COIN_3 = 2
COIN_4 = 3
COIN_5 = 4
COIN_6 = 5
COIN_7 = 6
COIN_8 = 7

ITEM_LABELS = [GREY, RED, GREEN, BLUE, COIN_1, COIN_2, COIN_3, COIN_4, COIN_5, COIN_6, COIN_7, COIN_8, "A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O"]

CHEST_RULES: dict = {
    "Out of the Woods": [
        None,                                                                        # grey
        can_pound_cracked_blocks,                                                    # red
        _o(_c(has_storm_pouch, _has("High Jump Boots")), can_fly),                   # green
        _c(_has("Gold Magic"), has_grab_1, has_overalls_1, can_jump_high),           # blue
    ],
    "The Peaceful Village": [
        None,                                                                        # grey
        _o(_has("Flute"), can_jump_high),                                            # red
        _c(_o(_has("Flute"), can_jump_high), 
           _o(can_pound_cracked_blocks, _has("Zombie Form"))),                       # green
        _o(can_pound_large_solid_blocks,
           _c(_o(can_shake_screen,_has("Zombie Form")),_has("Garlic"))),             # blue
    ],
    "The Vast Plain": [
        None,                                                                        # grey
        can_pound_cracked_blocks,                                                    # red
        _o(_has("Magic Seeds"), can_fly),                                            # green
        has_chemicals,                                                               # blue
    ],
    "Bank of the Wild River": [
        None,                                                                        # grey
        _has("Garlic"),                                                              # red
        has_flippers_2,                                                              # green
        _c(_o(_has("Air Pump"), can_fly), _o(has_grab_1, _has("Fire Form"))),        # blue
    ],
    "The Tidal Coast": [
        None,                                                                        # grey
        _c(has_flippers_1, has_grab_1),                                              # red
        _o(_has("Statue"), can_bounce),                                              # green
        _c(_has("Sapling of Growth"), has_flippers_1, _has("Garlic")),               # blue
    ],
    "Sea Turtle Rocks": [
        _c(_has("Spiked Helmet"), has_flippers_1, can_pound_cracked_blocks),         # grey
        _c(_has("Scepter"), has_flippers_1, can_pound_cracked_blocks),               # red
        _o(can_pound_solid_blocks),                                                  # green
        _c(_has("Night Vision Scope"), _o(can_pound_solid_blocks), can_jump_high),   # blue
    ],
    "Desert Ruins": [
        None,                                                                        # grey
        None,                                                                        # red
        _has("Spiked Helmet"),                                                       # green
        _c(_o(can_pound_solid_blocks, _has("Zombie Form")), 
           _o(has_grab_1, can_bounce), has_overalls_1)                               # blue
    ],
    "The Volcano's Base": [
        None,                                                                        # grey
        _o(_has("Truck Wheel"), can_fly),                                            # red
        _o(_c(_has("Flute"), _has("Truck Wheel")), can_fly),                         # green
        _has("Foot of Stone"),                                                       # blue
    ],
    "The Pool of Rain": [
        _o(has_overalls_1, can_bounce),                                              # grey
        _has("Magic Seeds"),                                                         # red
        has_flippers_1,                                                              # green
        _c(_has("Air Pump"), has_flippers_1),                                        # blue
    ],
    "A Town in Chaos": [
        None,                                                                        # grey
        _o(_has("Spiked Helmet"), can_bounce),                                       # red
        _c(_o(has_grab_2, can_kill_frogs), 
           _o(_c(can_shake_screen, _has("High Jump Boots"), has_grab_1),
              _c(_has("Bouncy Form"), has_grab_1), can_fly)),                        # green
        None,                                                                        # blue
    ],
    "Beneath the Waves": [
        has_flippers_1,                                                              # grey
        _c(has_flippers_1, _o(_has("High Jump Boots"), can_fly)),                    # red
        _c(has_flippers_1, _o(has_grab_1, _has("Yarn Form"), _has("Roll Form")), 
           _o(_has("High Jump Boots"), can_fly)),                                    # green
        _c(has_flippers_1, _o(has_grab_1, _has("Fat Form")), 
           _o(_has("High Jump Boots"), can_fly)),                                    # blue
    ],
    "The West Crater": [
        _o(can_pound_cracked_blocks, _has("Yarn Form")),                             # grey
        _o(_c(has_overalls_2, _has("Garlic")), _has("Fat Form")),                    # red
        _o(_c(_has("Fire Drencher"), can_jump_high),can_fly),                        # green
        _has("Rust Spray"),                                                          # blue
    ],
    "The Grasslands": [
        _o(has_overalls_1, can_fly),                                                 # grey
        _c(_has("Magic Seeds"), _o(can_pound_cracked_blocks, _has("Zombie Form"))),  # red
        _c(_o(_has("Flute"), _has("Puffy Form")), has_flippers_1),                   # green
        can_jump_high,                                                               # blue
    ],
    "The Big Bridge": [
        None,                                                                        # grey
        _c(has_flippers_1, _o(can_pound_cracked_blocks, _has("Zombie Form"))),       # red
        has_grab_1,                                                                  # green
        _c(_has("Scepter"), has_flippers_1, _o(_c(_has("Garlic"), _has("Spiked Helmet")),
                                               _has("Puffy Form"))),                 # blue
    ],
    "Tower of Revival": [
        None,                                                                        # grey
        has_glass_eyes,                                                              # red
        _o(_has("Statue"),can_fly),                                                  # green
        _c(_c(has_golden_eyes, _o(_has("Statue"),can_fly)), 
           _o(_c(_has("Garlic"), has_grab_2, _has("Spiked Helmet"), _has("High Jump Boots")),
              _c(_has("Yarn Form"), can_jump_high))),                                # blue
    ],
    "The Steep Canyon": [
        None,                                                                        # grey
        _has("Foot of Stone"),                                                       # red
        _c(_has("Foot of Stone"), has_flippers_2, _o(can_shake_screen, can_fly)),    # green
        _c(_has("Rust Spray"), 
           _o(can_pound_cracked_blocks, _has("Zombie Form"), _has("Roll Form"))),    # blue
    ],
    "Cave of Flames": [
        None,                                                                        # grey
        _o(can_bounce, _c(_has("High Jump Boots"), _o(_c(has_grab_1, can_shake_screen),
                                                      _has("Fat Form")))),           # red
        _has("Explosive Plunger Box"),                                               # green
        _c(_has("Rust Spray"), can_pound_cracked_blocks, 
           _o(_c(has_grab_1, _has("High Jump Boots")), can_bounce)),                 # blue
    ],
    "Above the Clouds": [
        None,                                                                        # grey
        _o(_c(_has("High Jump Boots"), _o(_c(has_grab_1, _has("Spiked Helmet")), 
                                          _has("Roll Form"))), can_bounce),          # red
        _c(_has("Scissors"), can_jump_high),                                         # green
        _c(_has("Scissors"), _has("Full Moon Gong"), can_jump_high,
           _o(_c(_has("High Jump Boots"), has_overalls_2, has_grab_1), _has("Roll Form"))),# blue
    ],
    "The Stagnant Swamp": [
        None,                                                                        # grey
        _c(_has("Foot of Stone"), _o(has_overalls_1, has_vampire_2, 
                                     _c(has_flippers_2, _has("High Jump Boots")))),  # red
        _c(_has("Foot of Stone"), can_jump_high),                                    # green
        _o(_has("Explosive Plunger Box"), can_fly),                                  # blue
    ],
    "The Frigid Sea": [
        None,                                                                        # grey
        _o(has_grab_1, can_fly),                                                     # red
        _c(_has("Scepter"), has_flippers_1),                                         # green
        _o(has_sun_medallion, has_flippers_2),                                       # blue
    ],
    "Castle of Illusions": [
        can_pound_cracked_blocks,                                                    # grey
        _o(has_grab_1, can_fly),                                                     # red
        _o(has_grab_1, can_fly),                                                     # green
        _o(has_grab_1, can_fly),                                                     # blue
    ],
    "The Colossal Hole": [
        None,                                                                        # grey
        _has("Garlic"),                                                              # red
        _o(has_sun_medallion, can_jump_high),                                        # green
        _c(_has("Explosive Plunger Box"), can_jump_high),                            # blue
    ],
    "The Warped Void": [
        None,                                                                        # grey
        _has("Warp Removal Apparatus"),                                              # red
        _c(_has("Warp Removal Apparatus"), _o(has_grab_1, can_fly)),                 # green
        _o(_c(has_key_cards, has_grab_1),
           _c(_has("Warp Removal Apparatus"), can_fly)),                             # blue
    ],
    "The East Crater": [
        _o(has_grab_1, _has("Zombie Form")),                                         # grey
        _c(can_pass_through_fire, 
           _o(_c(has_grab_1, _o(can_pound_cracked_blocks,_has("Roll Form"))), 
              _has("Fire Form")), _o(_has("Zombie Form"), has_grab_1)),              # red
        _c(_o(_has("Jackhammer"), can_fly), has_grab_1),                             # green
        _c(_has("Pick Axe"), has_grab_1, can_jump_high),                             # blue
    ],
    "Forest of Fear": [
        None,                                                                        # grey
        _c(_has("Mystery Handle"), _o(has_grab_2, can_bounce)),                      # red
        _c(_has("Mystery Handle"), has_grab_1),                                      # green
        _o(_has("Demon's Blood"), _has("Zombie Form")),                              # blue
    ],
}


# ---------------------------------------------------------------------------
# Per-key access rules (additional requirements beyond the level unlock)
# Each entry: [grey_rule, red_rule, green_rule, blue_rule]
# ---------------------------------------------------------------------------

KEY_RULES: dict = {
    "Out of the Woods": [
        None,                                                                        # grey
        can_pound_cracked_blocks,                                                    # red
        can_jump_high,                                                               # green
        _c(_has("Gold Magic"), can_jump_high),                                       # blue
    ],
    "The Peaceful Village": [
        None,                                                                        # grey
        _o(_has("Flute"), can_jump_high, can_pound_solid_blocks),                    # red
        _o(_has("Flute"), can_jump_high),                                            # green
        _o(can_pound_large_solid_blocks,
           _c(_o(can_shake_screen,_has("Zombie Form")),_has("Garlic"))),             # blue
    ],
    "The Vast Plain": [
        None,                                                                        # grey
        can_pound_cracked_blocks,                                                    # red
        _o(_has("Magic Seeds"), can_fly),                                            # green
        has_chemicals,                                                               # blue
    ],
    "Bank of the Wild River": [
        None,                                                                        # grey
        _has("Garlic"),                                                              # red
        has_flippers_2,                                                              # green
        _o(_has("Air Pump"), can_fly),                                               # blue
    ],
    "The Tidal Coast": [
        None,                                                                        # grey
        _c(has_grab_1, _o(_has("Zombie Form"), has_flippers_2, 
                          _c(has_flippers_1, _has("Spiked Helmet")))),               # red
        _has("Garlic"),                                                              # green
        _c(has_flippers_1, _has("Garlic"), _has("Sapling of Growth")),               # blue
    ],
    "Sea Turtle Rocks": [
        _c(_has("Spiked Helmet"), can_pound_cracked_blocks, has_flippers_1),         # grey
        _c(_has("Scepter"), can_pound_cracked_blocks, has_flippers_1),               # red
        can_pound_solid_blocks,                                                      # green
        _c(can_pound_solid_blocks, _has("Night Vision Scope"), can_jump_high),       # blue
    ],
    "Desert Ruins": [
        None,                                                                        # grey
        None,                                                                        # red
        _c(_has("Spiked Helmet"), can_pound_cracked_blocks),                         # green
        _o(can_pound_solid_blocks, _has("Zombie Form")),                             # blue
    ],
    "The Volcano's Base": [
        None,                                                                        # grey
        _o(_has("Truck Wheel"), has_vampire_2),                                      # red
        _c(_o(_has("Truck Wheel"), can_fly), has_flippers_1),                        # green
        _c(_o(_has("Foot of Stone"), _has("Roll Form")), 
           _o(has_flippers_2, _c(has_flippers_1, _has("Spiked Helmet")))),           # blue
    ],
    "The Pool of Rain": [
        _o(has_overalls_1, can_bounce),                                              # grey
        _has("Magic Seeds"),                                                         # red
        has_flippers_1,                                                              # green
        _c(_has("Air Pump"), has_flippers_1),                                        # blue
    ],
    "A Town in Chaos": [
        None,                                                                        # grey
        None,                                                                        # red
        _c(_o(has_grab_2, can_kill_frogs), 
           _o(_c(can_shake_screen, _has("High Jump Boots")), can_bounce),has_grab_1),# green
        _o(_c(_has("Electric Fan Propeller"), has_grab_1), can_fly),                 # blue
    ],
    "Beneath the Waves": [
        _o(_has("High Jump Boots"), can_fly),                                        # grey
        _c(has_flippers_2, _has("Spiked Helmet"), has_grab_2),                       # red
        _c(has_flippers_1, _has("Sapling of Growth")),                               # green
        _c(has_flippers_1, has_chemicals),                                           # blue
    ],
    "The West Crater": [
        None,                                                                        # grey
        _c(_o(can_pound_cracked_blocks, _has("Yarn Form")), _o(has_grab_1, can_fly)),# red
        _o(_c(_has("Fire Drencher"), can_jump_high), can_fly),                       # green
        _c(_has("Rust Spray"), has_grab_1),                                          # blue
    ],
    "The Grasslands": [
        None,                                                                        # grey
        None,                                                                        # red
        _o(_has("Flute"), _has("Puffy Form")),                                       # green
        _o(can_jump_high),                                                           # blue
    ],
    "The Big Bridge": [
        None,                                                                        # grey
        _c(_o(can_pound_cracked_blocks, _has("Zombie Form")), has_flippers_1),       # red
        _c(has_flippers_1, has_grab_1, 
           _o(can_pound_cracked_blocks, _has("Zombie Form"))),                       # green
        _c(has_flippers_1, _o(_has("Garlic"), can_fly)),                             # blue
    ],
    "Tower of Revival": [
        None,                                                                        # grey
        _c(has_glass_eyes),                                                          # red
        _o(_has("Statue"),can_fly),                                                  # green
        _c(_o(_has("Statue"),can_fly), has_golden_eyes),                             # blue
    ],
    "The Steep Canyon": [
        None,                                                                        # grey
        _has("Foot of Stone"),                                                       # red
        _c(_has("Foot of Stone"), has_flippers_2, _o(can_shake_screen, can_fly)),    # green
        _c(_has("Rust Spray"), 
           _o(can_pound_cracked_blocks, _has("Zombie Form"), _has("Roll Form"))),    # blue
    ],
    "Cave of Flames": [
        _o(has_grab_1, _has("Roll Form")),                                           # grey
        can_jump_high,                                                               # red
        _has("Explosive Plunger Box"),                                               # green
        _c(_has("Rust Spray"), can_pound_cracked_blocks, 
           _o(_c(has_grab_1, _has("High Jump Boots")), can_bounce)),                 # blue
    ],
    "Above the Clouds": [
        None,                                                                        # grey
        _o(_c(_has("High Jump Boots"), has_grab_1, _has("Spiked Helmet")), can_bounce),# red
        _c(_has("Scissors"), can_jump_high),                                         # green
        _o(_c(_has("Scissors"), can_jump_high), can_fly),                            # blue
    ],
    "The Stagnant Swamp": [
        None,                                                                        # grey
        _has("Foot of Stone"),                                                       # red
        _c(_has("Foot of Stone"), _o(_c(has_grab_1, _has("High Jump Boots")), can_bounce)),# green
        _o(_has("Explosive Plunger Box"), can_bounce),                               # blue
    ],
    "The Frigid Sea": [
        None,                                                                        # grey
        _o(has_grab_1, can_fly),                                                     # red
        _c(_has("Scepter"), has_flippers_1),                                         # green
        _o(has_sun_medallion, has_flippers_2),                                       # blue
    ],
    "Castle of Illusions": [
        _o(has_grab_1, can_fly),                                                     # grey
        _o(_c(has_grab_2, _o(can_shake_screen, _has("High Jump Boots"))), can_bounce),# red
        _o(has_grab_2, can_bounce),                                                  # green
        _c(_has("Castle Brick"), can_pound_cracked_blocks, 
           _o(has_grab_1, can_fly)), # blue
    ],
    "The Colossal Hole": [
        None,                                                                        # grey
        _c(_has("Garlic"), _o(has_grab_1, _has("Zombie Form"))),                     # red
        _o(has_sun_medallion, can_jump_high),                                        # green
        _c(_has("Explosive Plunger Box"), can_jump_high),                            # blue
    ],
    "The Warped Void": [
        has_grab_1,                                                                  # grey
        _has("Warp Removal Apparatus"),                                              # red
        _c(_has("Warp Removal Apparatus"), _o(has_grab_1, can_bounce)),              # green
        _o(_c(has_key_cards, has_grab_1), _c(_has("Warp Removal Apparatus"),can_fly)),# blue
    ],
    "The East Crater": [
        _c(_o(has_grab_1, _has("Zombie Form")),
           _o(can_shake_screen, can_fly)),                                           # grey
        _c(_o(can_pass_through_fire), 
           _o(_c(has_grab_1, can_pound_cracked_blocks), 
              _has("Zombie Form"), _has("Roll Form"))),                              # red
        _c(has_grab_1, _o(_has("Jackhammer"), can_fly)),                             # green
        _c(_o(can_jump_high), _has("Pick Axe"), has_grab_1),                         # blue
    ],
    "Forest of Fear": [
        None,                                                                        # grey
        _c(_has("Mystery Handle"), _o(_c(has_grab_2, _has("High Jump Boots")),
                                      can_bounce)),                                  # red
        _c(_has("Mystery Handle"), has_grab_1),                                      # green
        _o(_has("Demon's Blood"), can_pass_spikes),                                  # blue
    ],
}

# ---------------------------------------------------------------------------
# Per-coin access rules (additional requirements beyond the level unlock)
# Coins are 1-8, labeled on maps in the the docs
# ---------------------------------------------------------------------------

COIN_RULES: dict = {
    "Out of the Woods": [
        _o(_c(_has("High Jump Boots"), has_grab_1), _has("Puffy Form")),                #1
        None,                                                                           #2
        _o(can_shake_screen,can_fly),                                                   #3
        _o(has_flippers_2, _c(has_storm_pouch,_has("High Jump Boots")), can_fly),       #4
        can_jump_high,                                                                  #5
        None,                                                                           #6
        can_pound_cracked_blocks,                                                       #7
        _c(_has("Gold Magic"), _o(can_jump_high,_has("Fat Form"),_has("Zombie Form"))), #8
    ],
    "The Peaceful Village": [
        None,                                                                           #1
        _c(can_pound_large_solid_blocks,_has("Spiked Helmet")),                         #2
        None,                                                                           #3
        _c(_o(_has("Flute"),can_jump_high),has_flippers_1,
           _o(_has("Zombie Form"),can_pound_cracked_blocks)),                           #4
        _o(_has("Flute"),can_jump_high),                                                #5
        _c(_o(can_shake_screen,_has("Zombie Form")),_has("Garlic")),                    #6
        _o(can_pound_large_solid_blocks,
           _c(_o(can_shake_screen,_has("Zombie Form")),_has("Garlic"))),                #7
        _o(can_pound_large_solid_blocks,
           _c(_o(can_shake_screen,_has("Zombie Form")),_has("Garlic"))),                #8
    ],
    "The Vast Plain": [
        _o(_has("Magic Seeds"),_has("Puffy Form")),                                     #1
        None,                                                                           #2
        _o(has_chemicals, can_pass_spikes),                                             #3
        can_pound_cracked_blocks,                                                       #4
        _o(has_flippers_1,_has("Zombie Form")),                                         #5
        _o(_has("Magic Seeds"),_c(can_fly,has_chemicals)),                              #6
        has_chemicals,                                                                  #7
        _o(_has("Magic Seeds"),can_fly),                                                #8
    ],
    "Bank of the Wild River": [
        _o(has_flippers_1,can_fly),                                                     #1
        has_flippers_2,                                                                 #2
        has_flippers_2,                                                                 #3
        has_flippers_2,                                                                 #4
        _c(_o(_has("Air Pump"),can_fly),can_jump_high),                                 #5
        None,                                                                           #6
        _c(_has("Garlic"),has_grab_1),                                                  #7
        _o(_has("Air Pump"),can_fly),                                                   #8
    ],
    "The Tidal Coast": [
        None,                                                                           #1
        _o(_has("Garlic"),can_fly,_has("Flat Form")),                                   #2
        None,                                                                           #3
        None,                                                                           #4
        _c(has_grab_1,has_flippers_1),                                                  #5
        _c(_o(has_flippers_2,_c(has_flippers_1,_o(_has("Spiked Helmet"),_has("Zombie Form")))),
           has_grab_1),                                                                 #6
        _c(_has("Sapling of Growth"),_has("Garlic"),has_flippers_1),                    #7
        _c(_has("Sapling of Growth"),_has("Garlic"),has_flippers_1),                    #8
    ],
    "Sea Turtle Rocks": [
        _c(can_pound_cracked_blocks,_has("Spiked Helmet")),                             #1
        _c(can_pound_cracked_blocks,_has("Spiked Helmet")),                             #2
        can_pound_cracked_blocks,                                                       #3
        _c(can_pound_cracked_blocks,_has("Spiked Helmet"),has_flippers_1),              #4
        _c(can_pound_cracked_blocks,_has("Spiked Helmet"),has_flippers_1),              #5
        _c(can_pound_solid_blocks,_has("Night Vision Scope"),can_jump_high),            #6
        can_pound_solid_blocks,                                                         #7
        _c(can_pound_solid_blocks,_has("Night Vision Scope"),can_jump_high),            #8
    ],
    "Desert Ruins": [
        None,                                                                           #1
        _o(can_pound_cracked_blocks,_has("Garlic")),                                    #2
        _c(_o(can_pound_solid_blocks, _has("Zombie Form")),
           _o(has_grab_1, can_bounce), has_overalls_1),                                 #3
        _c(_has("Spiked Helmet"),has_grab_1),                                           #4
        None,                                                                           #5
        can_pound_cracked_blocks,                                                       #6
        _c(can_pound_solid_blocks,has_grab_1),                                          #7
        _o(can_pound_solid_blocks,_has("Zombie Form")),                                 #8
    ],
    "The Volcano's Base": [
        None,                                                                           #1
        None,                                                                           #2
        None,                                                                           #3
        can_pound_cracked_blocks,                                                       #4
        _o(_has("Truck Wheel"),has_vampire_2),                                          #5
        _o(_has("Truck Wheel"),can_fly),                                                #6
        _o(_has("Truck Wheel"),can_fly),                                                #7
        _c(_o(_has("Foot of Stone"),_has("Roll Form")),has_flippers_1),                 #8
    ],
    "The Pool of Rain": [
        _o(_has("Magic Seeds"),_has("Puffy Form")),                                     #1
        has_flippers_1,                                                                 #2
        has_flippers_2,                                                                 #3
        _has("Magic Seeds"),                                                            #4
        has_flippers_1,                                                                 #5
        _c(has_flippers_2,_has("Spiked Helmet")),                                       #6
        _c(has_flippers_2,_has("Spiked Helmet")),                                       #7
        _c(has_flippers_1,_has("Air Pump")),                                            #8
    ],
    "A Town in Chaos": [
        None,                                                                           #1
        has_grab_1,                                                                     #2
        can_pound_solid_blocks,                                                         #3
        _o(_has("Spiked Helmet"),can_jump_high),                                        #4
        _c(_o(has_grab_2, can_kill_frogs), 
           _o(_c(can_shake_screen, _has("High Jump Boots"), has_grab_1),
              _c(_has("Bouncy Form"), has_grab_1), can_fly)),                           #5
        _o(_c(_has("Electric Fan Propeller"), has_grab_1), can_fly),                    #6
        _c(_o(has_grab_2, can_kill_frogs),has_grab_1),                                  #7
        _c(_o(_c(can_shake_screen,_has("High Jump Boots")),_has("Puffy Form"),_has("Bouncy Form")),
           _o(has_grab_2, can_kill_frogs),has_grab_1),                                  #8
    ],
    "Beneath the Waves": [
        _c(_o(can_fly,_has("High Jump Boots")),has_grab_1),                             #1
        has_flippers_1,                                                                 #2
        has_flippers_2,                                                                 #3
        _c(_has("Sapling of Growth"),has_flippers_2),                                   #4
        _c(has_chemicals,has_flippers_1,_o(has_grab_2,can_pass_spikes,can_fly)),        #5
        _c(has_flippers_1,_o(_has("High Jump Boots"),can_bounce)),                      #6
        _c(has_flippers_2,has_grab_2,_has("Spiked Helmet")),                            #7
        _c(has_flippers_2,_has("Spiked Helmet")),                                       #8
    ],
    "The West Crater": [
        None,                                                                           #1
        _c(_has("Rust Spray"),can_pound_cracked_blocks),                                #2
        _c(_has("Rust Spray"),_o(has_grab_1,can_fly)),                                  #3
        _has("Rust Spray"),                                                             #4
        can_pound_large_solid_blocks,                                                   #5
        _o(_c(_has("Fire Drencher"), can_jump_high), can_fly),                          #6
        _o(_c(_has("Fire Drencher"), _has("High Jump Boots")), can_fly),                #7
        _c(_o(can_pound_cracked_blocks, _has("Yarn Form")), _o(has_grab_1, can_fly)),   #8
    ],
    "The Grasslands": [
        _o(_has("Flute"), _has("Puffy Form")),                                          #1
        _has("Magic Seeds"),                                                            #2
        None,                                                                           #3
        _o(_c(_has("High Jump Boots"),has_grab_1),can_bounce),                          #4
        can_jump_high,                                                                  #5
        _o(_has("Flute"), _has("Puffy Form")),                                          #6
        can_jump_high,                                                                  #7
        _has("Magic Seeds"),                                                            #8
    ],
    "The Big Bridge": [
        _o(has_grab_1,_c(has_flippers_1,can_bounce)),                                   #1
        _c(_o(can_pound_cracked_blocks,_has("Zombie Form")),
           _o(has_flippers_1,can_sink_in_water)),                                       #2
        _c(_o(can_pound_cracked_blocks,_has("Zombie Form")),has_flippers_1),            #3
        _c(_o(can_pound_cracked_blocks,_has("Zombie Form")),has_flippers_1),            #4
        _c(_has("Scepter"),has_flippers_1),                                             #5
        _c(_has("Scepter"),has_flippers_1,_o(_c(_has("Garlic"),_has("Spiked Helmet")),
                                             _has("Puffy Form"))),                      #6
        _c(has_flippers_1,_o(can_pound_cracked_blocks,_has("Zombie Form")),
           _o(can_shake_screen,can_fly)),                                               #7
        _c(has_flippers_1,_o(_c(_has("Garlic"),_o(can_shake_screen,can_bounce)),can_fly)),#8
    ],
    "Tower of Revival": [
        _c(has_golden_eyes, _has("Garlic"), has_grab_2, _has("Spiked Helmet"),
           _o(_has("Statue"),can_fly), _has("High Jump Boots")),                        #1
        _c(_o(_has("Statue"),can_fly), has_golden_eyes),                                #2
        _o(_has("Statue"),can_fly),                                                     #3
        _c(_o(_has("Statue"),can_fly), _has("Garlic")),                                 #4
        has_glass_eyes,                                                                 #5
        has_glass_eyes,                                                                 #6
        has_glass_eyes,                                                                 #7
        None,                                                                           #8
    ],
    "The Steep Canyon": [
        None,                                                                           #1
        None,                                                                           #2
        _has("Foot of Stone"),                                                          #3
        _c(_has("Foot of Stone"), has_flippers_2, _o(can_shake_screen, can_fly)),       #4
        _c(_has("Foot of Stone"), has_flippers_2, _o(can_shake_screen, can_fly)),       #5
        _c(_has("Foot of Stone"), has_flippers_2, _o(can_shake_screen, can_fly)),       #6
        _c(_has("Rust Spray"), 
           _o(can_pound_cracked_blocks, _has("Zombie Form"), _has("Roll Form"))),       #7
        _c(_has("Rust Spray"), _o(can_pound_cracked_blocks, _has("Zombie Form"))),      #8
    ],
    "Cave of Flames": [
        can_jump_high,                                                                  #1
        can_jump_high,                                                                  #2
        _has("Explosive Plunger Box"),                                                  #3
        _o(can_bounce, _c(_has("High Jump Boots"), has_grab_1, can_shake_screen)),      #4
        _has("Spiked Helmet"),                                                          #5
        _c(_has("Rust Spray"),can_pound_cracked_blocks,has_grab_1,can_jump_high),       #6
        _c(_has("Rust Spray"),can_pound_cracked_blocks,has_grab_1,can_jump_high),       #7
        _c(_has("Rust Spray"), can_pound_cracked_blocks, 
           _o(_c(has_grab_1, _has("High Jump Boots")), can_bounce)),                    #8
    ],
    "Above the Clouds": [
        can_jump_high,                                                                  #1
        None,                                                                           #2
        None,                                                                           #3
        None,                                                                           #4
        can_jump_high,                                                                  #5
        _c(_has("Scissors"),can_jump_high),                                             #6
        _c(_has("Scissors"),can_jump_high),                                             #7
        _c(_has("Scissors"),can_jump_high,_has("Spiked Helmet")),                       #8
    ],
    "The Stagnant Swamp": [
        None,                                                                           #1
        None,                                                                           #2
        _has("Foot of Stone"),                                                          #3
        _has("Foot of Stone"),                                                          #4
        _has("Foot of Stone"),                                                          #5
        _has("Spiked Helmet"),                                                          #6
        _o(_has("Explosive Plunger Box"),_has("Zombie Form")),                          #7
        _c(_has("Foot of Stone"),_o(can_bounce,_c(_has("High Jump Boots"),has_grab_1))),#8
    ],
    "The Frigid Sea": [
        can_jump_high,                                                                  #1
        _o(has_sun_medallion,has_flippers_2),                                           #2
        _o(has_grab_1,can_fly),                                                         #3
        _o(has_grab_1,can_fly),                                                         #4
        _c(_has("Scepter"),has_flippers_1),                                             #5
        _c(_has("Scepter"),has_flippers_1,_has("Spiked Helmet"),_has("High Jump Boots")),#6
        _c(_has("Scepter"),has_flippers_1),                                             #7
        _o(has_sun_medallion,has_flippers_2),                                           #8
    ],
    "Castle of Illusions": [
        None,                                                                           #1
        _o(_c(has_grab_2,_has("High Jump Boots")),can_bounce),                          #2
        _o(_c(has_grab_2,_o(_has("High Jump Boots"),can_shake_screen)),can_bounce),     #3
        _o(_c(has_grab_2,_has("High Jump Boots")),can_bounce),                          #4
        _o(has_grab_2, can_bounce),                                                     #5
        _c(_has("Castle Brick"), _o(has_grab_1, can_fly)),                              #6
        _c(_has("Castle Brick"), _o(has_grab_1, can_fly)),                              #7
        _o(has_grab_2, can_bounce),                                                     #8
    ],
    "The Colossal Hole": [
        None,                                                                           #1
        _o(has_sun_medallion,can_jump_high),                                            #2
        None,                                                                           #3
        None,                                                                           #4
        None,                                                                           #5
        _c(_o(has_sun_medallion,can_fly),has_grab_1),                                   #6
        _c(_has("Explosive Plunger Box"),can_jump_high),                                #7
        _c(_has("Garlic"),_o(_c(_has("Spiked Helmet"),can_jump_high),can_fly)),         #8
    ],
    "The Warped Void": [
        _c(_o(_c(has_key_cards,has_grab_1),can_fly),_has("Warp Removal Apparatus")),    #1
        _o(has_grab_1,can_bounce),                                                      #2
        has_grab_1,                                                                     #3
        _c(_has("Warp Removal Apparatus"), _o(has_grab_1, can_fly)),                    #4
        _has("Warp Removal Apparatus"),                                                 #5
        _has("Warp Removal Apparatus"),                                                 #6
        _o(_c(has_key_cards, has_grab_1,_has("High Jump Boots"),_has("Spiked Helmet")),
           _c(_has("Warp Removal Apparatus"), can_fly)),                                #7
        _o(_c(has_key_cards, has_grab_1,_has("High Jump Boots"),_has("Spiked Helmet")),
           _c(_has("Warp Removal Apparatus"), can_fly)),                                #8
    ],
    "The East Crater": [
        None,                                                                           #1
        has_grab_1,                                                                     #2
        _o(_has("Zombie Form"),has_grab_1),                                             #3
        _c(can_pass_through_fire,has_grab_1),                                           #4
        _c(_o(_has("Zombie Form"),has_grab_1),can_pass_through_fire),                   #5
        _c(has_grab_1,_o(can_fly,_has("Jackhammer"))),                                  #6
        _c(_has("Pick Axe"),can_jump_high,_o(has_grab_1,can_fly)),                      #7
        _c(_has("Pick Axe"),has_grab_1,can_jump_high),                                  #8
    ],
    "Forest of Fear": [
        _o(_has("High Jump Boots"),can_fly),                                            #1
        _c(_has("Mystery Handle"),
           _o(_c(has_grab_1,_has("High Jump Boots")),_has("Puffy Form"))),              #2
        _has("Mystery Handle"),                                                         #3
        _c(_has("Mystery Handle"), _o(has_grab_2,can_bounce)),                          #4
        None,                                                                           #5
        _c(_has("Mystery Handle"), _o(_c(has_grab_2, _has("High Jump Boots")),
                                      can_bounce)),                                     #6
        None,                                                                           #7
        None,                                                                           #8
    ],
}

# ---------------------------------------------------------------------------
# Per-coin access rules (additional requirements beyond the level unlock)
# Block numbers are labeled in the docs (#todo)
# ---------------------------------------------------------------------------

COIN_BLOCK_RULES: dict = {
    "Out of the Woods": [
        None,                                                                       #1
        None,                                                                       #2
        can_pound_cracked_blocks,                                                   #3
        can_pound_cracked_blocks,                                                   #4
        can_pound_cracked_blocks,                                                   #5
    ],
    "The Peaceful Village": [
        None,                                                                       #1
        None,                                                                       #2
        _o(can_pound_large_solid_blocks,
           _c(_o(can_shake_screen,_has("Zombie Form")),_has("Garlic"))),            #3
    ],
    "The Vast Plain": [
        can_pound_cracked_blocks,                                                   #1
        can_pound_cracked_blocks,                                                   #2
    ],
    "Bank of the Wild River": [
        None,                                                                       #1
        None,                                                                       #2
    ],
    "The Tidal Coast": [
        _c(has_grab_1,has_flippers_1,_has("Spiked Helmet"))                         #1
    ],
    "Sea Turtle Rocks": [
        can_pound_cracked_blocks,                                                   #1
        _c(can_pound_cracked_blocks,_has("Spiked Helmet")),                         #2                                                   #1
    ],
    "Desert Ruins": [
        None,                                                                       #1
        _has("Spiked Helmet")                                                       #2
    ],
    "The Volcano's Base": [
        None,                                                                       #1
        None,                                                                       #2
        _c(_o(_has("Foot of Stone"),_has("Roll Form")),has_flippers_1),             #3
    ],
    "The Pool of Rain": [
        _has("Magic Seeds")                                                         #1
    ],
    "A Town in Chaos": [
        _c(_o(has_grab_2,can_kill_frogs),
           _o(_c(has_grab_1,can_shake_screen),can_fly)),                            #1
        _c(_o(has_grab_2,can_kill_frogs), 
            _o(_c(can_shake_screen,_has("High Jump Boots")),can_bounce),has_grab_1) #2
    ],
    "Beneath the Waves": [
        has_flippers_1,                                                             #1
        _c(has_chemicals,has_flippers_1),                                           #2
    ],
    "The West Crater": [
        None,                                                                       #1
        _o(_c(can_pass_through_fire,can_jump_high),can_fly),                        #2
        _has("Rust Spray")                                                          #3
    ],
    "The Grasslands": [
        None,                                                                       #1
        None,                                                                       #2
        _c(_has("Magic Seeds"),_o(can_pound_cracked_blocks,_has("Zombie Form"))),   #3
    ],
    "The Big Bridge": [
        has_grab_1,                                                                 #1
    ],
    "Tower of Revival": [
        None,                                                                       #1
        _c(has_golden_eyes,_o(_has("Statue"),can_fly),_has("Garlic"),
           has_grab_2,_has("Spiked Helmet"), _has("High Jump Boots")),              #2
    ],
    "The Steep Canyon": [
        # No Coin Blocks
    ],
    "Cave of Flames": [
        None,                                                                       #1
        None,                                                                       #2
    ],
    "Above the Clouds": [
        # No Coin Blocks
    ],
    "The Stagnant Swamp": [
        None,                                                                       #1
        _o(_has("Zombie Form"),_has("Explosive Plunger Box")),                      #2
    ],
    "The Frigid Sea": [
        _o(has_grab_1, can_fly),                                                    #1
    ],
    "Castle of Illusions": [
        has_grab_1,                                                                 #1
    ],
    "The Colossal Hole": [
        None,                                                                       #1
        _c(_has("Garlic"),_o(has_grab_1,_has("Zombie Form"))),                      #2
    ],
    "The Warped Void": [
        _o(_c(has_key_cards,has_grab_1,_has("High Jump Boots"),_has("Spiked Helmet")),
           _c(_has("Warp Removal Apparatus"),can_fly,can_pound_cracked_blocks)),    #1
        _o(_c(has_key_cards,has_grab_1,_has("High Jump Boots"),_has("Spiked Helmet")),
           _c(_has("Warp Removal Apparatus"),can_fly,can_pound_cracked_blocks)),    #2
    ],
    "The East Crater": [
        # No Coin Blocks
    ],
    "Forest of Fear": [
        # No Coin Blocks
    ],
}

DOOR_SIGN_RULES: dict = {
    "Out of the Woods": {
        "A": None,
        "B": _o(_has("Zombie Form"), can_pound_cracked_blocks),
        "D": None
    },
    "The Peaceful Village": {
        "A": None,
        "B": None,
        "C": None,
        "D": _o(_has("Flute"), can_jump_high),
        "E": _o(_has("Flute"), can_jump_high),
        "F": _o(_has("Flute"), can_jump_high)
    },
    "The Vast Plain": {
        "A": _o(_has("Magic Seeds"), can_fly),
        "B": has_chemicals
    },
    "Bank of the Wild River": {
        "A": _o(_has("Air Pump"), can_fly),
        "B": _has("Garlic"),
        "C": _has("Garlic"),
        "D": None,
        "E": _has("Garlic"),
        "F": has_flippers_2,
        "G": has_flippers_2
    },
    "The Tidal Coast": {
        "A": None,
        "B": None,
        "C": None,
        "D": _c(has_grab_1, has_flippers_1),
        "E": _c(_has("Garlic"), has_flippers_1),
        "F": _o(_has("Statue"), can_bounce),
        "G": _o(_has("Statue"), can_bounce),
        "H": _o(_has("Statue"), can_fly),
        "I": _o(_has("Statue"), can_bounce)
    },
    "Sea Turtle Rocks": {
        "A": can_pound_solid_blocks,
        "B": _c(can_pound_cracked_blocks, _o(_has("Zombie Form"), _has("Spiked Helmet"))),
        "C": _c(_has("Scepter"), has_flippers_1, can_pound_cracked_blocks),
        "D": _c(_has("Night Vision Scope"), _o(can_pound_solid_blocks), can_jump_high),
    },
    "Desert Ruins": {
        "A": None,
        "B": None,
        "C": None,
        "D": None,
        "E": _o(can_pound_solid_blocks, _has("Zombie Form")),
        "F": None,
        "G": _c(_o(can_pound_solid_blocks), _has("Zombie Form"), _o(has_grab_1, can_bounce), can_pound_cracked_blocks),
        "H": _c(_o(can_pound_solid_blocks), _has("Zombie Form"), _o(has_grab_1, can_bounce), can_pound_cracked_blocks),
        "I": None
    },
    "The Volcano's Base": {
        "A": None,
        "B": _c(_o(_has("Foot of Stone"),_has("Roll Form")),has_flippers_1),
        "C": _o(_has("Truck Wheel"),can_fly),
        "D": _o(_c(_has("Flute"), _has("Truck Wheel")), can_fly),
        "E": None,
        "G": _has("Foot of Stone")
    },
    "The Pool of Rain": {
        "A": has_flippers_1,
        "C": _o(has_overalls_1, can_bounce), 
        "E": has_flippers_1
    },
    "A Town in Chaos": {
        "A": None,
        "B": None,
        "C": _o(has_grab_2, can_kill_frogs),
        "D": None,
        "G": _o(can_bounce, _has("Spiked Helmet")),
        "H": None,
        "I": None,
        "J": _o(has_grab_2, can_kill_frogs),
        "K": _c(_o(has_grab_2, can_kill_frogs), _o(has_grab_1, can_fly)),
        "L": _c(_o(has_grab_2, can_kill_frogs), _o(_c(has_grab_1, _o(can_shake_screen, can_bounce)), can_fly)),
    },
    "Beneath the Waves": {
        "A": has_flippers_1,
        "B": _o(_has("High Jump Boots"), can_fly),
        "C": _c(has_flippers_2, _has("Spiked Helmet"), has_grab_2),
        "D": _c(has_flippers_2, _has("Spiked Helmet")),  
        "E": _c(has_flippers_1, _o(_has("High Jump Boots"), can_fly)), 
        "F": _c(has_flippers_1, _o(_has("High Jump Boots"), can_fly)), 
        "G": _c(has_flippers_1, _o(_has("High Jump Boots"), can_fly)), 
    },
    "The West Crater": {
        "A": _o(_c(_has("Fire Drencher"), can_jump_high),can_fly),
        "B": _o(can_pound_cracked_blocks, _has("Yarn Form")),
        "C": _has("Rust Spray")
    },
    "The Grasslands": {
        "A": None,
        "B": None,
        "C": None,
        "D": _o(_has("Puffy Form"), _has("Flute")),
        "E": _o(_has("Puffy Form"), _has("Flute")),
        "F": can_jump_high,
        "G": _has("Magic Seeds"),
        "H": can_jump_high,
        "I": _c(_o(_has("Puffy Form"), _has("Flute")), has_flippers_1)
    },
    "The Big Bridge": {
        "A": _c(_has("Scepter"), has_flippers_1),
        "B": has_flippers_1,
        "C": _c(_o(_has("Zombie Form"), can_pound_cracked_blocks), has_flippers_1),
        "D": has_grab_1,
        "E": _c(_o(_has("Zombie Form"), can_pound_cracked_blocks), has_flippers_1),
    },
    "Tower of Revival": {
        "B": _c(has_golden_eyes, _o(_has("Statue"), can_fly), can_jump_high)
    },
    "The Steep Canyon": {
        # No Signs Here
    },
    "Cave of Flames": {
        "A": can_jump_high,
        "B": None,
        "C": _c(_has("Rust Spray"), can_pound_cracked_blocks),
        "D": _c(_has("Rust Spray"), can_pound_cracked_blocks, has_grab_1, can_jump_high),
    },
    "Above the Clouds": {
        "A": None,
        "B": can_jump_high, 
        "C": _c(_has("Scissors"), _has("Full Moon Gong"), can_jump_high,
                _o(_c(_has("High Jump Boots"), has_overalls_2, has_grab_1), _has("Roll Form"))),
        "D": _o(_c(_has("Scissors"), can_jump_high), can_fly),
        "F": can_jump_high
    },
    "The Stagnant Swamp": {
        "A": _has("Foot of Stone"),
        "B": None,
        "D": _c(_has("Foot of Stone"), can_jump_high),
    },
    "The Frigid Sea": {
        "A": _o(has_grab_1, can_fly),
        "B": _c(_has("Scepter"), has_flippers_1),
        "C": _o(has_grab_1, can_fly),
        "D": _o(has_sun_medallion, has_flippers_2),
        "E": _c(_has("Scepter"), has_flippers_1)
    },
    "Castle of Illusions": {
        "A": None,
        "B": None,
        "C": _o(has_grab_1, can_fly),
        "D": _o(has_grab_1, can_fly),
        "E": _c(_o(has_grab_1, can_fly), _has("Castle Brick")),
        "F": _c(_o(has_grab_1, can_fly), _o(_has("Castle Brick"), _has("Puffy Form"))),
        "G": _o(has_grab_2, can_bounce),
    },
    "The Colossal Hole": {
        "A": _o(has_sun_medallion, can_jump_high),
        "B": _has("Explosive Plunger Box"),
        "C": _has("Garlic"),
        "D": _has("Garlic")
    },
    "The Warped Void": {
        # No Signs here
    },
    "The East Crater": {
        "A": has_grab_1,
        "B": _c(_o(_has("Zombie Form"),has_grab_1),can_pass_through_fire),
        "C": _c(_o(_has("Zombie Form"),has_grab_1),can_pass_through_fire),
    },
    "Forest of Fear": {
        "A": None,
        "B": _c(_has("Mystery Handle"), _o(_c(has_grab_2, _has("High Jump Boots")), can_bounce)),
        "C": _has("Mystery Handle"),
    }
}

# ---------------------------------------------------------------------------
# Per-boss access rules (additional requirements beyond the level unlock)
# Bosses are each their own single location
# ---------------------------------------------------------------------------

BOSS_RULES: dict = {
    "The Grasslands": {
        "Wormwould":  has_overalls_1,
    },
    "A Town in Chaos": {
        "Shoot":      _o(_has("Spiked Helmet"), can_bounce),
    },
    "Sea Turtle Rocks": {
        "Scowler":    _c(_has("Spiked Helmet"), has_flippers_1, can_pound_cracked_blocks),
    },
    "The Stagnant Swamp": {
        "Jamano":     _c(_has("Foot of Stone"), can_jump_high),
        "Muddee":     _c(_has("Foot of Stone"), has_overalls_1),
    },
    "Out of the Woods": {
        "Anonster":   _c(_has("Gold Magic"), has_grab_1, has_overalls_1, can_jump_high),
    },
    "The Pool of Rain": {
        "Wolfenboss": has_flippers_1,
    },
    "Bank of the Wild River": {
        "Pesce":      has_flippers_2,
    },
    "The Volcano's Base": {
        "Doll Boy":   None,
    },
    "Desert Ruins": {
        "Yellow Belly": _c(_o(can_pound_solid_blocks, _has("Zombie Form")), _o(has_grab_1, can_bounce), has_overalls_1),
    },
}

def boss_event_name(boss: str) -> str:
    """The Universal Tracker event that stands for beating a boss when the
    seed has no boss-defeat checks (set_rules; the map pack's locations.json
    names it too: tools/build_tracker_pack.py)."""
    return f"Defeat {boss}"


able_to_beat_rudy =_c(has_grab_2,_o(has_overalls_1,has_vampire_1,_has("Zombie Form"),_has("Fat Form"),_has("Fire Form")))

# ---------------------------------------------------------------------------
# Additive rules - added to normal rules using add_rule() in set_rules()
# ---------------------------------------------------------------------------
# Innermost rules overwrite outermost (I hope)

# Transformation rules

TRANSFORMATION_RULES: dict = {
    "Out of the Woods": {
        "Chests": {
            BLUE: can_bounce 
        },
        "Keys": {
            GREEN: can_bounce,
            BLUE: can_bounce
        },
        "Coins": {
            COIN_2: _o(_has("Fire Form"), can_pound_solid_blocks),
            COIN_3: _has("Puffy Form"),
            COIN_5: can_bounce,
            COIN_7: _o(_has("Flat Form"), _has("Roll Form")),
            COIN_8: _o(_has("Fat Form"), _has("Zombie Form"))
        },
        "Bosses": {
            "Anonster": can_bounce
        },
        "Coin Blocks": {
            COIN_1: _o(_has("Fire Form"), can_pound_solid_blocks)
        },
        "Signs": {
            # No Signs here need transformations
        },
        "All Glitches": {
            "Keys": {
                GREEN: no_requirements
            }
        }
    },
    "The Peaceful Village": {
        "Chests": {
            RED: _o(_has("Fat Form"), _has("Zombie Form")),
            GREEN: _o(_has("Invisible Form"), can_fly)
        },
        "Keys": {
            GREY: _o(can_pound_solid_blocks, _has("Zombie Form")),
            RED: _o(can_pound_solid_blocks, _has("Zombie Form"))
        },
        "Coins": {
            COIN_1: _has("Zombie Form"),
            COIN_3: can_bounce
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            COIN_1: _o(can_pound_cracked_blocks,_has("Spiked Helmet"))
        },
        "Signs": {
            # No Signs here need transformations
        },
        "Hidden Passages": {
            "Keys": {
                GREY: _o(can_pound_solid_blocks, _has("Zombie Form"), _has("Garlic"))
            },
            "Coins": {
                COIN_1: _o(_has("Zombie Form"), _has("Garlic"))
            }
        }
    },
    "The Vast Plain": {
        "Chests": {
            GREY: _has("Invisible Form"),
            RED: _has("Puffy Form"),
            GREEN: _has("Invisible Form"),
            BLUE: _has("Invisible Form"),
        },
        "Keys": {
            GREY: _has("Invisible Form"),
            RED: can_fly, #Add Roll in knowledge checks and Spiked+Flat minor glitches
            GREEN: _has("Invisible Form"),
            BLUE: _has("Invisible Form"),
        },
        "Coins": {
            COIN_2: _has("Invisible Form"),
            COIN_3: _c(_has("Invisible Form"), can_pass_spikes),
            COIN_4: _has("Puffy Form"),
            COIN_5: _has("Invisible Form"),
            COIN_6: _has("Invisible Form"),
            COIN_7: _c(_has("Invisible Form"), _o(_has("Zombie Form"), can_fly)),
            COIN_8: _has("Invisible Form"),
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            # No Coin Blocks here need transformations
        },
        "Signs": {
            "A": _has("Invisible Form"),
            "B": _has("Invisible Form"),
        },
        "Hidden Passages": {
            "Keys": {
                RED: _o(_has("Puffy Form"), _has("Roll Form"))
            },
            "Easy Glitches": {
                "Keys": {
                    RED: _o(_has("Puffy Form"), can_break_one_tile_high_blocks)
                }
            }
        }
    },
    "Bank of the Wild River": {
        "Chests": {
            BLUE: _has("Fire Form")
        },
        "Keys": {
            BLUE: can_fly
        },
        "Coins": {
            COIN_1: can_fly,
            COIN_5: can_kill_frogs,
            COIN_6: _has("Fire Form"),
            COIN_8: _c(can_kill_frogs, _o(can_fly, _has("High Jump Boots")))
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            # No Coin Blocks here need transformations
        },
        "Signs": {
            "D": _has("Fire Form")
        }
    },
    "The Tidal Coast": {
        "Chests": {
            GREY: _has("Fire Form")
        },
        "Keys": {
            GREY: can_bounce,
            GREEN: can_bounce,
        },
        "Coins": {
            COIN_1: can_bounce,
            COIN_4: can_bounce
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            # No Coin Blocks here need transformations
        },
        "Signs": {
            "C": can_bounce
        },
        "Hidden Passages": {
            "Keys":{
                GREY: _o(can_bounce, _has("Garlic")),
                GREEN: no_requirements #already has Garlic from normal requirements
            },
        },
    },
    "Sea Turtle Rocks": {
        "Chests": {
            RED: _has("Fat Form")
        },
        "Keys": {
            RED: _has("Fat Form")
        },
        "Coins": {
            # No Coins here need transformations
        },
        "Bosses": {
            # Scowler does not need transformations
        },
        "Coin Blocks": {
            # No Coin Blocks here need transformations
        },
        "Signs": {
            # No Signs here need transformations
        }
    },
    "Desert Ruins": {
        "Chests": {
            GREEN: _has("Yarn Form"),
            BLUE: can_fly
        },
        "Keys": {
            BLUE: can_fly
        },
        "Coins": {
            COIN_3: can_bounce,
            COIN_4: can_bounce,
            COIN_8: can_fly,
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            # No Coin Blocks here need transformations
        },
        "Signs": {
            "G": can_fly
        },
        "Other Knowledge Check Logic": {
            "Coins": {
                COIN_8: no_requirements
            }
        }
    },
    "The Volcano's Base": {
        "Chests": {
            # No Chests here need transformations
        },
        "Keys": {
            # No Keys here need transformations
        },
        "Coins": {
            COIN_7: can_fly,
            COIN_8: can_fly
        },
        "Bosses": {
            # Doll Boy does not need transformations
        },
        "Coin Blocks": {
            # No Coin Blocks here need transformations
        },
        "Signs": {
            # No Signs here need transformations
        }
    },
    "The Pool of Rain": {
        "Chests": {
            BLUE: _has("Puffy Form") #TODO: can fly in knowledge checks
        },
        "Keys": {
            # No Keys here need transformations
        },
        "Coins": {
            COIN_8: _has("Puffy Form") #TODO: can fly in knowledge checks
        },
        "Bosses": {
            # Wolfenboss does not need transformations
        },
        "Coin Blocks": {
            # No Coin Blocks here need transformations
        },
        "Signs": {
            # No Signs here need transformations
        }
    },
    "A Town in Chaos": {
        "Chests": {
            RED: _has("Zombie Form"),
            GREEN: _c(can_kill_frogs, _o(can_fly, _c(can_bounce, has_grab_1))) 
        },
        "Keys": {
            GREEN: _c(can_kill_frogs, _has("Fat Form"), _o(_c(can_bounce, has_grab_1, _has("Fire Form")), _c(can_fly, _o(_has("Bouncy Form"), has_grab_1)))) #TODO Glitch logic roll or spikes+flat, knowledge check ignore bouncy or grab in last _c
        },
        "Coins": {
            COIN_4: _c(_has("Zombie Form"), _o(can_bounce, _has("Spiked Helmet"))),
            COIN_8: _o(_has("Puffy Form"), _has("Bouncy Form"))
        },
        "Bosses": {
            # Shoot does not need transformations
        },
        "Coin Blocks": {
            COIN_1: _c(can_kill_frogs, _o(_c(can_bounce, has_grab_1), can_fly)),
            COIN_2: _c(can_kill_frogs, _has("Fat Form"), _o(_c(can_bounce, has_grab_1, _has("Fire Form")), _c(can_fly, _o(_has("Bouncy Form"), has_grab_1)))) #TODO Glitch logic roll or spikes+flat, knowledge check ignore bouncy or grab in last _c
        },
        "Signs": {
            "C": can_kill_frogs,
            "K": can_kill_frogs,
            "L": _c(can_kill_frogs, _o(_c(can_bounce, has_grab_1), can_fly)),
        }
    },
    "Beneath the Waves": {
        "Chests": {
            GREEN: _o(_has("Yarn Form"), _has("Roll Form")),
            BLUE: _has("Fat Form")
        },
        "Keys": {
            GREY: can_bounce
        },
        "Coins": {
            COIN_5: _o(can_pass_spikes, can_fly),
            COIN_6: can_bounce,
            COIN_7: can_bounce,
            COIN_8: can_bounce
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            # No Coin Blocks here need transformations
        },
        "Signs": {
            # No Signs here need transformations
        }
    },
    "The West Crater": {
        "Chests": {
            GREY: _o(_has("Yarn Form"), _c(_has("Rust Spray"), can_pound_cracked_blocks)),
            BLUE: can_fall_through_air_currents
        },
        "Keys": {
            # No Keys here need transformations
        },
        "Coins": {
            COIN_1: can_bounce,
            COIN_2: _o(_has("Yarn Form"), _c(_has("Rust Spray"), can_pound_cracked_blocks)),
            COIN_4: _has("Fat Form")
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            # No Coin Blocks here need transformations
        },
        "Signs": {
            # No Signs here need transformations
        }
    },
    "The Grasslands": {
        "Chests": {
            BLUE: _has("Yarn Form")
        },
        "Keys": {
            BLUE: can_bounce
        },
        "Coins": {
            COIN_4: _c(can_bounce, _has("Yarn Form")),
            COIN_5: _c(can_bounce, _has("Yarn Form")),
            COIN_7: can_bounce 
        },
        "Bosses": {
            # Wormwould does not need transformations
        },
        "Coin Blocks": {
            # No Coin Blocks here need transformations
        },
        "Signs": {
            # No Signs here need transformations
        }
    },
    "The Big Bridge": {
        "Chests": {
            # No Chests here need transformations
        },
        "Keys": {
            # No Keys here need transformations
        },
        "Coins": {
            COIN_7: can_fly,
            COIN_8: can_bounce
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            # No Coin Blocks here need transformations
        },
        "Signs": {
            # No Signs here need transformations
        }
    },
    "Tower of Revival": {
        "Chests": {
            RED: _c(_has("Fire Form"), _has("Fat Form"), _has("Zombie Form")),
            GREEN: _o(_has("Fire Form"), _c(can_fly, _o(_has("Rolling Form"), _has("Flat Form")))),
            BLUE: _c(_o(_has("Fire Form"), can_fly), _o(_has("Rolling Form"), _has("Flat Form")), _has("Yarn Form"))
        },
        "Keys": {
            GREY: _c(can_fly, _o(_has("Rolling Form"), _has("Flat Form"), _has("Fire Form"))),
            RED: _c(_has("Fire Form"), _has("Fat Form"), _has("Zombie Form")),
            GREEN: _c(_o(_has("Fire Form"), _c(can_fly, _o(_has("Rolling Form"), _has("Flat Form")))), _has("Fat Form")),
            BLUE: _o(_has("Fire Form"), _c(can_fly, _o(_has("Rolling Form"), _has("Flat Form"))))
        },
        "Coins": {
            COIN_1: _c(_o(_has("Rolling Form"), _has("Flat Form")), _o(_has("Fire Form"), can_fly)),
            COIN_2: _o(_has("Fire Form"), _c(can_fly, _o(_has("Rolling Form"), _has("Flat Form")))),
            COIN_3: _o(_has("Fire Form"), _c(can_fly, _o(_has("Rolling Form"), _has("Flat Form")))),
            COIN_4: _c(_o(_has("Fire Form"), _c(can_fly, _o(_has("Rolling Form"), _has("Flat Form")))), _has("Fat Form")),
            COIN_5: _o(_has("Fire Form"), can_fly),
            COIN_6: _c(_o(_has("Fire Form"), can_fly), _has("Fat Form")),
            COIN_7: _c(_has("Fire Form"), _has("Fat Form"), _has("Zombie Form")),
            COIN_8: _c(can_fly, _o(_has("Fire Form"), _has("Rolling Form"), _has("Flat Form")))
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            COIN_1: _o(_has("Fire Form"), _c(can_fly, _o(_has("Rolling Form"), _has("Flat Form")))),
            COIN_2: _c(_o(_has("Rolling Form"), _has("Flat Form")), _o(_has("Fire Form"), can_fly))
        },
        "Signs": {
            "B": _c(_o(_has("Rolling Form"), _has("Flat Form")), _o(_has("Fire Form"), can_fly))
        },
        "Hidden Passages": {
            "Chests": {
                RED: _o(_c(_has("Fire Form"), _has("Fat Form"), _has("Zombie Form")), 
                        _c(_o(_has("Fire Form"), can_fly), _has("Garlic")))
            },
            "Keys": {
                RED: _o(_c(_has("Fire Form"), _has("Fat Form"), _has("Zombie Form")), 
                        _c(_o(_has("Fire Form"), can_fly), _has("Garlic")))
            },
            "Coins": {
                COIN_7: _o(_c(_has("Fire Form"), _has("Fat Form"), _has("Zombie Form")), 
                        _c(_o(_has("Fire Form"), can_fly), _has("Garlic")))
            }
        }
    },
    "The Steep Canyon": {
        "Chests": {
            RED: can_fly,
            GREEN: can_fly,
            BLUE: _o(_has("Fire Form"), _has("Rolling Form")) #Spiked + Flat in glitches
        },
        "Keys": {
            RED: can_fly,
            GREEN: can_fly,
            BLUE: _o(_has("Fire Form"), _has("Rolling Form")) #Spiked + Flat in glitches
        },
        "Coins": {
            COIN_3: can_fly,
            COIN_4: can_fly,
            COIN_5: can_fly,
            COIN_6: can_fly,
            COIN_7: _o(_has("Fire Form"), _has("Rolling Form")),
            COIN_8: _o(_has("Fire Form"), _has("Rolling Form"))
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            # No Coin Blocks here
        },
        "Signs": {
            # No Signs here need transformations
        },
        "Easy Glitches": {
            "Chests": {
                BLUE: _o(_has("Fire Form"), can_break_one_tile_high_blocks)
            },
            "Keys": {
                BLUE: _o(_has("Fire Form"), can_break_one_tile_high_blocks)
            },
            "Coins": {
                COIN_7: _o(_has("Fire Form"), can_break_one_tile_high_blocks),
                COIN_8: _o(_has("Fire Form"), can_break_one_tile_high_blocks)
            },
        }
    },
    "Cave of Flames": {
        "Chests": {
            RED: _c(can_bounce, _o(_has("Flat Form"), has_flippers_2, _has("Roll Form")), _has("Fat Form")),
            GREEN: _o(_has("Invisible Form"), _has("Zombie Form")),
            BLUE: can_bounce
        },
        "Keys": {
            RED: can_bounce,
            GREEN: _has("Invisible Form"),
            BLUE: can_bounce
        },
        "Coins": {
            COIN_1: can_bounce,
            COIN_2: can_bounce,
            COIN_4: _c(can_bounce, _o(has_flippers_2, _has("Flat Form"), _has("Roll Form"))),
            COIN_5: _has("Bouncy Form"),
            COIN_6: can_bounce,
            COIN_7: can_bounce,
            COIN_8: can_bounce,
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            COIN_1: _has("Fire Form")
        },
        "Signs": {
            "A": can_bounce,
            "D": can_bounce
        }
    },
    "Above the Clouds": {
        "Chests": {
            BLUE: _o(can_bounce, _has ("Roll Form"))
        },
        "Keys": {
            GREEN: _has("Zombie Form")
        },
        "Coins": {
            COIN_7: _has("Zombie Form"),
            COIN_8: _has("Zombie Form")
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            # No Coin Blocks here
        },
        "Signs": {
            # No Signs here need transformations
        }
    },
    "The Stagnant Swamp": {
        "Chests": {
            BLUE: can_fly
        },
        "Keys": {
            GREEN: can_bounce,
            BLUE: can_fly
        },
        "Coins": {
            COIN_7: can_fly,
            COIN_8: can_bounce
        },
        "Bosses": {
            # No Bosses here need transformations
        },
        "Coin Blocks": {
            # No Coin Blocks here need transformations
        },
        "Signs": {
            "D": can_bounce
        }
    },
    "The Frigid Sea": {
        "Chests": {
            RED: _has("Snowman Form")
        },
        "Keys": {
            BLUE: _has("Snowman Form") # Technically not needed because these snow drops aren't currently randomized, but left for consistency with the Red Chest and Coin 3
        },
        "Coins": {
            COIN_3: _has("Snowman Form"),
            COIN_8: _has("Snowman Form") # Technically not needed because these snow drops aren't currently randomized, but left for consistency with the Red Chest and Coin 3
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            # No Coin Blocks here need transformations
        },
        "Signs": {
            # No Signs here need transformations
        }
    },
    "Castle of Illusions": {
        "Chests": {
            # No Chests here need transformations
        },
        "Keys": {
            RED: can_bounce,
            GREEN: can_bounce
        },
        "Coins": {
            COIN_1: _o(_has("Zombie Form"), can_fly),
            COIN_2: can_bounce,
            COIN_3: can_bounce,
            COIN_4: can_bounce,
            COIN_5: can_bounce,
            COIN_8: can_bounce
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            # No Coin Blocks here need transformations
        },
        "Signs": {
            "G": can_bounce
        }
    },
    "The Colossal Hole": {
        "Chests": {
            GREY: _o(can_jump_high, has_sun_medallion), #TODO: Spiked + Flat or roll in glitches, knowledge checks none
            GREEN: _o(_has("Fire Form"), _has("Zombie Form")),
            BLUE: _o(can_jump_high, has_sun_medallion)
        },
        "Keys": {
            GREY: _o(can_jump_high, has_sun_medallion),
            GREEN: _has("Fire Form"),
            BLUE: _o(can_jump_high, has_sun_medallion)
        },
        "Coins": {
            COIN_1: _o(can_jump_high, has_sun_medallion),
            COIN_2: _o(can_jump_high, has_sun_medallion),
            COIN_3: _o(can_jump_high, has_sun_medallion, _has("Zombie Form")),
            COIN_5: _o(can_jump_high, has_sun_medallion, _has("Roll Form")),
            COIN_7: _o(can_jump_high, has_sun_medallion),
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            # No Coin Blocks here need transformations
        },
        "Signs": {
            "A": _o(can_jump_high, has_sun_medallion),
            "B": _o(can_jump_high, has_sun_medallion),
        },
        "Other Knowledge Check Logic": {
            "Chests": {
                GREY: None
            }
        },
        "Easy Glitches": {
            "Chests": {
                GREY: _o(can_jump_high, has_sun_medallion, can_break_one_tile_high_blocks)
            },
            "Coins": {
                COIN_5: _o(can_jump_high, has_sun_medallion, can_break_one_tile_high_blocks),
            },
            "Other Knowledge Check Logic": {
                "Chests": {
                    GREY: None
                }
            }
        }
    },
    "The Warped Void": {
        "Chests": {
            # No Chests here need transformations
        },
        "Keys": {
            BLUE: _has("Fat Form")
        },
        "Coins": {
            COIN_2: can_bounce
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            # No Coin Blocks here need transformations
        },
        "Signs": {
            # No Signs here
        }
    },
    "The East Crater": {
        "Chests": {
            BLUE: can_jump_high
        },
        "Keys": {
            GREEN: can_fly
        },
        "Coins": {
            COIN_1: can_fly,
            COIN_2: can_fly,
            COIN_3: can_kill_frogs,
            COIN_7: _o(_c(can_jump_high, has_grab_1), can_fly),
            COIN_8: can_jump_high
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            # No Coin Blocks here
        },
        "Signs": {
            # No Signs here need transformations
        },
        "Other Knowledge Check Logic": {
            COIN_3: None
        }
    },
    "Forest of Fear": {
        "Chests": {
            RED: can_bounce,
            BLUE: _has("Zombie Form")
        },
        "Keys": {
            RED: can_bounce,
            GREEN: can_fly,
            BLUE: can_pass_spikes
        },
        "Coins": {
            COIN_2: can_fly,
            COIN_3: can_bounce,
            COIN_4: can_bounce,
            COIN_8: can_pass_spikes
        },
        "Bosses": {
            # No Bosses here
        },
        "Coin Blocks": {
            # No Coin Blocks here
        },
        "Signs": {
            "B": can_bounce
        }
    },
}

# Doors that are a second way in: OR-ed onto the location's whole rule (with
# the level's rule), after DOOR_RULES are applied.
DOOR_ALT_RULES: dict = {
    # N1 C (Zombie Form or overalls to reach) drops into the red key area
    "Out of the Woods - Red Key":    _c(_has("N1 - Door B Key"), _o(_has("Zombie Form"), has_overalls_1)),
    "Out of the Woods - Red Chest":  _c(_has("N1 - Door B Key"), _o(_has("Zombie Form"), has_overalls_1)),
    "Out of the Woods - Big Coin 7": _c(_has("N1 - Door B Key"), _o(_has("Zombie Form"), has_overalls_1)),
}

e3_a = _o(_has("E3 - Door A Key"), can_bounce) # For most doors in E3, need to either flip the switch behind Door A or skip it with a form

# shorthand function for having a door key
def door_key(key: str):
    level = key.split()[0]
    letter = key.split()[1]
    return _has(level + " - Door " + letter + " Key")

DOOR_RULES: dict = {
    "Out of the Woods": {
        "Chests": {
            GREY:  door_key("N1 D"),
            RED: door_key("N1 B"),
            GREEN: door_key("N1 A"),
        },
        "Keys": {
            RED: door_key("N1 B"),
        },
        "Coins": {
            COIN_4: door_key("N1 A"),
            COIN_7: door_key("N1 B"),
        },
        "Coin Blocks": {
            COIN_3: door_key("N1 B"),
            COIN_4: door_key("N1 B"),
            COIN_5: door_key("N1 B"),
        },
        "Bosses": {
            # None
        },
        "Signs": {
            # None
        },
        "Hidden Passages": {
            "Chests": {
                RED: _o(door_key("N1 B"), _has("Garlic")),
            },
            "Keys": {
                RED: _o(door_key("N1 B"), _has("Garlic")),
            },
            "Coins": {
                COIN_7: _o(door_key("N1 B"), _has("Garlic")),
            },
            "Coin Blocks": {
                COIN_3: _o(door_key("N1 B"), _has("Garlic")),
                COIN_4: _o(door_key("N1 B"), _has("Garlic")),
                COIN_5: _o(door_key("N1 B"), _has("Garlic")),
            },
        },
    },
    "The Peaceful Village": {
        "Chests": {
            GREY: door_key("N2 C"),
            RED: door_key("N2 E"),
            GREEN: door_key("N2 D"),
            BLUE: door_key("N2 A")
        },
        "Keys": {
            RED: _o(door_key("N2 B"), _has("Flute"), can_jump_high),
            GREEN: _c(door_key("N2 D"), door_key("N2 F")),
            BLUE: door_key("N2 A")
        },
        "Coins": {
            COIN_2: _o(door_key("N2 A"), _has("Zombie Form")),
            COIN_3: door_key("N2 A"),
            COIN_4: _c(door_key("N2 D"), door_key("N2 F")),
            COIN_6: _o(door_key("N2 A"), _has("Zombie Form")),
            COIN_7: door_key("N2 A"),
            COIN_8: door_key("N2 A"),
        },
        "Coin Blocks": {
            COIN_2: _o(door_key("N2 B"), _has("Flute"), can_jump_high),
            COIN_3: door_key("N2 A"),
        },
        "Bosses": {
            # None
        },
        "Signs": {
            "F": door_key("N2 D"),
        },
        "Other Knowledge Check Logic": {
            "Chests": {
                RED: _c(door_key("N2 E"), _o(can_jump_high, _has("Flute"), 
                                             _c(_has("Garlic"), _o(_has("Zombie Form"), _c(door_key("N2 A"), _o(can_kill_frogs, can_shake_screen)))))),
                GREEN: _o(_c(door_key("N2 D"), _o(can_jump_high, _has("Flute"))), 
                          _c(_has("Garlic"), _o(_has("Zombie Form"), _c(door_key("N2 A"), _o(can_kill_frogs, can_shake_screen))))),
            },
            "Keys": {
                GREEN: _o(_c(door_key("N2 D"), _o(can_jump_high, _has("Flute"))), 
                          _c(_has("Garlic"), _o(_has("Zombie Form"), _c(door_key("N2 A"), _o(can_kill_frogs, can_shake_screen))))),
            },
            "Coins": {
                COIN_4: _o(_c(door_key("N2 D"), _o(can_jump_high, _has("Flute"))), 
                          _c(_has("Garlic"), _o(_has("Zombie Form"), _c(door_key("N2 A"), _o(can_kill_frogs, can_shake_screen))))),
            }
        }
    },
    "The Vast Plain": {
        "Chests": {
            GREEN: door_key("N3 A"),
            BLUE: door_key("N3 B")
        },
        # Nothing else
    },
    "Bank of the Wild River": {
        "Chests": {
            RED: door_key("N4 B"),
            GREEN: _c(door_key("N4 F"), door_key("N4 G")),
            BLUE: door_key("N4 A"),
        },
        "Keys": {
            RED: door_key("N4 E"),
            BLUE: door_key("N4 A"),
        },
        "Coins": {
            COIN_5: door_key("N4 A"),
            COIN_6: door_key("N4 D"),
            COIN_7: door_key("N4 C"),
            COIN_8: door_key("N4 A"),
        },
        # No Coin Blocks
        "Signs": {
            "G": door_key("N4 F")
        },
        "Bosses": {
            "Pesce": _c(door_key("N4 F"), door_key("N4 G")),
        }
    },
    "The Tidal Coast": {
        "Chests": {
            RED: door_key("N5 D"),
            GREEN: _c(door_key("N5 B"),_o(_c(door_key("N5 H"), door_key("N5 F"), door_key("N5 I")),
                                          _c(_o(door_key("N5 H"), door_key("N5 I")), can_fly))),
            BLUE: _c(door_key("N5 A"), door_key("N5 E"))
        },
        "Keys": {
            GREEN: door_key("N5 C"),
            BLUE: door_key("N5 A")
        },
        "Coins": {
            COIN_2: _o(can_fly, door_key("N5 C")),
            COIN_5: door_key("N5 D"),
            COIN_7: door_key("N5 A"),
            COIN_8: door_key("N5 A"),
        },
        # No Coin Blocks
        "Signs": {
            "E": door_key("N5 A"),
            "F": _c(door_key("N5 B"), _o(door_key("N5 H"), _c(door_key("N5 I"), can_fly))),
            "H": door_key("N5 B"),
            "I": _c(door_key("N5 B"), _o(can_fly, _c(door_key("N5 H"), door_key("N5 F"))))
        }
    },
    "Sea Turtle Rocks": {
        "Chests": {
            GREY: door_key("N6 B"),
            RED: door_key("N6 C"),
            GREEN: door_key("N6 A"),
            BLUE: _c(door_key("N6 A"), door_key("N6 D"))
        },
        "Keys": {
            RED: door_key("N6 C"),
            GREEN: door_key("N6 A"),
            BLUE: _c(door_key("N6 A"), door_key("N6 D")),
        },
        "Coins": {
            COIN_5: door_key("N6 B"),
            COIN_6: _c(door_key("N6 A"), door_key("N6 D")),
            COIN_7: door_key("N6 A"),
            COIN_8: _c(door_key("N6 A"), door_key("N6 D")),
        },
        # No Coin Blocks
        "Signs": {
            "D": door_key("N6 A"),
        },
        "Bosses": {
            "Scowler": door_key("N6 B")
        },
    },
    "Desert Ruins": {
        "Chests": {
            GREY: _c(door_key("W1 D"), door_key("W1 I")),
            RED: _c(door_key("W1 A"), door_key("W1 F")),
            GREEN: door_key("W1 A"),
            BLUE: _c(door_key("W1 A"), door_key("W1 E"), door_key("W1 H"), door_key("W1 G"))
        },
        "Keys": {
            GREY: door_key("W1 C"),
            RED: door_key("W1 B"),
            GREEN: door_key("W1 A"),
            BLUE: _c(door_key("W1 A"), door_key("W1 E"))
        },
        "Coins": {
            COIN_3: _c(door_key("W1 A"), door_key("W1 E"), door_key("W1 H")),
            COIN_4: door_key("W1 D"),
            COIN_5: door_key("W1 D"),
            COIN_6: door_key("W1 D"),
            COIN_7: door_key("W1 A"),
            COIN_8: _c(door_key("W1 A"), door_key("W1 E"))
        },
        "Coin Blocks": {
            COIN_1: door_key("W1 D"),
            COIN_2: door_key("W1 A")
        },
        "Signs": {
            "E": door_key("W1 A"),
            "F": door_key("W1 A"),
            "G": _c(door_key("W1 A"), door_key("W1 E")),
            "H": _c(door_key("W1 A"), door_key("W1 E")),
            "I": door_key("W1 D"),
        },
        "Bosses": {
            "Yellow Belly": _c(door_key("W1 A"), door_key("W1 E"), door_key("W1 H"), door_key("W1 G"))
        }
    },
    "The Volcano's Base": {
        "Chests": {
            GREY: door_key("W2 E"),
            RED: door_key("W2 A"),
            GREEN: _c(door_key("W2 A"), door_key("W2 D")),
            BLUE: door_key("W2 G"),
        },
        "Keys": {
            RED: door_key("W2 A"),
            GREEN: _c(door_key("W2 A"), door_key("W2 C")),
        },
        "Coins": {
            COIN_4: door_key("W2 A"),
            COIN_5: door_key("W2 A"),
            COIN_6: door_key("W2 A"),
            COIN_7: _c(door_key("W2 A"), door_key("W2 C")),
            COIN_8: door_key("W2 B"),
        },
        "Coin Blocks": {
            COIN_3: door_key("W2 B"),
        },
        "Signs": {
            "C": door_key("W2 A"),
            "D": door_key("W2 A"),
        },
        # No bosses, Doll Boy doesn't need keys
    },
    "The Pool of Rain": {
        "Chests": {
            GREY: door_key("W3 C"),
            GREEN: _c(door_key("W3 A"), door_key("W3 E")),
        },
        "Keys": {
            GREEN: door_key("W3 A")
        },
        "Coins": {
            COIN_5: door_key("W3 A"),
            COIN_6: door_key("W3 A"),
            COIN_7: door_key("W3 A"),
        },
        # No Coin Blocks
        "Signs": {
            "E": door_key("W3 A")
        },
        "Bosses": {
            "Wolfenboss": _c(door_key("W3 A"), door_key("W3 E")),
        }
    },
    "A Town in Chaos": {
        "Chests": {
            RED: _c(door_key("W4 B"), door_key("W4 D"), door_key("W4 G")),
            GREEN: _c(door_key("W4 C"), _o(can_fly, _c(door_key("W4 J"), door_key("W4 K"), door_key("W4 L")))),
            BLUE: _c(door_key("W4 A"), door_key("W4 H"), door_key("W4 I"))
        },
        "Keys": {
            GREY: door_key("W4 B"),
            RED: _c(door_key("W4 A"), _o(_c(door_key("W4 H"), door_key("W4 I"), _o(can_bounce, _c(can_pound_solid_blocks, _has("Spiked Helmet")))),
                                         _c(door_key("W4 B"), door_key("W4 D")),
                                         _c(can_kill_frogs, door_key("W4 C"), _o(_c(has_grab_1, door_key("W4 J")), 
                                                                                 _c(can_fly, _o(door_key("W4 L"), _c(door_key("W4 K"), _o(_has("Puffy Form"), _has("Bouncy Form"), can_shake_screen)))))))), # AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
            GREEN: _c(door_key("W4 C"), _o(can_fly, _c(door_key("W4 J"), door_key("W4 K"), door_key("W4 L")))),
            BLUE: _c(door_key("W4 A"), door_key("W4 H"), _o(door_key("W4 I"), can_fly)),
        },
        "Coins": {
            COIN_2: door_key("W4 B"),
            COIN_3: door_key("W4 A"),
            COIN_4: _c(door_key("W4 B"), door_key("W4 D")),
            COIN_5: _c(door_key("W4 C"), _o(can_fly, _c(door_key("W4 J"), door_key("W4 K"), door_key("W4 L")))),
            COIN_6: _c(door_key("W4 A"), door_key("W4 H"), _o(door_key("W4 I"), can_fly)),
            COIN_7: _c(door_key("W4 C"), door_key("W4 J")),
            COIN_8: _c(door_key("W4 C"), door_key("W4 J"), _o(_has("Puffy Form"), door_key("W4 K"))),
        },
        "Coin Blocks": {
            COIN_1: _c(door_key("W4 C"), _o(can_fly, _c(door_key("W4 J"), door_key("W4 K"), door_key("W4 L")))),
            COIN_2: _c(door_key("W4 C"), _o(can_fly, _c(door_key("W4 J"), door_key("W4 K"), door_key("W4 L")))),
        },
        "Signs": {
            "D": door_key("W4 B"),
            "G": _c(door_key("W4 B"), door_key("W4 D")),
            "H": door_key("W4 A"),
            "I": _c(door_key("W4 A"), door_key("W4 H")),
            "J": door_key("W4 C"),
            "K": _c(door_key("W4 C"), _o(can_fly, door_key("W4 J"))),
            "L": _c(door_key("W4 C"), _o(can_fly, _c(door_key("W4 J"), door_key("W4 K"))))
        },
        "Bosses": {
            "Shoot": _c(door_key("W4 B"), door_key("W4 D"), door_key("W4 G"))
        }
    },
    "Beneath the Waves": {
        "Chests": {
            GREY: door_key("W5 A"),
            RED: _c(door_key("W5 A"), door_key("W5 G")),
            GREEN: _c(door_key("W5 A"), door_key("W5 F")),
            BLUE: _c(door_key("W5 A"), door_key("W5 E"))
        },
        "Keys": {
            GREY: door_key("W5 B"),
            RED: _o(door_key("W5 C"), _c(door_key("W5 D"), has_grab_2)),
        },
        "Coins": {
            COIN_1: door_key("W5 B"),
            COIN_2: door_key("W5 A"),
            COIN_6: _c(door_key("W5 A"), door_key("W5 E")),
            COIN_7: _o(_c(door_key("W5 C"), can_bounce), _c(door_key("W5 D"), has_grab_2, has_flippers_2, _has("Spiked Helmet"))),
            COIN_8: door_key("W5 D")
        },
        "Coin Blocks": {
            COIN_1: door_key("W5 A")
        },
        "Signs": {
            "E": door_key("W5 A"),
            "F": door_key("W5 A"),
            "G": door_key("W5 A"),
        },
        # No Bosses
    },
    "The West Crater": {
        "Chests": {
            GREY: _o(door_key("W6 B"), _has("Yarn Form"), _c(_has("Rust Spray"), can_pound_cracked_blocks)),
            GREEN: door_key("W6 A"),
            BLUE: door_key("W6 C"),
        },
        "Keys": {
            RED: door_key("W6 B"),
            GREEN: door_key("W6 A"),
            BLUE: door_key("W6 C")
        },
        "Coins": {
            COIN_3: door_key("W6 C"),
            COIN_4: door_key("W6 C"),
            COIN_6: door_key("W6 A"),
            COIN_7: door_key("W6 A"),
            COIN_8: door_key("W6 B"),
        },
        "Coin Blocks": {
            COIN_2: door_key("W6 A"),
            COIN_3: door_key("W6 C"),
        },
        # No signs or bosses
    },
    "The Grasslands": {
        "Chests": {
            GREY: _o(door_key("S1 B"), _c(door_key("S1 A"), _has("Puffy Form"))),
            RED: door_key("S1 G"),
            GREEN: _c(_o(door_key("S1 E"), door_key("S1 D")), door_key("S1 I")),
            BLUE: door_key("S1 F")
        },
        "Keys": {
            GREY: door_key("S1 C"),
            GREEN: _o(door_key("S1 E"), _c(door_key("S1 D"), _has("Puffy Form"))),
            BLUE: _c(door_key("S1 F"), door_key("S1 H"))
        },
        "Coins": {
            COIN_3: door_key("S1 C"),
            COIN_4: door_key("S1 F"),
            COIN_5: door_key("S1 F"),
            COIN_6: _o(door_key("S1 E"), _c(door_key("S1 D"), can_fly)),
            COIN_7: _c(door_key("S1 F"), door_key("S1 H")),
            COIN_8: door_key("S1 G"),
        },
        "Coin Blocks": {
            COIN_3: door_key("S1 G"),
        },
        "Signs": {
            "H": door_key("S1 F"),
            "I": _o(door_key("S1 E"), door_key("S1 D")),
        },
        "Bosses": {
            "Wormwould": _o(door_key("S1 B"), _c(door_key("S1 A"), _has("Puffy Form"))),
        }
    },
    "The Big Bridge": {
        "Chests": {
            RED: door_key("S2 C"),
            GREEN: door_key("S2 D"),
            BLUE: door_key("S2 A"),
        },
        "Keys": {
            RED: door_key("S2 C"),
            GREEN: door_key("S2 E"),
            BLUE: door_key("S2 B"),
        },
        "Coins": {
            COIN_3: door_key("S2 C"),
            COIN_4: door_key("S2 C"),
            COIN_5: door_key("S2 A"),
            COIN_6: door_key("S2 A"),
            COIN_7: door_key("S2 E"),
            COIN_8: door_key("S2 B"),
        },
        "Coin Blocks": {
            COIN_1: door_key("S2 D")
        }
        # No Signs, or Bosses
    },
    "Tower of Revival": {
        "Chests": {
            BLUE: door_key("S3 B")
        },
        # No Keys
        "Coins": {
            COIN_1: door_key("S3 B")
        },
        "Coin Blocks": {
            COIN_2: door_key("S3 B")
        },
        # No Signs or Bosses
    },
    "The Steep Canyon": {
        # No locked doors here
    },
    "Cave of Flames": {
        "Chests": {
            RED: door_key("S5 A"),
            BLUE: door_key("S5 C"),
        },
        "Keys": {
            RED: door_key("S5 A"),
            BLUE: door_key("S5 C"),
        },
        "Coins": {
            COIN_2: door_key("S5 A"),
            COIN_4: door_key("S5 A"),
            COIN_5: door_key("S5 B"),
            COIN_6: door_key("S5 C"),
            COIN_7: _c(door_key("S5 C"), door_key("S5 D")),
            COIN_8: door_key("S5 C") 
        },
        # No Coin Blocks
        "Signs": {
            "D": door_key("S5 C")
        },
        # No Bosses
    },
    "Above the Clouds": {
        "Chests": {
            RED: _c(door_key("S6 F"), _o(can_fly, _c(has_grab_1, can_jump_high, _has("Spiked Helmet"), door_key("S6 B")))),
            GREEN: door_key("S6 D"),
            BLUE: door_key("S6 C"),
        },
        "Keys": {
            GREY: door_key("S6 A"),
            RED: _c(door_key("S6 F"), _o(can_bounce, _c(has_grab_1, can_jump_high, _has("Spiked Helmet"), door_key("S6 B")))),
            GREEN: door_key("S6 D"),
        },
        "Coins": {
            COIN_3: door_key("S6 A"),
            COIN_4: door_key("S6 A"),
            COIN_5: door_key("S6 B"),
            COIN_6: door_key("S6 D"),
            COIN_7: door_key("S6 D"),
            COIN_8: door_key("S6 D"),
        },
        # No Coin Blocks, Signs, or Bosses
        "Other Knowledge Check Logic": {
            "Chests": {
                RED: _c(door_key("S6 F"), _o(can_fly, _c(can_jump_high, _has("Spiked Helmet"), door_key("S6 B")))),
            }
        }
    },
    "The Stagnant Swamp": {
        "Chests": {
            GREEN: door_key("E1 A"),
            BLUE: door_key("E1 B")
        },
        "Keys": {
            RED: door_key("E1 A"),
            GREEN: _c(door_key("E1 A"), door_key("E1 D")),
            BLUE: door_key("E1 B"),
        },
        "Coins": {
            COIN_4: door_key("E1 A"),
            COIN_5: door_key("E1 A"),
            COIN_6: door_key("E1 B"),
            COIN_7: door_key("E1 B"),
            COIN_8: _c(door_key("E1 A"), door_key("E1 D")),
        },
        "Coin Blocks": {
            COIN_1: door_key("E1 B"),
            COIN_2: door_key("E1 B"),
        },
        "Signs": {
            "D": door_key("E1 A"),
        },
        "Bosses": {
            "Jamano": door_key("E1 A"),
        },
    },
    "The Frigid Sea": {
        "Chests": {
            RED: door_key("E2 A"),
            GREEN: door_key("E2 B"),
            BLUE: door_key("E2 D"),
        },
        "Keys": {
            RED: door_key("E2 C"),
            GREEN: _c(door_key("E2 B"), _o(_has("High Jump Boots"), can_fly, door_key("E2 E"))),
            BLUE: door_key("E2 D")
        },
        "Coins": {
            COIN_3: door_key("E2 A"),
            COIN_4: door_key("E2 C"),
            COIN_5: _c(door_key("E2 B"), _o(can_fly, door_key("E2 E"))),
            COIN_6: _c(door_key("E2 B"), door_key("E2 E")),
            COIN_7: _c(door_key("E2 B"), door_key("E2 E")),
            COIN_8: door_key("E2 D")
        },
        "Coin Blocks": {
            COIN_1: door_key("E2 A")
        },
        "Signs": {
            "E": door_key("E2 B")
        },
        # No Bosses
    },
    "Castle of Illusions": {
        "Chests": {
            GREY: door_key("E3 A"),
            RED: _c(e3_a, door_key("E3 B")),
            GREEN: _c(door_key("E3 C"), _o(can_fly, _c(e3_a, door_key("E3 B")))),
            BLUE: _c(door_key("E3 D"), _o(can_fly, _c(e3_a, door_key("E3 B"), door_key("E3 C")))),
            # TODO: Logic for getting to Blue/Green chests via each other's doors, ask Roopah if locking the other side of doors is planned or not
        },
        "Keys": {
            GREY: _o(can_fly, _c(e3_a, door_key("E3 B"), door_key("E3 C"), door_key("E3 D"))),
            GREEN: _o(door_key("E3 G"), can_fly), # TODO: Is there useful logic for getting here with a different switch state?
            BLUE: _c(_o(can_fly, _c(e3_a, door_key("E3 B"))), 
                     _o(_c(door_key("E3 C"), door_key("E3 F"), door_key("E3 D"), door_key("E3 E")), 
                        _c(door_key("E3 C"), door_key("E3 F"), can_fly), 
                        _c(door_key("E3 D"), door_key("E3 E"), has_vampire_2),
                        _c(door_key("E3 D"), door_key("E3 E"), _has("Zombie Form")))),
        },
        "Coins": {
            COIN_1: e3_a,
            COIN_6: _c(_o(can_fly, _c(e3_a, door_key("E3 B"))), 
                     _o(_c(door_key("E3 C"), door_key("E3 F"), door_key("E3 D"), door_key("E3 E")), 
                        _c(door_key("E3 C"), door_key("E3 F"), can_fly), 
                        _c(door_key("E3 D"), door_key("E3 E"), has_vampire_2),
                        _c(door_key("E3 D"), door_key("E3 E"), _has("Zombie Form")))),
            COIN_7: _c(_o(can_fly, _c(e3_a, door_key("E3 B"))), 
                     _o(_c(door_key("E3 C"), door_key("E3 F"), door_key("E3 D"), door_key("E3 E")), 
                        _c(door_key("E3 C"), door_key("E3 F"), can_fly), 
                        _c(door_key("E3 D"), door_key("E3 E"), has_vampire_2),
                        _c(door_key("E3 D"), door_key("E3 E"), _has("Zombie Form")))),
            COIN_8: _o(door_key("E3 G"), can_fly), # TODO: Same as Green Key above
        },
        "Coin Blocks": {
            COIN_1: _c(e3_a, door_key("E3 B")),
        },
        "Signs": {
            "B": e3_a,
            "C": _o(can_bounce, _c(door_key("E3 A"), door_key("E3 B"), has_grab_1)),
            "D": _o(can_fly, _c(door_key("E3 C"), _o(can_bounce, _c(door_key("E3 A"), door_key("E3 B"), has_grab_1)))),
            "E": _c(door_key("E3 D"), _o(can_fly, _c(e3_a, door_key("E3 B"), door_key("E3 C")))),
            "F": _c(door_key("E3 C"), _o(can_fly, _c(e3_a, door_key("E3 B")))),
            "G": _o(can_bounce, _c(door_key("E3 A"), door_key("E3 B"), has_grab_2))
        },
        "Other Knowledge Check Logic": {
            "Signs": {
                "G": _o(can_bounce, _c(door_key("E3 A"), door_key("E3 B"), _o(has_grab_2, _c(door_key("E3 C"), has_sun_medallion))))
            }
        }
        # No Bosses
    },
    "The Colossal Hole": {
        "Chests": {
            RED: door_key("E4 C"),
            GREEN: door_key("E4 A"),
            BLUE: door_key("E4 B")
        },
        "Keys": {
            RED: door_key("E4 D"),
            GREEN: door_key("E4 A"),
            BLUE: door_key("E4 B"),
        },
        "Coins": {
            COIN_6: door_key("E4 A"),
            COIN_7: door_key("E4 B"),
            COIN_8: door_key("E4 C"),
        },
        "Coin Blocks": {
            COIN_2: door_key("E4 D")
        },
        # No Signs or Bosses
    },
    "The Warped Void": {
        # No locked doors here, thank fuck
    },
    "The East Crater": {
        "Chests": {
            RED: _o(_c(door_key("E6 C"), door_key("E6 B")), _has("Zombie Form")),
            GREEN: door_key("E6 A"),
        },
        "Keys": {
            RED: _o(_c(door_key("E6 C"), door_key("E6 B")), _has("Zombie Form")),
            GREEN: door_key("E6 A")
        },
        "Coins": {
            COIN_4: _o(_c(door_key("E6 C"), door_key("E6 B")), _has("Zombie Form")),
            COIN_5: _o(door_key("E6 C"), _has("Zombie Form")), # TODO: Add B Key to zombie form if both sides of doors are locked
            COIN_6: door_key("E6 A")
        },
        # No Coin Blocks
        "Signs": {
            "B": _o(door_key("E6 C"), _has("Zombie Form")), # TODO: Add B Key to zombie form if both sides of doors are locked
        },
        # No Bosses
    },
    "Forest of Fear": {
        "Chests": {
            RED: door_key("E7 C"),
            BLUE: door_key("E7 A")
        },
        "Keys": {
            RED: _c(door_key("E7 C"), door_key("E7 B")),
            BLUE: door_key("E7 A")
        },
        "Coins": {
            COIN_3: door_key("E7 C"),
            COIN_4: door_key("E7 C"),
            COIN_5: door_key("E7 A"),
            COIN_6: _c(door_key("E7 C"), door_key("E7 B")),
        },
        # No Coin Blocks
        "Signs": {
            "B": door_key("E7 C")
        },
        # No Bosses
    }
}

# ---------------------------------------------------------------------------
# Main rule-setting function — called from WL3World.set_rules()
# ---------------------------------------------------------------------------

def set_rules(world: "WL3World") -> None:
    from .options import CombinedItems as _CI
    player  = world.player
    mw      = world.multiworld
    ci_mode = int(world.options.combined_items)
    combine_overworld = ci_mode in (_CI.option_overworld, _CI.option_both)
    # combine_in_level  = ci_mode in (_CI.option_in_level,  _CI.option_both) 
    combined = combine_overworld  # legacy alias for the overworld block below
    difficulty = int(world.options.difficulty)
    glitches = int(world.options.minor_glitches)
    hidden_blocks_visible = world.options.hidden_passages_revealed > 0

    # Deep copies of the rules dicts for mutation
    chest_logic = {k: list(v) for k, v in CHEST_RULES.items()} 
    key_logic   = {k: list(v) for k, v in KEY_RULES.items()}
    coin_logic   = {k: list(v) for k, v in COIN_RULES.items()}
    boss_logic = {k: dict(v) for k, v in BOSS_RULES.items()}
    coin_block_logic   = {k: list(v) for k, v in COIN_BLOCK_RULES.items()}
    door_sign_logic   = {k: dict(v) for k, v in DOOR_SIGN_RULES.items()}

    full_logic = {
        "Chests" : chest_logic,
        "Keys": key_logic,
        "Coins": coin_logic,
        "Coin Blocks": coin_block_logic,
        "Signs": door_sign_logic,
        "Bosses": boss_logic
    }

    # Difficulty Constants
    knowledge_checks = 1
    hard_logic = 2
    easy_glitches = 1
    all_glitches = 2
    hidden_passages = (difficulty > knowledge_checks or hidden_blocks_visible)

    # Override some level requirements depending on difficulty
    if difficulty >= knowledge_checks:
        chest_logic["Out of the Woods"][RED] = _o(can_pound_cracked_blocks, _has("Garlic"))
        chest_logic["Out of the Woods"][BLUE] = _c(_o(_c(has_grab_1, has_overalls_1, can_jump_high), can_fly), _has("Gold Magic"))
        chest_logic["The Peaceful Village"][RED] = _o(_c(_o(can_shake_screen, _has("Zombie Form")), _has("Garlic")), _has("Flute"), can_jump_high)
        chest_logic["The Peaceful Village"][GREEN] = _c(_o(_c(_o(can_shake_screen, _has("Zombie Form")), _has("Garlic")), _has("Flute"), can_jump_high), _o(can_pound_cracked_blocks, _has("Zombie Form")))
        chest_logic["The Vast Plain"][RED] = _o(can_pound_cracked_blocks, _has("Zombie Form"))
        chest_logic["Desert Ruins"][BLUE] = _c(has_overalls_1, _o(can_jump_high, has_grab_1), _o(can_pound_solid_blocks, _has("Zombie Form")))
        chest_logic["The Grasslands"][RED] = _c(_o(_has("Magic Seeds"), has_vampire_2), _o(can_pound_cracked_blocks, _has("Zombie Form")))
        chest_logic["The Grasslands"][GREEN] = _c(_o(_has("Flute"), _has("High Jump Boots"), can_fly), has_flippers_1)
        chest_logic["Tower of Revival"][BLUE] = _c(_c(has_golden_eyes, _has("Statue"), can_jump_high), _o(_c(_has("Garlic"), has_grab_2, _has("Spiked Helmet")),_has("Yarn Form")))
        chest_logic["Above the Clouds"][RED] = _o(_c(_has("High Jump Boots"), _has("Spiked Helmet")), can_bounce)
        chest_logic["Castle of Illusions"][GREEN] = _o(has_grab_1, can_bounce)
        chest_logic["Castle of Illusions"][BLUE] = _o(has_grab_1, can_bounce)
        chest_logic["The Warped Void"][GREEN] = _o(_c(_has("Warp Removal Apparatus"),_o(has_grab_1,can_fly)),_c(has_key_cards,has_grab_1))
        chest_logic["The East Crater"][BLUE] = _c(_has("Pick Axe"), has_grab_1)
        key_logic["Out of the Woods"][RED] = _o(can_pound_cracked_blocks, _has("Garlic"))
        key_logic["The Peaceful Village"][RED] = None
        key_logic["The Peaceful Village"][GREEN] = _o(_c(_o(can_shake_screen, _has("Zombie Form")), _has("Garlic")), _has("Flute"), can_jump_high)
        key_logic["The Vast Plain"][RED] = _o(can_pound_cracked_blocks, _has("Zombie Form"))
        key_logic["Desert Ruins"][GREEN] = _o(_c(_has("Spiked Helmet"),can_pound_cracked_blocks), _has("Garlic"), _has("Roll Form"))
        key_logic["Beneath the Waves"][RED] = _c(_o(has_flippers_2, can_sink_in_water), has_flippers_1)
        key_logic["The Grasslands"][GREEN] = _o(_has("Flute"), _has("High Jump Boots"), can_fly)
        key_logic["The Big Bridge"][GREEN] = _c(has_flippers_1, _o(can_pound_cracked_blocks, _has("Zombie Form")), _o(has_grab_1, can_shake_screen, can_fly, _has("Roll Form")))
        key_logic["The Big Bridge"][BLUE] = _c(_o(has_flippers_1, has_grab_1), _o(_has("Garlic"), can_fly))
        key_logic["Castle of Illusions"][RED] = _o(_c(_o(_c(has_grab_1, has_sun_medallion), has_grab_2), _o(can_shake_screen, _has("High Jump Boots"))), can_bounce)
        key_logic["Castle of Illusions"][BLUE] = _c(_o(_has("Castle Brick"), has_vampire_2), can_pound_cracked_blocks, _o(has_grab_1, can_fly, _c(_has("Zombie Form"),can_bounce)))
        key_logic["The Warped Void"][GREEN] = _o(_c(_has("Warp Removal Apparatus"),_o(has_grab_1,can_bounce)),_c(has_key_cards,has_grab_1))
        key_logic["The East Crater"][BLUE] = _c(_has("Pick Axe"), has_grab_1)
        coin_logic["Out of the Woods"][COIN_1] = _o(_c(_has("High Jump Boots"), has_grab_1), can_fly)
        coin_logic["Out of the Woods"][COIN_7] = _o(can_pound_cracked_blocks, _has("Garlic"))
        coin_logic["The Peaceful Village"][COIN_4] = _c(_o(_has("Flute"),can_jump_high),_o(_has("Zombie Form"),can_pound_cracked_blocks))
        coin_logic["The Vast Plain"][COIN_4] = _o(can_pound_cracked_blocks, _has("Zombie Form"))
        coin_logic["Bank of the Wild River"][COIN_5] = _o(_has("Air Pump"),can_fly)
        coin_logic["The Tidal Coast"][COIN_6] = _c(has_grab_1, _o(has_flippers_2, _c(has_flippers_1, _o(_has("Spiked Helmet"), _has("Zombie Form"))), _c(_has("Zombie Form"), can_sink_in_water)))
        coin_logic["Desert Ruins"][COIN_2] = _o(can_pound_cracked_blocks,_has("Garlic"),_c(_has("Zombie Form"),can_jump_high))
        coin_logic["Desert Ruins"][COIN_3] = _c(_o(can_pound_solid_blocks, _has("Zombie Form")), _o(has_grab_1, can_jump_high), has_overalls_1)
        coin_logic["The Volcano's Base"][COIN_5] = None
        coin_logic["A Town in Chaos"][COIN_3] = _o(can_pound_solid_blocks, _c(_has("Spiked Helmet"), can_pound_cracked_blocks))
        coin_logic["A Town in Chaos"][COIN_5] = _c(_o(has_grab_2, can_kill_frogs), _o(_c(can_shake_screen, _has("High Jump Boots")), can_bounce))
        coin_logic["A Town in Chaos"][COIN_8] = _c(_o(has_grab_2, can_kill_frogs), _o(_c(can_shake_screen, _has("High Jump Boots")), _has("Puffy Form"), _has("Bouncy Form")))
        coin_logic["Beneath the Waves"][COIN_5] = _c(has_chemicals,has_flippers_1,_o(_c(can_shake_screen,has_grab_1),has_grab_2,can_pass_spikes,can_fly))
        coin_logic["Beneath the Waves"][COIN_7] = _c(_o(has_flippers_2, _c(has_flippers_1, can_sink_in_water)), _o(_c(has_grab_2, _has("Spiked Helmet")), can_bounce))
        coin_logic["The West Crater"][COIN_2] = _o(_c(_has("Rust Spray"),can_pound_cracked_blocks),_c(_has("Bouncy Form"),_has("Spiked Helmet"),can_fly))
        coin_logic["The Grasslands"][COIN_1] = _o(_has("Flute"), can_fly, _has("High Jump Boots"))
        coin_logic["The Grasslands"][COIN_6] = _o(_has("Flute"), can_fly, _has("High Jump Boots"))
        coin_logic["The Big Bridge"][COIN_8] = _c(_o(has_flippers_1,has_grab_1),_o(_c(_has("Garlic"),_o(can_shake_screen,can_bounce)),can_fly))
        coin_logic["Tower of Revival"][COIN_1] = _c(has_golden_eyes, _has("Garlic"), has_grab_2, _has("Spiked Helmet"), _has("Statue"), can_jump_high)
        coin_logic["Castle of Illusions"][COIN_2] = _o(_c(_o(_c(has_grab_1,has_sun_medallion),has_grab_2),_has("High Jump Boots")), can_bounce)
        coin_logic["Castle of Illusions"][COIN_3] = _o(_c(_o(_c(has_grab_1,has_sun_medallion),has_grab_2),can_shake_screen,_has("High Jump Boots")), can_bounce)  
        coin_logic["Castle of Illusions"][COIN_4] = _o(has_grab_2,can_bounce)
        coin_logic["Castle of Illusions"][COIN_6] = _c(_o(_has("Castle Brick"), has_vampire_2), _o(has_grab_1, can_fly, _has("Zombie Form")))
        coin_logic["Castle of Illusions"][COIN_8] = _c(_o(_has("Castle Brick"), has_vampire_2), _o(has_grab_1, can_fly, _has("Zombie Form")))        
        coin_logic["The Warped Void"][COIN_1] = _o(_c(has_key_cards,has_grab_1),_c(can_fly,_has("Warp Removal Apparatus")))
        coin_logic["The Warped Void"][COIN_4] = _o(_c(_has("Warp Removal Apparatus"),_o(has_grab_1,can_fly)),_c(has_key_cards,has_grab_1))
        coin_logic["The East Crater"][COIN_8] = _c(_has("Pick Axe"))
        coin_logic["The East Crater"][COIN_8] = _c(_has("Pick Axe"), has_grab_1)
        boss_logic["Desert Ruins"]["Yellow Belly"] = _c(_o(can_pound_solid_blocks, _has("Zombie Form")), _o(has_grab_1, can_jump_high), has_overalls_1)
        coin_block_logic["Out of the Woods"][COIN_3] = _o(can_pound_cracked_blocks, _has("Garlic"))
        coin_block_logic["Out of the Woods"][COIN_4] = _o(can_pound_cracked_blocks, _has("Garlic"))
        coin_block_logic["Out of the Woods"][COIN_5] = _o(can_pound_cracked_blocks, _has("Garlic"))
        coin_block_logic["The Vast Plain"][COIN_2] = _o(can_pound_cracked_blocks,_has("Zombie Form"))
        coin_block_logic["A Town in Chaos"][COIN_1] = _c(_o(has_grab_2,can_kill_frogs),_o(can_shake_screen,can_fly))
        coin_block_logic["A Town in Chaos"][COIN_2] = _c(_o(has_grab_2,can_kill_frogs),_o(_c(can_shake_screen,_has("High Jump Boots")),can_bounce))
        coin_block_logic["The Grasslands"][COIN_3] = _c(_o(_has("Magic Seeds"), has_vampire_2), _o(can_pound_cracked_blocks, _has("Zombie Form")))

    if difficulty >= hard_logic:
        chest_logic["Out of the Woods"][GREEN] = _o(has_storm_pouch,can_fly)
        chest_logic["Beneath the Waves"][RED] = has_flippers_1
        chest_logic["Beneath the Waves"][GREEN] = _c(has_flippers_1,_o(has_grab_1,_has("Yarn Form"),_has("Roll Form")))
        chest_logic["Beneath the Waves"][BLUE] = _c(has_flippers_1,_o(has_grab_1,_has("Fat Form")))
        key_logic["The Volcano's Base"][RED] = _o(_has("Truck Wheel"),_has("Flat Form"),can_fly)
        key_logic["A Town in Chaos"][GREEN] = _c(_o(can_kill_frogs,has_grab_2),_o(_c(can_shake_screen, can_jump_high),can_bounce))
        key_logic["Above the Clouds"][RED] = _o(_c(_has("High Jump Boots"),has_grab_1),can_bounce)
        key_logic["The East Crater"][GREY] = _o(has_grab_1,_has("Zombie Form"))
        key_logic["The Frigid Sea"][RED] = _o(has_grab_1,can_bounce)
        coin_logic["Out of the Woods"][COIN_4] = _o(has_flippers_2, has_storm_pouch, can_fly)
        coin_logic["The Pool of Rain"][COIN_6] = _c(has_flippers_1,_has("Spiked Helmet"))
        coin_logic["The Pool of Rain"][COIN_7] = _c(has_flippers_1,_has("Spiked Helmet"))
        coin_logic["The Frigid Sea"][COIN_4] = _o(has_grab_1,can_bounce)      
        coin_logic["The Frigid Sea"][COIN_6] = _c(_has("Scepter"),has_flippers_1,_has("Spiked Helmet"))    
        coin_logic["The Warped Void"][COIN_7] = _o(_c(has_key_cards, has_grab_1,_has("Spiked Helmet")),_c(_has("Warp Removal Apparatus"), can_fly))
        coin_logic["The Warped Void"][COIN_8] = _o(_c(has_key_cards, has_grab_1,_has("Spiked Helmet")),_c(_has("Warp Removal Apparatus"), can_fly))

    # Override some level requirements if glitches are in logic (overwrites difficulty options, we assume glitched players can do most tricks)
    if glitches >= easy_glitches:
        chest_logic["Bank of the Wild River"][GREEN] = _o(has_flippers_2,_has("Flat Form"),_c(has_flippers_1,_has("Roll Form")))
        chest_logic["The Tidal Coast"][RED] = _c(_o(has_flippers_1,_has("Flat Form")), has_grab_1)
        chest_logic["The Tidal Coast"][BLUE] = _c(_has("Garlic"),_o(_c(has_flippers_1,_has("Sapling of Growth")),_has("Flat Form")))
        chest_logic["Sea Turtle Rocks"][GREY] = _c(can_pound_cracked_blocks,_has("Spiked Helmet"),_o(has_flippers_1,_c(can_fly,_has("Flat Form"))))
        chest_logic["Sea Turtle Rocks"][RED] = _c(_has("Scepter"), can_pound_cracked_blocks, _o(has_flippers_1,_has("Flat Form")))
        chest_logic["The Pool of Rain"][BLUE] = _c(_o(has_flippers_1,_has("Flat Form")),_has("Air Pump"))
        chest_logic["Beneath the Waves"][GREY] = _o(has_flippers_1,_has("Flat Form"))
        chest_logic["Beneath the Waves"][RED] = _c(_o(has_flippers_1,_has("Flat Form")),_o(_has("High Jump Boots"),can_fly))
        chest_logic["Beneath the Waves"][GREEN] = _c(_o(has_flippers_1,_has("Flat Form")),_o(has_grab_1,_has("Yarn Form"),_c(_has("Flat Form"),_has("Spiked Helmet"))),_o(_has("High Jump Boots"),can_fly))
        chest_logic["Beneath the Waves"][BLUE] = _c(_o(has_flippers_1,_has("Flat Form")),_o(has_grab_1,_has("Fat Form")),_o(_has("High Jump Boots"),can_fly))
        chest_logic["The Grasslands"][GREEN] = _o(_c(_o(_has("Flute"),can_fly,_has("High Jump Boots")),_o(has_flippers_1,_c(_has("Flat Form"),_has("Puffy Form")))))
        chest_logic["The Big Bridge"][RED] = _c(_o(has_flippers_1,_has("Flat Form")),_o(can_pound_cracked_blocks,_has("Zombie Form")))
        chest_logic["The Big Bridge"][BLUE] = _c(_has("Scepter"),_o(_has("Flat Form"),has_flippers_1),_o(_c(_has("Garlic"),_has("Spiked Helmet")),_has("Puffy Form")))
        chest_logic["The Steep Canyon"][GREEN] = _c(_has("Foot of Stone"),_o(has_flippers_2,_has("Flat Form"),_c(_has("Roll Form"),has_flippers_1)),_o(can_shake_screen,can_fly))
        chest_logic["The Steep Canyon"][BLUE] = _c(_has("Rust Spray"), _o(can_pound_cracked_blocks, _has("Zombie Form"), _c(_has("Flat Form"), _has("Spiked Helmet"))))
        chest_logic["Cave of Flames"][BLUE] = _c(_o(_has("Rust Spray"),_c(_has("Flat Form"),_has("Bouncy Form"))),_o(_c(has_grab_1,_has("High Jump Boots")),can_bounce))
        chest_logic["Above the Clouds"][BLUE] = _c(_has("Scissors"),_has("Full Moon Gong"),_o(_c(_has("High Jump Boots"),can_shake_screen,has_grab_1),_c(can_jump_high,_has("Flat Form"),_has("Spiked Helmet"))))
        chest_logic["The Stagnant Swamp"][RED] = _c(_has("Foot of Stone"),_o(has_overalls_1,has_vampire_2,_c(has_flippers_2, _has("High Jump Boots")),_c(_has("Flat Form"),_has("Puffy Form"))))
        chest_logic["The Frigid Sea"][GREEN] = _c(_has("Scepter"),_o(has_flippers_1,_has("Flat Form")))
        chest_logic["The Frigid Sea"][BLUE] = _o(has_sun_medallion,has_flippers_2,_has("Flat Form"))
        key_logic["Desert Ruins"][GREEN] = _o(_c(_has("Spiked Helmet"), _o(can_pound_cracked_blocks, _has("Flat Form"))))
        key_logic["Bank of the Wild River"][GREEN] = _o(has_flippers_2,_has("Flat Form"),_c(has_flippers_1,_has("Roll Form")))
        key_logic["The Tidal Coast"][BLUE] = _c(_has("Garlic"),_o(_c(has_flippers_1,_has("Sapling of Growth")),_has("Flat Form")))
        key_logic["Sea Turtle Rocks"][RED] = _c(_has("Scepter"), can_pound_cracked_blocks, _o(has_flippers_1,_has("Flat Form")))
        key_logic["The Volcano's Base"][GREEN] = _c(_o(_has("Truck Wheel"), can_fly), _o(has_flippers_1,_has("Flat Form")))
        key_logic["The Volcano's Base"][BLUE] = _c(_o(_has("Foot of Stone"),_has("Roll Form"),_c(_has("Flat Form"),_has("Spiked Helmet"))),_o(_has("Flat Form"),has_flippers_2,_c(has_flippers_1,_o(_has("Spiked Helmet"),_has("Roll Form")))))
        key_logic["The Pool of Rain"][BLUE] = _c(_o(has_flippers_1,_has("Flat Form")),_has("Air Pump"))
        key_logic["Beneath the Waves"][BLUE] = _c(_o(has_flippers_1,_has("Flat Form")), has_chemicals)
        key_logic["The Big Bridge"][RED] = _c(_o(has_flippers_1,_has("Flat Form")),_o(can_pound_cracked_blocks,_has("Zombie Form")))
        key_logic["The Big Bridge"][GREEN] = _c(_o(has_flippers_1,_has("Flat Form")),has_grab_1,_o(can_pound_cracked_blocks,_has("Zombie Form")))
        key_logic["The Big Bridge"][BLUE] = _c(_o(has_flippers_1,_has("Flat Form")), _o(_has("Garlic"), can_fly))
        key_logic["The Steep Canyon"][GREEN] = _c(_has("Foot of Stone"),_o(has_flippers_2,_has("Flat Form"),_c(_has("Roll Form"),has_flippers_1)),_o(can_shake_screen,can_fly))
        key_logic["The Steep Canyon"][BLUE] = _c(_has("Rust Spray"), _o(can_pound_cracked_blocks, _has("Zombie Form"), _c(_has("Flat Form"), _has("Spiked Helmet"))))
        key_logic["Cave of Flames"][GREY] = _o(has_grab_1, _has("Roll Form"),_c(_has("Flat Form"), _has("Spiked Helmet")))
        key_logic["Cave of Flames"][BLUE] = _c(_o(_has("Rust Spray"),_c(_has("Flat Form"),_has("Bouncy Form"))),_o(_c(has_grab_1,_has("High Jump Boots")),can_bounce))
        key_logic["The Frigid Sea"][GREEN] = _c(_has("Scepter"),_o(has_flippers_1,_has("Flat Form")))
        key_logic["The Frigid Sea"][BLUE] = _o(has_sun_medallion,has_flippers_2,_has("Flat Form"))
        key_logic["The East Crater"][RED] = _c(_o(can_pass_through_fire), _o(_has("Zombie Form"), has_grab_1),_o(_c(has_grab_1, _o(can_pound_cracked_blocks)), _has("Zombie Form"), _c(_has("Flat Form"),_has("Spiked Helmet"))))
        # Coins are 0 indexed, so one less than their counterparts on the level maps
        coin_logic["Out of the Woods"][COIN_4] = _o(has_flippers_2,_c(has_storm_pouch,_has("High Jump Boots")),can_fly,_has("Flat Form"))
        coin_logic["The Peaceful Village"][COIN_2] = _o(_c(can_pound_large_solid_blocks,_has("Spiked Helmet")),_c(_has("Roll Form"),_o(_has("Fat Form"),_has("Snowman Form"))))
        coin_logic["The Vast Plain"][COIN_5] = _o(has_flippers_1,_has("Zombie Form"),_has("Flat Form"))
        coin_logic["Bank of the Wild River"][COIN_1] = _o(has_flippers_1,can_fly,_has("Flat Form"))
        coin_logic["Bank of the Wild River"][COIN_2] = _o(has_flippers_2,_has("Flat Form"),_c(has_flippers_1,_has("Roll Form")))
        coin_logic["Bank of the Wild River"][COIN_3] = _o(has_flippers_2,_has("Flat Form"),_c(has_flippers_1,_has("Roll Form")))
        coin_logic["Bank of the Wild River"][COIN_4] = _o(has_flippers_2,_has("Flat Form"),_c(has_flippers_1,_has("Roll Form")))
        coin_logic["The Tidal Coast"][COIN_5] = _c(_o(has_flippers_1,_has("Flat Form")), has_grab_1)
        coin_logic["The Tidal Coast"][COIN_6] = _c(_o(_c(has_flippers_1,_o(_has("Spiked Helmet"),_has("Roll Form"))),_has("Flat Form")),has_grab_1)
        coin_logic["The Tidal Coast"][COIN_7] = _c(_has("Garlic"),_o(_c(has_flippers_1,_has("Sapling of Growth")),_has("Flat Form")))
        coin_logic["The Tidal Coast"][COIN_8] = _c(_has("Garlic"),_o(_c(has_flippers_1,_has("Sapling of Growth")),_has("Flat Form")))
        coin_logic["Desert Ruins"][COIN_3] = _c(_o(can_pound_solid_blocks, _has("Zombie Form")), _o(has_grab_1, can_bounce), _o(has_overalls_1,_c(_has("Spiked Helmet"), _has("Flat Form"))))
        coin_logic["The Volcano's Base"][COIN_8] = _c(_o(_has("Foot of Stone"),_has("Roll Form"),_c(_has("Flat Form"),_has("Spiked Helmet"))),_o(_has("Flat Form"),has_flippers_1))
        coin_logic["The Pool of Rain"][COIN_2] = _o(has_flippers_1,_has("Flat Form"))
        coin_logic["The Pool of Rain"][COIN_3] = _o(has_flippers_2,_has("Flat Form"),_c(_has("Roll Form"),has_flippers_1))
        coin_logic["The Pool of Rain"][COIN_8] = _c(_o(has_flippers_1,_has("Flat Form")),_has("Air Pump"))
        coin_logic["Beneath the Waves"][COIN_5] = _c(has_chemicals,_o(has_flippers_1,_has("Flat Form")),_o(has_grab_2,can_pass_spikes,can_fly))
        coin_logic["Sea Turtle Rocks"][COIN_5] = _c(can_pound_cracked_blocks,_has("Spiked Helmet"),_o(has_flippers_1,_c(can_fly,_has("Flat Form"))))
        coin_logic["The Big Bridge"][COIN_1] = _o(has_grab_1,_c(_o(has_flippers_1,_has("Flat Form")),can_bounce))
        coin_logic["The Big Bridge"][COIN_3] = _c(_o(can_pound_cracked_blocks,_has("Zombie Form")),_o(has_flippers_1,_has("Flat Form")))
        coin_logic["The Big Bridge"][COIN_4] = _c(_o(can_pound_cracked_blocks,_has("Zombie Form")),_o(has_flippers_1,_has("Flat Form")))
        coin_logic["The Big Bridge"][COIN_5] = _c(_has("Scepter"),_o(has_flippers_1,_has("Flat Form")))
        coin_logic["The Big Bridge"][COIN_6] = _c(_has("Scepter"),_o(_has("Flat Form"),has_flippers_1),_o(_c(_has("Garlic"),_has("Spiked Helmet")),_has("Puffy Form")))
        coin_logic["The Big Bridge"][COIN_7] = _c(_o(has_flippers_1,_has("Flat Form")),_o(can_pound_cracked_blocks,_has("Zombie Form")),_o(can_shake_screen,can_fly))
        coin_logic["The Big Bridge"][COIN_8] = _c(_o(has_flippers_1,_has("Flat Form")),_o(_c(_has("Garlic"),_o(can_shake_screen,can_bounce)),can_fly))
        coin_logic["The Steep Canyon"][COIN_4] = _c(_has("Foot of Stone"),_o(has_flippers_2,_has("Flat Form"),_c(_has("Roll Form"),has_flippers_1)),_o(can_shake_screen,can_fly))
        coin_logic["The Steep Canyon"][COIN_5] = _c(_has("Foot of Stone"),_o(has_flippers_2,_has("Flat Form"),_c(_has("Roll Form"),has_flippers_1)),_o(can_shake_screen,can_fly))
        coin_logic["The Steep Canyon"][COIN_6] = _c(_has("Foot of Stone"),_o(has_flippers_2,_has("Flat Form"),_c(_has("Roll Form"),has_flippers_1)),_o(can_shake_screen,can_fly))
        coin_logic["The Steep Canyon"][COIN_7] = _c(_has("Rust Spray"), _o(can_pound_cracked_blocks, _has("Zombie Form"), _c(_has("Flat Form"), _has("Spiked Helmet"))))
        coin_logic["Cave of Flames"][COIN_6] = _c(_o(_has("Rust Spray"),_c(_has("Flat Form"),_has("Bouncy Form"))),can_pound_cracked_blocks,has_grab_1,can_jump_high)
        coin_logic["Cave of Flames"][COIN_7] = _c(_o(_has("Rust Spray"),_c(_has("Flat Form"),_has("Bouncy Form"))),can_pound_cracked_blocks,has_grab_1,can_jump_high)
        coin_logic["Cave of Flames"][COIN_8] = _c(_o(_has("Rust Spray"),_c(_has("Flat Form"),_has("Bouncy Form"))),can_pound_cracked_blocks,_o(_c(has_grab_1,_has("High Jump Boots")),can_bounce))
        coin_logic["The Frigid Sea"][COIN_2] = _o(has_sun_medallion,has_flippers_2,_has("Flat Form"),_c(_has("Roll Form"),has_flippers_1))
        coin_logic["The Frigid Sea"][COIN_5] = _c(_has("Scepter"),_o(has_flippers_1,_has("Flat Form")))
        coin_logic["The Frigid Sea"][COIN_6] = _c(_has("Scepter"),_o(has_flippers_1,_has("Flat Form")),_has("Spiked Helmet"),_has("High Jump Boots"))
        coin_logic["The Frigid Sea"][COIN_7] = _c(_has("Scepter"),_o(has_flippers_1,_has("Flat Form")))
        coin_logic["The Frigid Sea"][COIN_8] = _o(has_sun_medallion,has_flippers_2,_has("Flat Form"))
        coin_block_logic["The Volcano's Base"][COIN_3] = _c(_o(_has("Foot of Stone"),_has("Roll Form"),_c(_has("Flat Form"),_has("Spiked Helmet"))),_o(_has("Flat Form"),has_flippers_1),has_grab_1)
        coin_block_logic["A Town in Chaos"][COIN_2] = _c(_o(has_grab_2,can_kill_frogs),_o(_c(can_shake_screen,_has("High Jump Boots")),can_bounce,_c(_has("Flat Form"),_has("Spiked Helmet"))))
        coin_block_logic["Beneath the Waves"][COIN_2] = _c(_o(has_flippers_1,_has("Flat Form")), has_chemicals)
    if glitches >= all_glitches:
        chest_logic["The Peaceful Village"][RED] = None
        chest_logic["The Peaceful Village"][GREEN] = _o(can_pound_cracked_blocks,_has("Zombie Form"))
        chest_logic["The Tidal Coast"][GREEN] = None
        chest_logic["The Grasslands"][BLUE] = None
        chest_logic["A Town in Chaos"][GREEN] = _c(_o(has_grab_2,can_kill_frogs),_o(can_shake_screen,can_bounce))
        chest_logic["Castle of Illusions"][GREY] = None
        chest_logic["The East Crater"][RED] = _c(can_pass_through_fire,_o(_c(has_grab_1,has_overalls_1),_has("Fire Form")))
        key_logic["Out of the Woods"][GREEN] = None
        key_logic["The Peaceful Village"][RED] = None
        key_logic["The Peaceful Village"][GREEN] = None
        key_logic["The Grasslands"][BLUE] = None
        key_logic["A Town in Chaos"][GREEN] = _c(_o(has_grab_2,can_kill_frogs),_o(can_shake_screen,_has("Spiked Helmet"),can_fly),_has("High Jump Boots"))
        key_logic["Cave of Flames"][RED] = None
        key_logic["Castle of Illusions"][RED] = _o(can_shake_screen,can_jump_high)
        # Coins are 0 indexed, so one less than their counterparts on the level maps
        coin_logic["The Peaceful Village"][COIN_4] = _o(_has("Zombie Form"),can_pound_cracked_blocks)
        coin_logic["The Peaceful Village"][COIN_5] = None
        coin_logic["The Peaceful Village"][COIN_4] = _o(_has("Zombie Form"),can_pound_cracked_blocks)
        coin_logic["Castle of Illusions"][COIN_2] = can_jump_high
        coin_logic["Castle of Illusions"][COIN_3] = _o(can_jump_high,can_shake_screen)
    if glitches >= easy_glitches and difficulty >= knowledge_checks:
        key_logic["Desert Ruins"][GREEN] = _o(_c(_has("Spiked Helmet"), _o(can_pound_cracked_blocks, _has("Flat Form"))), _has("Garlic"), _has("Roll Form"))
        chest_logic["The Big Bridge"][GREEN] = _c(_o(has_flippers_1,_has("Flat Form")),_o(has_grab_1,can_fly,can_shake_screen),_o(can_pound_cracked_blocks,_has("Zombie Form")))
        key_logic["The Big Bridge"][BLUE] = _c(_o(has_flippers_1,_has("Flat Form"),has_grab_1), _o(_has("Garlic"), can_fly))
        coin_logic["The Big Bridge"][COIN_8] = _c(_o(has_flippers_1,_has("Flat Form"),has_grab_1),_o(_c(_has("Garlic"),_o(can_shake_screen,can_bounce)),can_fly))
        coin_logic["Beneath the Waves"][COIN_5] = _c(has_chemicals,_o(has_flippers_1,_has("Flat Form")),_o(_c(can_shake_screen,has_grab_1),has_grab_2,can_pass_spikes,can_fly))  
        coin_block_logic["The Volcano's Base"][COIN_3] = _c(_o(_has("Foot of Stone"),_has("Roll Form"),_c(_has("Flat Form"),_has("Spiked Helmet"))),_o(_has("Flat Form"),has_flippers_1))
    if glitches >= easy_glitches and difficulty >= hard_logic:
        coin_logic["Out of the Woods"][COIN_4] = _o(has_flippers_2,has_storm_pouch,can_fly,_has("Flat Form"))
        chest_logic["Beneath the Waves"][RED] = _c(_o(has_flippers_1,_has("Flat Form")))
        chest_logic["Beneath the Waves"][GREEN] = _c(_o(has_flippers_1,_has("Flat Form")),_o(has_grab_1,_has("Yarn Form"),_c(_has("Flat Form"),_has("Spiked Helmet"))))
        chest_logic["Beneath the Waves"][BLUE] = _c(_o(has_flippers_1,_has("Flat Form")),_o(has_grab_1,_has("Fat Form")))

    #If there's an easier way to write these loops my half-asleep brain can't think of it
    if world.options.enemizer:
        already_changed = set()
        for level in TRANSFORMATION_RULES:
            if difficulty >= hard_logic and "Hard Logic" in TRANSFORMATION_RULES[level]:
                if glitches >= all_glitches and "All Glitches" in TRANSFORMATION_RULES[level]["Hard Logic"]:
                    for category, item in TRANSFORMATION_RULES[level]["Hard Logic"]["All Glitches"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = TRANSFORMATION_RULES[level]["Hard Logic"]["All Glitches"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                if glitches >= easy_glitches and "Easy Glitches" in TRANSFORMATION_RULES[level]["Hard Logic"]:
                    for category, item in TRANSFORMATION_RULES[level]["Hard Logic"]["Easy Glitches"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = TRANSFORMATION_RULES[level]["Hard Logic"]["Easy Glitches"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
            if difficulty >= knowledge_checks and "Other Knowledge Check Logic" in TRANSFORMATION_RULES[level]:
                if glitches >= all_glitches and "All Glitches" in TRANSFORMATION_RULES[level]["Other Knowledge Check Logic"]:
                    for category, item in TRANSFORMATION_RULES[level]["Other Knowledge Check Logic"]["All Glitches"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = TRANSFORMATION_RULES[level]["Other Knowledge Check Logic"]["All Glitches"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                if glitches >= easy_glitches and "Easy Glitches" in TRANSFORMATION_RULES[level]["Other Knowledge Check Logic"]:
                    for category, item in TRANSFORMATION_RULES[level]["Other Knowledge Check Logic"]["Easy Glitches"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = TRANSFORMATION_RULES[level]["Other Knowledge Check Logic"]["Easy Glitches"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
            if hidden_passages and "Hidden Passages" in TRANSFORMATION_RULES[level]:
                if glitches >= all_glitches and "All Glitches" in TRANSFORMATION_RULES[level]["Hidden Passages"]:
                    for category, item in TRANSFORMATION_RULES[level]["Hidden Passages"]["All Glitches"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = TRANSFORMATION_RULES[level]["Hidden Passages"]["All Glitches"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                if glitches >= easy_glitches and "Easy Glitches" in TRANSFORMATION_RULES[level]["Hidden Passages"]:
                    for category, item in TRANSFORMATION_RULES[level]["Hidden Passages"]["Easy Glitches"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = TRANSFORMATION_RULES[level]["Hidden Passages"]["Easy Glitches"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
            if glitches >= all_glitches and "All Glitches" in TRANSFORMATION_RULES[level]:
                if difficulty >= hard_logic and "Hard Logic" in TRANSFORMATION_RULES[level]["All Glitches"]:
                    for category, item in TRANSFORMATION_RULES[level]["All Glitches"]["Hard Logic"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = TRANSFORMATION_RULES[level]["All Glitches"]["Hard Logic"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                if difficulty >= knowledge_checks and "Other Knowledge Check Logic" in TRANSFORMATION_RULES[level]["All Glitches"]:
                    for category, item in TRANSFORMATION_RULES[level]["All Glitches"]["Other Knowledge Check Logic"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = TRANSFORMATION_RULES[level]["All Glitches"]["Other Knowledge Check Logic"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                if hidden_passages and "Hidden Passages" in TRANSFORMATION_RULES[level]["All Glitches"]:
                    for category, item in TRANSFORMATION_RULES[level]["All Glitches"]["Hidden Passages"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = TRANSFORMATION_RULES[level]["All Glitches"]["Hidden Passages"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                for category, item in TRANSFORMATION_RULES[level]["All Glitches"]:
                    if (level, category, item) in already_changed:
                        continue
                    rule = TRANSFORMATION_RULES[level]["All Glitches"][category][item]
                    if item in ITEM_LABELS:
                        add_rule(full_logic[category][level], item, rule)
            if glitches >= easy_glitches and "Easy Glitches" in TRANSFORMATION_RULES[level]:
                if difficulty >= hard_logic and "Hard Logic" in TRANSFORMATION_RULES[level]["Easy Glitches"]:
                    for category, item in TRANSFORMATION_RULES[level]["Easy Glitches"]["Hard Logic"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = TRANSFORMATION_RULES[level]["Easy Glitches"]["Hard Logic"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                if difficulty >= knowledge_checks and "Other Knowledge Check Logic" in TRANSFORMATION_RULES[level]["Easy Glitches"]:
                    for category, item in TRANSFORMATION_RULES[level]["Easy Glitches"]["Other Knowledge Check Logic"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = TRANSFORMATION_RULES[level]["Easy Glitches"]["Other Knowledge Check Logic"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                if hidden_passages and "Hidden Passages" in TRANSFORMATION_RULES[level]["Easy Glitches"]:
                    for category, item in TRANSFORMATION_RULES[level]["Easy Glitches"]["Hidden Passages"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = TRANSFORMATION_RULES[level]["Easy Glitches"]["Hidden Passages"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                for category, item in TRANSFORMATION_RULES[level]["Easy Glitches"]:
                    if (level, category, item) in already_changed:
                        continue
                    rule = TRANSFORMATION_RULES[level]["Easy Glitches"][category][item]
                    if item in ITEM_LABELS:
                        add_rule(full_logic[category][level], item, rule)
            for category, item in TRANSFORMATION_RULES[level]:
                if (level, category, item) in already_changed:
                    continue
                rule = TRANSFORMATION_RULES[level][category][item]
                if item in ITEM_LABELS:
                    add_rule(full_logic[category][level], item, rule)
    if world.options.locked_doors:
        already_changed = set()
        for level in DOOR_RULES:
            if difficulty >= hard_logic and "Hard Logic" in DOOR_RULES[level]:
                if glitches >= all_glitches and "All Glitches" in DOOR_RULES[level]["Hard Logic"]:
                    for category, item in DOOR_RULES[level]["Hard Logic"]["All Glitches"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = DOOR_RULES[level]["Hard Logic"]["All Glitches"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                if glitches >= easy_glitches and "Easy Glitches" in DOOR_RULES[level]["Hard Logic"]:
                    for category, item in DOOR_RULES[level]["Hard Logic"]["Easy Glitches"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = DOOR_RULES[level]["Hard Logic"]["Easy Glitches"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
            if difficulty >= knowledge_checks and "Other Knowledge Check Logic" in DOOR_RULES[level]:
                if glitches >= all_glitches and "All Glitches" in DOOR_RULES[level]["Other Knowledge Check Logic"]:
                    for category, item in DOOR_RULES[level]["Other Knowledge Check Logic"]["All Glitches"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = DOOR_RULES[level]["Other Knowledge Check Logic"]["All Glitches"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                if glitches >= easy_glitches and "Easy Glitches" in DOOR_RULES[level]["Other Knowledge Check Logic"]:
                    for category, item in DOOR_RULES[level]["Other Knowledge Check Logic"]["Easy Glitches"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = DOOR_RULES[level]["Other Knowledge Check Logic"]["Easy Glitches"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
            if hidden_passages and "Hidden Passages" in DOOR_RULES[level]:
                if glitches >= all_glitches and "All Glitches" in DOOR_RULES[level]["Hidden Passages"]:
                    for category, item in DOOR_RULES[level]["Hidden Passages"]["All Glitches"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = DOOR_RULES[level]["Hidden Passages"]["All Glitches"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                if glitches >= easy_glitches and "Easy Glitches" in DOOR_RULES[level]["Hidden Passages"]:
                    for category, item in DOOR_RULES[level]["Hidden Passages"]["Easy Glitches"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = DOOR_RULES[level]["Hidden Passages"]["Easy Glitches"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
            if glitches >= all_glitches and "All Glitches" in DOOR_RULES[level]:
                if difficulty >= hard_logic and "Hard Logic" in DOOR_RULES[level]["All Glitches"]:
                    for category, item in DOOR_RULES[level]["All Glitches"]["Hard Logic"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = DOOR_RULES[level]["All Glitches"]["Hard Logic"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                if difficulty >= knowledge_checks and "Other Knowledge Check Logic" in DOOR_RULES[level]["All Glitches"]:
                    for category, item in DOOR_RULES[level]["All Glitches"]["Other Knowledge Check Logic"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = DOOR_RULES[level]["All Glitches"]["Other Knowledge Check Logic"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                if hidden_passages and "Hidden Passages" in DOOR_RULES[level]["All Glitches"]:
                    for category, item in DOOR_RULES[level]["All Glitches"]["Hidden Passages"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = DOOR_RULES[level]["All Glitches"]["Hidden Passages"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                for category, item in DOOR_RULES[level]["All Glitches"]:
                    if (level, category, item) in already_changed:
                        continue
                    rule = DOOR_RULES[level]["All Glitches"][category][item]
                    if item in ITEM_LABELS:
                        add_rule(full_logic[category][level], item, rule)
            if glitches >= easy_glitches and "Easy Glitches" in DOOR_RULES[level]:
                if difficulty >= hard_logic and "Hard Logic" in DOOR_RULES[level]["Easy Glitches"]:
                    for category, item in DOOR_RULES[level]["Easy Glitches"]["Hard Logic"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = DOOR_RULES[level]["Easy Glitches"]["Hard Logic"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                if difficulty >= knowledge_checks and "Other Knowledge Check Logic" in DOOR_RULES[level]["Easy Glitches"]:
                    for category, item in DOOR_RULES[level]["Easy Glitches"]["Other Knowledge Check Logic"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = DOOR_RULES[level]["Easy Glitches"]["Other Knowledge Check Logic"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                if hidden_passages and "Hidden Passages" in DOOR_RULES[level]["Easy Glitches"]:
                    for category, item in DOOR_RULES[level]["Easy Glitches"]["Hidden Passages"]:
                        if (level, category, item) in already_changed:
                            continue
                        rule = DOOR_RULES[level]["Easy Glitches"]["Hidden Passages"][category][item]
                        if item in ITEM_LABELS:
                            add_rule(full_logic[category][level], item, rule)
                for category, item in DOOR_RULES[level]["Easy Glitches"]:
                    if (level, category, item) in already_changed:
                        continue
                    rule = DOOR_RULES[level]["Easy Glitches"][category][item]
                    if item in ITEM_LABELS:
                        add_rule(full_logic[category][level], item, rule)
            for category, item in DOOR_RULES[level]:
                if (level, category, item) in already_changed:
                    continue
                rule = DOOR_RULES[level][category][item]
                if item in ITEM_LABELS:
                    add_rule(full_logic[category][level], item, rule)

    # Builds position-indexed predicate list, then route each level's rule
    # through the entrance-shuffle map. LEVEL_RULES is already ordered by
    # vanilla owlevel (0..24) so `list(LEVEL_RULES.values())[pos]` is the
    # predicate for position. Append None at index 25 for the
    # Temple slot (unlocked from the start).

    position_predicates = list(LEVEL_RULES.values()) + [None]
    if combined:
        # Combined-mode overrides apply POSITION-first
        for pos_idx, combined_pred in (
            (6, unlock_w1c), (7, unlock_w2c),
            (11, unlock_w6_e4c), (12, unlock_s1c),
            (14, unlock_s3c), (15, unlock_s4c),
            (19, unlock_e2c), (20, unlock_e3c),
            (21, unlock_w6_e4c),
        ):
            position_predicates[pos_idx] = combined_pred

    # For each level (by its vanilla owlevel index), find the position
    # that shuffles TO it and inherit that position's predicate. Identity
    # entrance_map (when shuffle is off) reproduces vanilla LEVEL_RULES.
    level_names = list(LEVEL_RULES.keys())
    entrance_map = getattr(world, "entrance_map", list(range(26)))
    level_rules = {}
    for target_idx, level_name in enumerate(level_names):
        pos = entrance_map.index(target_idx)
        level_rules[level_name] = position_predicates[pos]

    ks = world.options.key_shuffle
    keysanity = (ks != KeyShuffle.option_vanilla)

    for loc_name, loc_data in LOCATION_TABLE.items():
        level_rule  = level_rules.get(loc_data.level_name)
        chest_rules = chest_logic.get(loc_data.level_name)
        chest_rule  = chest_rules[loc_data.color_index] if chest_rules else None

        if keysanity:
            # Keysanity: chests require the matching key item (separate from key access)
            # If the level is keyringed, a single Keyring item stands in for all 4 keys.
            key_item = f"{loc_data.level_name} {COLOR_NAMES[loc_data.color_index]} Key"
            keyringed = getattr(world, "keyringed_level_names", set())
            if loc_data.level_name in keyringed:
                keyring_item = f"{loc_data.level_name} Keyring"
                key_item_rule = _o(_has(key_item), _has(keyring_item))
            else:
                key_item_rule = _has(key_item)
            chest_rule = _c(chest_rule, key_item_rule) if chest_rule is not None else key_item_rule
        else:
            # Vanilla: combine key access + chest access (must reach both in same level)
            key_rules = key_logic.get(loc_data.level_name)
            key_rule = key_rules[loc_data.color_index] if key_rules else None
            if key_rule is not None:
                chest_rule = _c(chest_rule, key_rule) if chest_rule is not None else key_rule

        if level_rule is not None and chest_rule is not None:
            mw.get_location(loc_name, player).access_rule = \
                lambda state, lr=level_rule, cr=chest_rule: lr(state, player) and cr(state, player)
        elif level_rule is not None:
            mw.get_location(loc_name, player).access_rule = \
                lambda state, r=level_rule: r(state, player)
        elif chest_rule is not None:
            mw.get_location(loc_name, player).access_rule = \
                lambda state, r=chest_rule: r(state, player)

    # Key locations — excluded in vanilla, in logic for simple & full.
    if ks == KeyShuffle.option_vanilla:
        for loc_name in KEY_LOCATION_TABLE:
            mw.get_location(loc_name, player).progress_type = LocationProgressType.EXCLUDED
    else:
        for loc_name, loc_data in KEY_LOCATION_TABLE.items():
            level_rule = level_rules.get(loc_data.level_name)
            key_rules  = key_logic.get(loc_data.level_name)
            key_rule   = key_rules[loc_data.color_index] if key_rules else None

            if level_rule is not None and key_rule is not None:
                mw.get_location(loc_name, player).access_rule = \
                    lambda state, lr=level_rule, kr=key_rule: lr(state, player) and kr(state, player)
            elif level_rule is not None:
                mw.get_location(loc_name, player).access_rule = \
                    lambda state, r=level_rule: r(state, player)
            elif key_rule is not None:
                mw.get_location(loc_name, player).access_rule = \
                    lambda state, r=key_rule: r(state, player)

    # Coin locations (coinsanity) — gated by level entry AND any per-coin
    # ability requirements from COIN_RULES (e.g. flippers_2 for an underwater
    # coin). Coins don't need keys (they respawn each level visit), so we
    # combine just the two rule sources, mirroring the key location wiring.
    if world.options.bigcoinsanity:
        for loc_name, loc_data in COIN_LOCATION_TABLE.items():
            level_rule = level_rules.get(loc_data.level_name)
            coin_rules_for_level = coin_logic.get(loc_data.level_name)
            coin_rule = coin_rules_for_level[loc_data.coin_index] if coin_rules_for_level else None

            if level_rule is not None and coin_rule is not None:
                mw.get_location(loc_name, player).access_rule = \
                    lambda state, lr=level_rule, cr=coin_rule: lr(state, player) and cr(state, player)
            elif level_rule is not None:
                mw.get_location(loc_name, player).access_rule = \
                    lambda state, r=level_rule: r(state, player)
            elif coin_rule is not None:
                mw.get_location(loc_name, player).access_rule = \
                    lambda state, r=coin_rule: r(state, player)

    # Coin Blocksanity — gated by level entry only for now. Each of the 44
    # blocks' exact in-room reachability (whether it needs a specific
    # breaking ability, flight, swimming, etc. beyond "the level is
    # accessible") is left to logic refinement later — same deferred
    # split as the rest of this project's detailed per-location rules.
    if world.options.coin_blocksanity:
        from .locations import COIN_BLOCK_LOCATION_TABLE
        for loc_name, loc_data in COIN_BLOCK_LOCATION_TABLE.items():
            level_rule = level_rules.get(loc_data.level_name)
            coin_block_rules_for_level = coin_block_logic.get(loc_data.level_name)
            coin_block_rule = coin_block_rules_for_level[loc_data.block_index] if coin_block_rules_for_level else None
            if level_rule is not None and coin_block_rule is not None:
                mw.get_location(loc_name, player).access_rule = \
                    lambda state, lr=level_rule, cbr=coin_block_rule: lr(state, player) and cbr(state, player)
            elif level_rule is not None:
                mw.get_location(loc_name, player).access_rule = \
                    lambda state, r=level_rule: r(state, player)
            elif coin_block_rule is not None:
                mw.get_location(loc_name, player).access_rule = \
                    lambda state, r=coin_block_rule: r(state, player)

    if world.options.locked_doors:
        from .locations import DOOR_SIGN_LOCATION_TABLE
        for loc_name, loc_data in DOOR_SIGN_LOCATION_TABLE.items():
            level_rule = level_rules.get(loc_data.level_name)
            sign_rules_for_level = door_sign_logic.get(loc_data.level_name)
            sign_rule = sign_rules_for_level.get(loc_data.letter) if sign_rules_for_level else None
            if level_rule is not None and sign_rule is not None:
                mw.get_location(loc_name, player).access_rule = \
                    lambda state, lr=level_rule, sr=sign_rule: lr(state, player) and sr(state, player)
            elif level_rule is not None:
                mw.get_location(loc_name, player).access_rule = \
                    lambda state, r=level_rule: r(state, player)
            elif sign_rule is not None:
                mw.get_location(loc_name, player).access_rule = \
                    lambda state, r=sign_rule: r(state, player)
    #locked_doors = bool(world.options.locked_doors)  # off: no signs, no door rules
    # Door signposts stand outside their door: reachable with the level,
    # unless the door is deeper in, where its sign takes the rule of a
    # location behind that door (set above; the door rules come below), or
    # the level's plus the chest logic of the chest behind it (not its key)
    # and any door key on the way there.
    #from .locations import DOOR_SIGN_LOCATION_TABLE
    #sign_rule_from = {
    #    "The Peaceful Village - Door F Sign": "The Peaceful Village - Green Key",
    #}
    #sign_chest_area = {
    #    "The Vast Plain - Door A Sign": (GREEN, None),
    #    "The Vast Plain - Door B Sign": (BLUE, None),
    #    "Bank of the Wild River - Door F Sign": (GREEN, None),
    #    "Bank of the Wild River - Door G Sign": (GREEN, "N4 - Door F Key"),
    #    "Forest of Fear - Door C Sign": (GREEN, None),
    #    "Forest of Fear - Door B Sign": (RED, "E7 - Door C Key"),
    #    "Castle of Illusions - Door F Sign": (GREEN, "E3 - Door C Key"),
    #    "Castle of Illusions - Door E Sign": (BLUE, "E3 - Door D Key"),
    #    "The Frigid Sea - Door B Sign": (GREEN, None),
    #    "The Frigid Sea - Door E Sign": (GREEN, "E2 - Door B Key"),
    #    # in the water before their doors: the swim there is the chest's
    #    "The Tidal Coast - Door D Sign": (RED, None),
    #    "The Tidal Coast - Door E Sign": (BLUE, "N5 - Door A Key"),
    #    # E5 card room (reached like the blue chest, through K)
    ##     "The Warped Void - Door K Sign": (blue, "E5 - Door B Key"),
    ##     "The Warped Void - Door L Sign": (blue, "E5 - Door B Key"),
    ##     "The Warped Void - Door M Sign": (blue, "E5 - Door B Key"),
    #}
    ## A-D's signposts are out when their door is: breaking in is what their
    ## room's own logic asks for first.
    ## signposts past another locked door: the level plus those keys
    #sign_needs_keys = {
    #    "Out of the Woods - Door B Sign": _o(_has("Zombie Form"), has_overalls_1),
    #    "The Peaceful Village - Door E Sign": _o(can_jump_high, _has("Flute")),
    #    "The Peaceful Village - Door D Sign": _o(can_jump_high, _has("Flute")),
    #    "The Tidal Coast - Door H Sign": _has("N5 - Door B Key"),
    #    "The Tidal Coast - Door F Sign": _c(_has("N5 - Door B Key"), _o(_has("N5 - Door H Key"), _c(_has("N5 - Door I Key"), can_fly))),
    #    "The Tidal Coast - Door I Sign": _c(_has("N5 - Door B Key"), _o(_c(_has("N5 - Door H Key"), _has("N5 - Door F Key")), can_fly)),
    #    # B's door is only there once the Scepter clears the water; G's
    #    # signpost is in the dark room, past C, where the door wants the scope
    #    "Sea Turtle Rocks - Door C Sign": _has("Scepter"),
    #    "Sea Turtle Rocks - Door D Sign": _c(_has("N6 - Door A Key"), _has("Night Vision Scope"), can_pound_solid_blocks, can_jump_high),
    #    "The Volcano's Base - Door C Sign": _has("W2 - Door A Key"),
    #    "The Volcano's Base - Door D Sign": _has("W2 - Door A Key"),
    #    "The Pool of Rain - Door A Sign": has_flippers_1,
    #    "The Pool of Rain - Door E Sign": _c(_has("W3 - Door A Key"), has_flippers_1),
    #    "A Town in Chaos - Door D Sign": _has("W4 - Door B Key"),
    #    "A Town in Chaos - Door G Sign": _c(_has("W4 - Door B Key"), _has("W4 - Door D Key")),
    #    "A Town in Chaos - Door J Sign": _has("W4 - Door C Key"),
    #    "A Town in Chaos - Door K Sign": _has("W4 - Door C Key"),
    #    "A Town in Chaos - Door L Sign": _has("W4 - Door C Key"),
    #    "A Town in Chaos - Door H Sign": _has("W4 - Door A Key"),
    #    "A Town in Chaos - Door I Sign": _c(_has("W4 - Door A Key"), _has("W4 - Door H Key")),
    #    "Beneath the Waves - Door G Sign": _has("W5 - Door A Key"),
    #    "Beneath the Waves - Door F Sign": _has("W5 - Door A Key"),
    #    "Beneath the Waves - Door E Sign": _has("W5 - Door A Key"),
    #    "The Grasslands - Door I Sign": s1_trunk,
    #    "The Grasslands - Door H Sign": _has("S1 - Door F Key"),
    #    "Cave of Flames - Door D Sign": _c(_has("S5 - Door C Key"), _has("Rust Spray")),
    #    "The Stagnant Swamp - Door A Sign": _has("Foot of Stone"),
    #    "The East Crater - Door B Sign": _has("E6 - Door C Key"),
    #    "Desert Ruins - Door I Sign": _has("W1 - Door D Key"),
    #    "Desert Ruins - Door F Sign": _has("W1 - Door A Key"),
    #    "Desert Ruins - Door E Sign": _has("W1 - Door A Key"),
    #    "Desert Ruins - Door H Sign": _c(_has("W1 - Door A Key"), _has("W1 - Door E Key")),
    #    "Desert Ruins - Door G Sign": _c(_has("W1 - Door A Key"), _has("W1 - Door E Key"), _has("W1 - Door H Key")),
    #    # E5: the card room's K door is up by the Para-Goom (blue chest's
    #    # logic); the hub's left part takes the apparatus or K -> L
    ##     "The Warped Void - Door O Sign": _has("E5 - Door A Key"),
    ##     "The Warped Void - Door D Sign": _c(_has("E5 - Door A Key"), _has("E5 - Door O Key")),
    ##     "The Warped Void - Door N Sign": _c(_has("E5 - Door A Key"), _has("E5 - Door O Key"), _has("E5 - Door D Key")),
    ##     "The Warped Void - Door C Sign": _o(_has("Warp Removal Apparatus"),
    ##                                        _c(has_key_cards, has_grab_1, _has("E5 - Door B Key"), _has("E5 - Door K Key"))),
    ##     "The Warped Void - Door F Sign": _c(_has("E5 - Door C Key"), _o(_has("Warp Removal Apparatus"),
    ##                                        _c(has_key_cards, has_grab_1, _has("E5 - Door B Key"), _has("E5 - Door K Key")))),
    ##     "The Warped Void - Door J Sign": _c(_o(_c(has_key_cards, has_grab_1), _c(_has("Warp Removal Apparatus"), can_fly)),
    ##                                        _has("E5 - Door B Key"), _has("E5 - Door M Key")),
    ##     "The Warped Void - Door I Sign": _c(_o(_c(has_key_cards, has_grab_1), _c(_has("Warp Removal Apparatus"), can_fly)),
    ##                                        _has("E5 - Door B Key"), _has("E5 - Door L Key")),
    #    "The Tidal Coast - Door F Sign": _has("N5 - Door B Key"),
    #}
    #sign_logic_from = {
    #    "Bank of the Wild River - Door B Sign": (chest_logic, RED),
    #    "Bank of the Wild River - Door C Sign": (coin_logic, 6),
    #    "Bank of the Wild River - Door D Sign": (coin_logic, 5),
    #    "Bank of the Wild River - Door E Sign": (key_logic, RED),
    #    "Beneath the Waves - Door D Sign": (coin_logic, 2),
    #    "Beneath the Waves - Door C Sign": (coin_logic, 2),
    #    "The West Crater - Door A Sign": (chest_logic, GREEN),
    #    "The West Crater - Door C Sign": (chest_logic, BLUE),
    #    "The Big Bridge - Door B Sign": (key_logic, BLUE),
    #    "The Big Bridge - Door A Sign": (chest_logic, BLUE),
    #    "Cave of Flames - Door C Sign": (chest_logic, BLUE),
    #    "Above the Clouds - Door D Sign": (chest_logic, GREEN),
    #    "Above the Clouds - Door C Sign": (chest_logic, BLUE),
    #    "Castle of Illusions - Door G Sign": (coin_logic, 3),
    #    "The Colossal Hole - Door B Sign": (chest_logic, BLUE),
    #    "The Volcano's Base - Door G Sign": (chest_logic, BLUE),
    #    "The Volcano's Base - Door B Sign": (key_logic, BLUE),
    ##     "The Warped Void - Door B Sign": (chest_logic, blue),
    #}
    #for loc_name, loc_data in (DOOR_SIGN_LOCATION_TABLE.items() if locked_doors else ()):
    #    if loc_name in sign_rule_from:
    #        mw.get_location(loc_name, player).access_rule = \
    #            mw.get_location(sign_rule_from[loc_name], player).access_rule
    #        continue
    #    level_rule = level_rules.get(loc_data.level_name)
    #    if loc_name in sign_needs_keys:
    #        mw.get_location(loc_name, player).access_rule = \
    #            lambda state, r=level_rule, k=sign_needs_keys[loc_name]: \
    #            (r is None or r(state, player)) and k(state, player)
    #        continue
    #    if loc_name in sign_logic_from:
    #        table, index = sign_logic_from[loc_name]
    #        area = table[loc_data.level_name][index]
    #        mw.get_location(loc_name, player).access_rule = \
    #            lambda state, r=level_rule, a=area: \
    #            (r is None or r(state, player)) and (a is None or a(state, player))
    #        continue
    #    if loc_name in sign_chest_area:
    #        colour, door_key = sign_chest_area[loc_name]
    #        area = chest_logic[loc_data.level_name][colour]
    #        mw.get_location(loc_name, player).access_rule = \
    #            lambda state, r=level_rule, a=area, k=door_key: \
    #            (r is None or r(state, player)) and (a is None or a(state, player)) \
    #            and (k is None or state.has(k, player))
    #        continue
    #    if level_rule is not None:
    #        mw.get_location(loc_name, player).access_rule = \
    #            lambda state, r=level_rule: r(state, player)
#
    ## More that a signpost needs on top of the rule it got above (from the
    ## 2026-11-18 logic review): a rule, or (table, index) for the logic of a
    ## chest / key / coin in the sign's level.
    #sign_also = {
    #    "Bank of the Wild River - Door A Sign": [_o(can_fly, _has("Air Pump"))],
    #    "The Tidal Coast - Door F Sign": [(chest_logic, GREEN)],
    #    "The Tidal Coast - Door H Sign": [(chest_logic, GREEN)],
    #    "The Tidal Coast - Door I Sign": [(chest_logic, GREEN)],
    #    "Sea Turtle Rocks - Door A Sign": [can_pound_solid_blocks],
    #    "Desert Ruins - Door E Sign": [_o(has_overalls_2, _has("Zombie Form"))],
    #    "The Pool of Rain - Door C Sign": [(chest_logic, GREY)],
    #    # Prince Froggy stands before it
    #    "A Town in Chaos - Door C Sign": [_o(has_grab_2, can_kill_frogs)],
    #    "A Town in Chaos - Door G Sign": [(chest_logic, RED)],
    #    "Beneath the Waves - Door A Sign": [has_flippers_1],
    #    "Beneath the Waves - Door B Sign": [_has("High Jump Boots")],
    #    "Beneath the Waves - Door E Sign": [(coin_logic, 1)],
    #    "Beneath the Waves - Door F Sign": [(coin_logic, 1)],
    #    "Beneath the Waves - Door G Sign": [(coin_logic, 1)],
    #    # coin 8's logic without the grab
    #    "The West Crater - Door B Sign": [_o(can_pound_cracked_blocks, _has("Yarn Form"))],
    #    "The Grasslands - Door D Sign": [_o(can_jump_high, _has("Flute"))],
    #    "The Grasslands - Door E Sign": [_o(can_jump_high, _has("Flute"))],
    #    "The Grasslands - Door F Sign": [can_jump_high],
    #    "The Grasslands - Door G Sign": [_has("Magic Seeds")],
    #    "The Big Bridge - Door C Sign": [(key_logic, RED)],
    #    "The Big Bridge - Door D Sign": [(chest_logic, GREEN)],
    #    "The Big Bridge - Door E Sign": [_o(can_pound_cracked_blocks, _has("Zombie Form")), has_flippers_1],
    #    "Tower of Revival - Door B Sign": [(key_logic, BLUE)],
    #    "Cave of Flames - Door A Sign": [(key_logic, RED)],
    #    "Cave of Flames - Door D Sign": [(coin_logic, 6)],
    #    "The Frigid Sea - Door A Sign": [_o(can_fly, has_grab_1)],
    #    "The Frigid Sea - Door C Sign": [(key_logic, RED)],
    #    # E3's doors are a chain: each sign needs the keys before it
    #    "Castle of Illusions - Door B Sign": [e3_a],
    #    "Castle of Illusions - Door C Sign": [e3_a, _has("E3 - Door B Key")],
    #    "Castle of Illusions - Door D Sign": [e3_a, _has("E3 - Door B Key"), _has("E3 - Door C Key")],
    #    "Castle of Illusions - Door F Sign": [e3_a, _has("E3 - Door B Key")],
    #    "Castle of Illusions - Door E Sign": [e3_a, _has("E3 - Door B Key"), _has("E3 - Door C Key")],
    #    # green chest logic without Fire Form; blue key logic without the jump
    #    "The Colossal Hole - Door A Sign": [_o(has_sun_medallion, can_jump_high)],
    #    "The Colossal Hole - Door C Sign": [_has("Explosive Plunger Box")],
    #    "The Colossal Hole - Door D Sign": [_has("Garlic")],
    #    "The East Crater - Door A Sign": [has_grab_1],
    #    "The East Crater - Door B Sign": [(coin_logic, 3)],
    #    "The East Crater - Door C Sign": [(chest_logic, RED)],
    #}
    #for loc_name, extras in (sign_also.items() if locked_doors else ()):
    #    loc = mw.get_location(loc_name, player)
    #    for extra in extras:
    #        rule = extra[0][loc_name.split(" - ")[0]][extra[1]] if isinstance(extra, tuple) else extra
    #        if rule is not None:
    #            loc.access_rule = (lambda state, old=loc.access_rule, r=rule:
    #                               old(state) and r(state, player))

    # Boss defeats — reuse each boss's existing chest access rule. Boss chest
    # locations always live in LOCATION_TABLE (they're regular chest slots
    # from the level's grey/red/green/blue set), so we can look up the
    # already-configured access rule and copy it onto the "Boss - Defeated"
    # location. Mapping mirrors _BOSSES in locations.py.
    if world.options.boss_defeats:
        for loc_name, loc_data in BOSS_DEFEAT_LOCATION_TABLE.items():
            level_rule = level_rules.get(loc_data.level_name)
            boss_rules_in_level = boss_logic.get(loc_data.level_name)
            boss_rule = boss_rules_in_level.get(loc_data.boss_name)          
            if level_rule is not None and boss_rule is not None:
                mw.get_location(loc_name, player).access_rule = \
                    lambda state, lr=level_rule, cr=boss_rule: lr(state, player) and cr(state, player)
            elif level_rule is not None:
                mw.get_location(loc_name, player).access_rule = \
                    lambda state, r=level_rule: r(state, player)
            elif boss_rule is not None:
                mw.get_location(loc_name, player).access_rule = \
                    lambda state, r=boss_rule: r(state, player)

    # What it takes to beat each boss, as one rule: its level open, its own
    # fight rule (boss_logic: BOSS_RULES with the difficulty, glitch and
    # transformation changes made above) and, with Locked Doors, the door
    # keys on the way to it (the DOOR_RULES entry of its boss-defeat check).
    # Used by the bosses win condition and by the tracker's boss events,
    # so both agree with the boss-defeat checks.
    def _boss_fight(data):
        parts = [r for r in (
            level_rules.get(data.level_name),
            boss_logic.get(data.level_name).get(data.boss_name),
            #DOOR_RULES.get(f"{data.boss_name} - Defeated") if locked_doors else None,
        ) if r is not None]
        return lambda state: all(r(state, player) for r in parts)

    boss_fights = {data.boss_name: _boss_fight(data) for data in BOSS_DEFEAT_LOCATION_TABLE.values()}

    # Universal Tracker only: a seed won by beating bosses, without the Boss
    # Defeats checks, still wants to show which bosses are in reach. Each
    # boss gets a "deferred event" (UT docs, map-integration.md): an event
    # in a region of its own behind the boss's rule (boss_fights, the
    # same rule the boss-defeat check would have), with a rule of its own
    # that is False until the game client reports the boss beaten
    # (WL3World.reconnect_found_entrances). On the map (the row of boss
    # pictures on the overworld, and beside the boss's chest in its level)
    # that reads: red = can't beat it yet, green = can, grey = beaten.
    # Nothing here exists in a real generation.
    from .options import VictoryCondition as _VC
    if (getattr(mw, "generation_is_fake", False)
            and int(world.options.victory_condition) == _VC.option_bosses
            and not world.options.boss_defeats
            and getattr(mw, "enforce_deferred_connections", "off") != "off"):
        from BaseClasses import Item, ItemClassification, Location, Region
        for loc_data in BOSS_DEFEAT_LOCATION_TABLE.values():
            boss = loc_data.boss_name
            fight = Region(f"{boss} Fight", player, mw)
            mw.regions.append(fight)
            event = Location(player, boss_event_name(boss), None, fight)
            event.access_rule = lambda state: False
            beaten = Item(f"{boss} Beaten", ItemClassification.progression, None, player)
            beaten.game = world.game
            event.place_locked_item(beaten)
            fight.locations.append(event)
            mw.get_region(loc_data.region, player).connect(fight, f"To {boss} Fight", boss_fights[boss])

    # Locked doors — AND each door rule onto whatever rule the location has.
    # With vanilla keys a chest's rule includes reaching its key, so a key
    # location's door rule carries over to the same-colour chest.
    #door_rules = dict(DOOR_RULES) if locked_doors else {}
    #if not keysanity and locked_doors:
    #    for loc_name, rule in DOOR_RULES.items():
    #        if loc_name.endswith(" Key"):
    #            chest = loc_name[:-len(" Key")] + " Chest"
    #            old_rule = door_rules.get(chest)
    #            door_rules[chest] = _c(old_rule, rule) if old_rule else rule
    #for loc_name, door_rule in door_rules.items():
    #    try:
    #        loc = mw.get_location(loc_name, player)
    #    except KeyError:
    #        continue
    #    loc.access_rule = (lambda state, old=loc.access_rule, dr=door_rule:
    #                       old(state) and dr(state, player))
    #for loc_name, alt in (DOOR_ALT_RULES.items() if locked_doors else ()):
    #    try:
    #        loc = mw.get_location(loc_name, player)
    #    except KeyError:
    #        continue
    #    lr = level_rules.get(loc_name.split(" - ")[0])
    #    loc.access_rule = (lambda state, old=loc.access_rule, a=alt, r=lr:
    #                       old(state) or ((r is None or r(state, player)) and a(state, player)))

    # Shop item filter — no point spending coins to buy more coins, so a shop
    # slot refuses our coin bundles while anything else is still waiting to
    # be placed. Once only coins are left it takes them: a hard refusal left
    # the fill with nothing for the last shop slots when few non-coin items
    # remain (locked doors off + vanilla keys).
    if world.options.shopsanity:
        from .locations import SHOP_LOCATION_TABLE
        _COIN_NAMES = {
            "1 Coin",
            "10 Coins",
            "25 Coins",
            "50 Coins",
        }

        def _is_our_coin(item):
            return item.player == player and item.name in _COIN_NAMES

        def _shop_takes(item):
            if not _is_our_coin(item):
                return True
            return not any(other.location is None and not _is_our_coin(other)
                           for other in mw.itempool)

        for loc_name in SHOP_LOCATION_TABLE:
            mw.get_location(loc_name, player).item_rule = _shop_takes

    # Victory condition — either the music-box threshold OR the bosses
    # threshold (per VictoryCondition option). Rudy fight always requires
    # Progressive Overalls x1 and Progressive Grab x2 on top of the wincon.
    from .options import VictoryCondition
    victory = int(world.options.victory_condition)
    if victory == VictoryCondition.option_bosses:
        # Bosses wincon — require N bosses beatable: boss_fights (above),
        # each boss's own rule, the same one its boss-defeat check gets.
        # Not the chest the boss guards, which this used until 2026-11-22:
        # a chest's rule isn't the boss's (Out of the Woods' blue chest
        # doesn't need Grab, Anonster does), so a seed could count as
        # winnable too early.
        bosses_needed = int(world.options.bosses_required)
        mw.completion_condition[player] = \
            lambda state, n=bosses_needed, fights=tuple(boss_fights.values()): (
                sum(fight(state) for fight in fights) >= n
                and able_to_beat_rudy(state, player)
            )
    else:
        required = int(world.options.music_boxes_required)
        mw.completion_condition[player] = \
            lambda state, n=required: (
                sum(state.has(mb, player) for mb in MUSIC_BOXES) >= n
                and able_to_beat_rudy(state, player)
            )
