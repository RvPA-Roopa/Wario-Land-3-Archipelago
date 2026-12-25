# FAQ

## What's changed from the vanilla game?
- The entire overworld map is available to traverse at the start. 
   - All levels still require the item that normally unlocks them; locked levels are indicated by a red blinking dot. 
      - If you are on the map screen with a specific level as the item to unlock it arrives, you will need to leave the screen and come back in order for the indicator graphic to update, but may enter immediately regardless of the indicator.
- Keys are persistent - if you collect a key, and then leave the level, you will still have the key. This affects the logic for three chests compared to the vanilla game: N5 Bank of the Wild River Grey and Red Chests, and S3 Tower of Revival Green Chest.
- Overalls, Gloves, and Flippers items are all progressive, meaning that you will always get the weaker version before the stronger.
- The Clubs, Spades, Heart, and Diamonds Crests, as well as the Red, Green, and Blue Gems, are removed from the game in order to make room for the 1 Coin, 5 Coins, 25 Coins, 50 Coins, and Archipelago Item sprites (AP sprites by Snackerfork).
   - Gold AP logos are progression items.
   - Blue AP logos are useful items.
   - Grey AP logos are filler items.
- All cutscenes are skipped, and Treasure Chest and Key pickups are massively shortened.
- By default, opening a Treasure Chest no longer ends the level.
- By default, all items that need multiple parts in order to activate (Blue/Green Tablets, Left/Right Glass Eyes, etc.) are combined into one item.
- A ticker-style notification will appear at the top of the screen when you send or receive an item. If you wish to skip through a large number of queued-up messages, use the command "/skip" in the Bizhawk Client.
- Choosing the "Action Help" option in the menu will take you instead to the "Collected Treasures" screen, which has had multiple pages added to it in order to assist with tracking which locations have been collected.

## What is the goal?
The goal is to reach and defeat Rudy the Clown in the Temple. This fight will be locked behind one of two options:
   - Music Boxes: The specified number of Music Boxes will need to be collected within the multiworld.
   - Bosses: The specified number of Bosses will need to be defeated.
In addition, one Progressive Overalls (or one of several transformations, if Transformation Shuffle is on) will be needed to damage Rudy's fists, and two Progressive Grabs will be needed to throw his fist at his nose.

## What locations are available?
By default, the 100 chests in the game may contain any items in the multiworld.
In addition, the following locations can be added:
- Chest Keys
   - If keysanity is chosen, all chest key locations will have random items placed in them, and the chest keys will be shuffled into the item pool.
- Big/Music Coins
- Colored Coin Blocks
- Signs
   - These locations will be added if Locked Doors is chosen; a sign will be added beside every door that can be locked.
- Defeating Bosses
- Shopping
   - If the "Shopsanity" option is chosen, a new area will appear on the map. Inside, you will find 10 items with various costs. All 10 are available as soon as the game starts, and can be sent as a hint even if you don't have enough money to pay for them simply by attempting to buy them.

## What items are shuffled?
All treasures that give Wario an ability, change the layout of a level, or unlock a level are shuffled into the item pool. In addition, the following items can be added to the pool:
- Chest Keys
   - As above, if keysanity is chosen, the keys to unlock chests will be shuffled into the item pool. Chest keys can also be replaced by Keyrings, which contain all of the chest keys for a level.
- Transformations
   - These items allow Wario to transform into any of the transformations required to get through obstacles in the game at will. The transformation are separated into two pages, and the commands for each can be found [here.](docs\Transformation_Commands.md) 
- Door Keys
   - If Locked Doors is chosen, most of the doors in the game will be locked until the player finds their key.
- Filler
   - The various items found in the vanilla game that serve no purpose, as well as groups of 1, 5, 25, and 50 coins, can be shuffled into the item pool in a customizable ratio to fill extra slots added via the various location options.
- Traps
   - Filler can be replaced by traps, again with a customizable ratio. Most traps cause detrimental effects that will go away on their own, however:
      - Darkness Traps require the player to walk into a wall, as if they had the Teruteru enemy on their head.
      - PERFECT Traps immediately cause Wario to leave the level.

## What happens when the player receives an item?
The item appears above Wario's head. If the item was an ability or key, Wario can use it immediately. If it modifies the current level, Wario will have to leave and re-enter for it to take effect.

## Are there item/location groups that can be used in hints and yamls?
- "Music Boxes", "Abilities", "Transformations", "Chest Keys", "Chest Keyrings" (or "Keyrings"), "Door Keys", "Keys" (both chest and door) and "Crayons" are item groups.
- "Chests", "Keys", "Coins" (or "Big Coins" or "Music Coins"), "Bosses" (or "Boss Defeats"), "Shop Slots", "Coin Blocks" (or "Colored Coin Blocks"), and "Signs" (or "Door Signs") are location groups.

## Can this be played as an offline randomizer?
Yes! The only exception is that if you place any items in start_inventory in the yaml used to generate, you will need to connect to an Archipelago server hosting the multiworld at least once in order to collect those items.

## How do I report a bug?

This is pre-alpha software. When you encounter a bug or logic issue:

1. Use `/send_location` in the Archipelago text client as a workaround if you're stuck and need the item immediately.
2. Report the issue with as much detail as possible (level, location, items you had, what happened) in the [Wario Land 3 thread](https://discord.com/channels/731205301247803413/1164678545818263683) in the [Archipelago Discord](https://discord.gg/8Z65BR2).

Future plans: [Trello](https://trello.com/b/hF0nKXow/wario-land-3-ap)

Thanks for testing!
