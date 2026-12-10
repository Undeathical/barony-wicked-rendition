Design note from Cloud for Deck — engine read at be0e3aa2 + v0.2.1 patch, 2026-12-10.

All line numbers are against that tree (src/ of Barony v5.0.2 plus the port's 24 patches). Everything below was grepped, not guessed; gaps are listed at the end. Level assets (maps, levels.txt, lang) are not in the source tree, so map contents (minetown, shop rooms, room sizes) were not inspected.

## Short version

1. Feature 1 is mostly already in the engine. Stray humans ("adventurers") spawn on 10% of monster slots, wander the whole map, fight monsters via the sworn-enemy tables, and can be recruited. What is missing is party structure, neutrality toward all races, and a spawn rate. All three can be done with JSON custom monsters plus a small spawn hook.
2. Shop trading has no area dependency in v5. `shoparea` is only used during level generation. A shopkeeper summoned anywhere trades fine. The only real coupling is the roaming box (`createPathBoundariesNPC`).
3. A village is best added as one extra room appended to the room pool in `generateDungeon`, gated by a `map_rng` roll. This is the same pattern as `WR::extraSecretRoom`.
4. Multiplayer: level layout is regenerated on every client from the seed, so any generation roll must come from `map_rng` and any server-only roll from `map_server_rng` or `entity_rng`. Runtime spawns sync through the normal ENTU/ENTS path.

## A. Hostility, wandering, recruiting, fights

### What exists

Hostility is a three-layer check. Both `Entity::checkEnemy` (entity.cpp:19647) and `Entity::checkFriend` (entity.cpp:20274) go in this order:
- Player vs player is always friend.
- Status effects (penance, command, taboo) override.
- `Stat::monsterForceAllegiance` (= `MISC_FLAGS[20]`, stat_shared.cpp:41, enum stat.hpp:480-483: NONE/ALLY/ENEMY/RECRUITABLE) applies only to actPlayer vs actMonster. See entity.cpp:19705-19727 and 20301-20323. It does nothing monster vs monster.
- Mysterious shopkeepers are never enemies (19733, 20346).
- Leader chain: an entity with `leader_uid` takes its leader's relations (19838-19877 enemy, 20459-20500 friend), including a member of a `FOLLOWERS` list. This works for monster leaders, not only players.
- Otherwise table lookup: `swornenemies[][]` (actmonster.cpp:37, HUMAN row 40) and `monsterally[][]` (actmonster.cpp:115, HUMAN row 118), with player exceptions at entity.cpp:19904-19925 and 20527-20540. HUMAN vs HUMAN player is friend. A non-human player (not automaton, dryad, myconid, salamander or gnome) sees HUMAN and SHOPKEEPER as enemies. SHOPKEEPER vs player defers to `ShopkeeperPlayerHostility`.

JSON hook for allegiance: `properties.force_player_recruitable`, `force_player_friendly`, `force_player_enemy` (mod_tools.hpp:1249-1259, applied at 649-664). Other writers: actgeneral.cpp:3951-4021 (map script triggers). Server must then call `serverUpdateEntityStatFlag(entity, 20)` (net.cpp:771, ENSF) as actgeneral.cpp:3952 does.

AI states: WAIT=0, ATTACK=1, PATH=2, HUNT=3, TALK=4 (monster.hpp:1143-1147). All in `actMonster` (actmonster.cpp:2733):
- WAIT (5417). Enemy scan loops `map.creatures` with `checkEnemy` (5492), vision cone then `monsterAcquireAttackTarget` (entity.cpp:25305). It then alerts friends in line of sight (5669). So monsters fight monsters purely off the two tables; there is no separate infighting routine.
- Leader following (5777, 7658): works for any leader entity. `MonsterAllyFormation_t::getFollowLocation` (actmonster.cpp:881) explicitly accepts actMonster leaders.
- Idle wander (6086-6190). `monsterMoveTime` counts down. For a monster with no leader, `STAT_FLAG_NPC == 0` and `ALLY_STATE_DEFAULT` (6128), it picks a random walkable tile within +-map/2, calls `generatePath(..., GENERATE_PATH_IDLE_WALK)` (6187) and goes to HUNT. Everything else (shopkeepers, scripted NPCs, defending allies) picks tiles only inside `monsterPathBoundary{X,Y}{Start,End}` (6140-6153), computed by `Entity::createPathBoundariesNPC` (entity.cpp:27482).
- `monsterLookDir` is re-rolled every 120 ticks in WAIT (5946); no interest in anything else.
- Hit reaction: `Entity::alertAlliesOnBeingHit` (entity.cpp:32789). It wakes friends, with an `infighting_protect` cvar (32802-32818) stopping friendly spats. `updateEntityOnHit` (actmonster.cpp:813).

Stray humans: maps.cpp:4594-4606 and 4813-4825. On every monster slot, depth > 1, there is a 10% chance of a sprite-27 human (sprite 93 automaton on depth > 15 with 75%). `monsterStoreType` carries a level bonus ((depth/5)*3 + 0..3) used at monster_human.cpp:390. Gate: `GameplayCustomManager::processedPropertyForFloor` (mod_tools.hpp:2399, JSON `npc_floors` / `npc_floor_percent`). initHuman is monster_human.cpp:6. Notes: 10% chance to spawn asleep (monster_human.cpp:369; skipped if attribute `spawn_no_sleep` is set), 1/25 named special variant (monster_human.cpp:68-71, skipped if `leader_uid != 0`, `STAT_FLAG_NPC != 0` or `disableMiniboss`).

Recruiting: click arrives as `MONSTER_CLICKED` (actmonster.cpp:4654-4667, set by net.cpp:7429-7465 client_selected). The branch at 4782-4795 calls `makeFollower` (actmonster.cpp:1658) only if `STAT_FLAG_NPC == 0` and not a shopkeeper. Gates in `makeFollower`:
- `checkFriend(player)` must be true (1913).
- Named, non-generic non-humans need leadership + CHR >= 60 (1930). Humans bypass this.
- Follower cap = clamp(2 * leadership/20, 4, 8) (1942); capstone gives 8.
- A human player may recruit any friend (1976). Other player races follow the species switch (1960-2100).
- `MONSTER_FORCE_PLAYER_RECRUITABLE` forces `canAlly` for any race (2098-2104).
- Success sets `leader_uid`, `monsterAllyIndex` (skill[42]), `FOLLOWERS` node (2209-2237) and sends LEAD to the client (2244-2262).
- `forceFollower(leader, follower)` (actmonster.cpp:11325) is the programmatic variant. It works for a monster leader and sets `monsterAllyIndex = -1`.

Spawning with a party: JSON custom monster (data/custom-monsters/*.json) has `followers.num_followers` and `follower_variants` (mod_tools.hpp:1219). `createMonsterFromFile` (mod_tools.hpp:1631) queues followers; `generateFollowersForLeaders` (1657) spawns them with `summonMonsterNoSmoke` and sets `leader_uid` (no FOLLOWERS node is needed). It runs once at level load (maps.cpp:11055). A map entity with its stat name set to `"xxx.json"` is read at maps.cpp:7989; curve variants at 8011. Runtime spawn recipe: actsummontrap.cpp:152-185 (`summonMonster` at actmonster.cpp:1322, then `seedEntityRNG`, then `createMonsterFromFile`).

Existing neutral NPCs: minetown is a fixed `map:` level (files.cpp:1253, 2059). Its townsfolk are editor-placed sprite 27/35 with `STAT_FLAG_NPC` set (stat.hpp:248) and speak lang lines 2700 + (type-1)*10 (`handleMonsterChatter`, actmonster.cpp:12382, monster.hpp:1302). They are bounded to a box and cannot be recruited. Sentries are player-owned allies (monster_sentrybot.cpp); I did not read them and they are not neutral roamers.

### Recommended approach (feature 1)

- Make a JSON variant "adventurer" (type HUMAN, `force_player_recruitable: true`, `disable_miniboss_chance: true`, `populate_default_inventory`, followers 1-2 of other class variants). Put it in the curve or spawn it directly. Effect: friendly and recruitable by every race, fights monsters via tables, roams the whole map (STAT_FLAG_NPC left 0), followers trail the leader automatically.
- For spawning without editing curves: add a hook next to maps.cpp:4594 (reuse the 10% roll site) or a server-only post-generation step beside `generateFollowersForLeaders` (maps.cpp:11055). Use `summonMonsterNoSmoke`, set `spawn_no_sleep`, set followers' `leader_uid`.
- Make a party fight, not just wander: nothing extra needed. Their `checkEnemy(monster)` is true via `swornenemies[HUMAN]`.

### Pitfalls

- Forced allegiance is player-only. Monsters still treat the human as an enemy via `monsterally`/`swornenemies`; that is the desired fighting, but note they will also hunt it.
- Wanderers roam the whole map. The boundary box is only used when `STAT_FLAG_NPC != 0`, the type is SHOPKEEPER or the monster is in ALLY_STATE_DEFEND, and `STAT_FLAG_NPC != 0` also blocks recruiting (actmonster.cpp:4782). So a recruitable adventurer cannot be fenced in; accept the full-map roam.
- Leader dies: followers keep a dangling `leader_uid`; `checkEnemy` falls back to the tables (uidToEntity returns null) and they wander on their own.
- XP: a follower with a player leader awards XP to the player (entity.cpp:19380); neutral parties award normally.
- Recruit cap and leadership skill apply; a party of 3 uses 3 slots.

## B. Shopkeepers and shops

### What exists

- `initShopkeeper` (monster_shopkeeper.cpp:139): server only, once (`!MONSTER_INIT`). Computes the roam box with `createPathBoundariesNPC` (159) and marks every tile in it `shoparea[]` (161-169). Store type is set at 252-271: `STAT_FLAG_NPC == 14` gives mysterious (flag 16 = 1, store 10); 1..10 gives type NPC-1; otherwise `rng % 10`. Inventory is generated after (330+, sorted into the shop grid at 1065-1110). JSON `shopkeeper_properties` (mod_tools.hpp:1278-1323) can set store types, item counts and blessing.
- `shoparea` (main.cpp:374, allocated files.cpp:3256) is set for the shop room interior at maps.cpp:2603-2610 and only read to keep gen from placing decorations/loot/dead-ends there (maps.cpp:6557, 6744). The "crime in the shop" check in actmonster.cpp:606-631 is dead code (`inshop` is always false).
- `startTradingServer` (shops.cpp:98): no range or area checks. It sets `skill[0]=4` (TALK) and `skill[1]=player uid`. Server handlers for buy/sell, `SHPB` (net.cpp:7922) and `SHPS` (net.cpp:8097), look up the shopkeeper by uid only. Conversation ends when the player is farther than TOUCHRANGE (actmonster.cpp:8592-8650) or the entity vanishes (shopgui.cpp:167).
- `monsterCanTradeWith` (actmonster.cpp:15595) always returns false in v5; only SHOPKEEPER trades. Clicking one opens the shop if it is in WAIT, not targeting a player, and `!checkEnemy(player)` (actmonster.cpp:4830-4940).
- Hostility: `ShopkeeperPlayerHostility` (actmonster.cpp:387-740) keeps a wanted level per player and player race, set by hitting (`onShopkeeperHit` 704), killing (681) or being an accessory in view (561-678). `checkEnemy` consults it at entity.cpp:19904. Mysterious shopkeepers are exempt everywhere (actmonster.cpp:683, 706, 726; entity.cpp:19733).
- No theft mechanic exists in v5 (grep for steal/stolen only finds incubus/succubus item theft, items.cpp:2165).
- Roaming: shopkeepers use the boundary-box branch (actmonster.cpp:6140-6153), never the full-map wander.
- Mysterious merchant: needs an orb (or WR golden key) in its inventory to trade (actmonster.cpp:4862-4939; WR key added to `shopkeeperMysteriousItems`, shops.cpp:33-38); it vanishes at under 75% HP (monster_shopkeeper.cpp:1407-1418, a ready despawn recipe). The port adds no other WR shop code; "Lone Shop" in wicked.cpp:434, 1008 is just a map.

### Minimal change for a trader outside a shop room

Nothing in the trade path needs a room. To make one:
1. `summonMonster(SHOPKEEPER, x, y)` (actmonster.cpp:1322) on the server. `initShopkeeper` then rolls the store and inventory. Optionally apply a JSON variant (`createMonsterFromFile`) to fix store type and size.
2. For a wanderer, widen or refresh the box. The box is computed once from the spawn tile (a cross of open tiles), so it is small in a corridor. Either call `createPathBoundariesNPC()` again after each move, or set `monsterPathBoundaryXStart/End/YStart/End` (entity.hpp:260-263, skill[14..17]) to the whole map and leave `STAT_FLAG_NPC` at a store value so the shopkeeper branch (actmonster.cpp:6140) is used.
3. Optional despawn: copy the mysterious-vanish block (monster_shopkeeper.cpp:1407-1418) keyed to a timer.

### Risks

- Wanted level is global per race, so a player who hits a roaming trader becomes wanted by every real shopkeeper. If unwanted, make the trader store type 10 (exempt, never enemy) and carry a custom inventory, or add a skip in `onShopkeeperHit/Death`.
- Shopkeepers are enemies of most monsters (`swornenemies[SHOPKEEPER]`, actmonster.cpp:59) and will fight and die. `monsterForceAllegiance` does not help (monster vs monster), so protect it with an escort party or a `checkEnemy` tweak.
- Only state 4 TALK blocks wandering; a roaming trader must be in WAIT (not HUNT) when clicked, so it can refuse while walking (4830-4840). Pause it on approach if that matters.
- `initShopkeeper` writes `shoparea` for the spawn box: harmless at runtime (map already generated).
- Multiplayer: see D.

## C. Level generation

### What exists

- Level list: `physfsLoadMapFile` (files.cpp:3752). Lines are `map: <name>` or `gen: <set> [secret%: N] [darkmap%: N] [minotaur%: N] [noexit]` (files.cpp:3850-3893, enum `LEVELPARAM_*`). WR hook: `WR::substituteLevelLine` (files.cpp:3801, wicked.cpp:309); custom next map via `loadCustomNextMap` (files.cpp:3756).
- `generateDungeon(levelset, seed, mapParameters)` (maps.cpp:1205), the canvas is `<set>.lmp`; seeds `map_rng` and `map_server_rng` (1299-1300).
- Level rolls: shop floor 50% for depth > 1 except Underworld/Hell/fortress (1306-1315), overridable via gameplaymodifiers `shop_floors` / `shop_floor_percent` (mod_tools.hpp:1890-1896, 2358); minotaur (1318-1337); dark (1339-1388); secret exit chosen by depth table (1396-1458). WR additions: `WR::pathRoomForLevel` (1444, wicked.cpp:480), `WR::extraSecretRoom` (1451, wicked.cpp:572; e.g. oasis 20% on 12, worms 25% on 17, roll is one `map_rng.rand()` consumed unconditionally), loaded at 1960-1970 with `WR::secretRoomForExit` (wicked.cpp:497).
- Room pool: `<set>00..99` loaded by `loadSubRoomData` (maps.cpp:1069; collects open edge tiles as door_t) at 1553-1568; sub-variants `<set>NNa..z` (1791-1812). Shop room `shopNN` or `shop-roomgen` (1491-1550, subrooms with letters 1815-1835). Orb special rooms `orb_floors` {8,13,18} (maps.cpp:183, load 1570-1610). Treasure rooms `<set>_lock{b,i,g,s}NN` with weights 50/0/15/35 (1612-1790).
- Placement loop (1839-2750): c==0 entrance; c==1 secret (if any); c==2 shop; treasure at c==1 or 3; special at c==4; everything else drawn uniformly from the pool (2063-2090), so every pool room is used if it fits. Position is a uniform pick over non-overlapping spots (2093-2160, 2296-2392); a room that does not fit is dropped silently (2160-2200; failing to fit the entrance is fatal, 2170-2200). Room flags DISABLETRAPS/MONSTERS/LOOT write the exclusion maps (2582-2593). Entities are copied with offset (2640-2670), doors into `doorList` (2699).
- Population afterward: loot/monsters on random free tiles, humans at 4594 and 4813; `assignActions` (7032) sets stats; client/server detail in D.

### Where a village goes

Recommended: append one more map to the pool right after maps.cpp:1568:
```
unsigned roll = map_rng.rand();           // always consume
if (!secretlevel && WR::villageRoomForLevel(currentlevel, roll)) {
    if (loadSubRoomData(physfsFormatMapName("village" /*or village NN*/), &mapList)) ++numlevels;
}
```
Add `WR::villageRoomForLevel(level, roll)` next to `extraSecretRoom` (e.g. depth 2-20, roll % 100 < 10, not Underworld/Hell/Minotaur/Labyrinth special maps). It then appears in random pool order and is placed with all the other rooms, fit permitting. If it fits poorly, mark an alternative `c==5` slot like the shop; that needs new code at 2024-2035, 2160-2200 and 2603 and is not worth it first time.

Assets needed (in wr-data, via tools/convert.py as for other WR maps): a `village.lmp` room (open edge tiles for entrances, same tile/ceiling numbering as the target tileset), set `MAP_FLAG_DISABLEMONSTERS`/`DISABLETRAPS` (and `DISABLELOOT` if wanted) so random spawns stay out. Fill with decorations, one to two shopkeepers (sprite 35, `STAT_FLAG_NPC` 1-10 for store type), several sprite-27 villagers (set `STAT_FLAG_NPC` for dialogue lines, which need new lang strings 2700+), and optionally a recruitable adventurer by naming the stat `"adventurer.json"` (maps.cpp:7989). `tools/convert.py` `add_entities` (line 141) can append entities to an existing .lmp programmatically; `CUSTOM_EXITS` is only for portal destinations and is not needed. Room size is unknown to me (assets not in tree); measure shop00 with tools/lmp.py and keep the village similar or smaller. Per-set naming: one `village` map works for all sets; or `<set>village` per tileset.

"More life in existing towns": minetown is a fixed map, so edit it as a converted/patched copy like the time-fragment maps (`add_time_fragment_portals`, convert.py:181) and add villagers; in-engine they wander only inside their box and talk (4777-4795, 12382).

### Pitfalls

- Consume `map_rng` unconditionally, or every later room shifts on levels where the roll fails (and clients desync if their roll differs).
- Putting the village in the pool means it can land on top of nothing special but also on the secret/treasure chain; it does not touch `shoparea`, so loot and decorations may spawn in it unless flags are set.
- `shoplevel` and `treasureRoomLevel` assume fixed `c` indices; do not renumber them.
- `gameplaymodifiers.json` is a data-only alternative for NPC/shop frequency but sets `usingCustomManager` (`inUse()`), which changes other generation paths; I did not trace achievement or modded-flag effects.

## D. Multiplayer

Host-authoritative. Clients regenerate the level from the seed (`physfsLoadMapFile`, game.cpp:2224) and create the same static entities with the same UIDs, so:
- Anything in `generateDungeon` that creates or removes entities or tiles must use `map_rng` identically on both sides (maps.cpp:35, 1299). Server-only choices use `map_server_rng` (4602) or per-entity `entity_rng` seeded at 7946. Village room roll and placement: `map_rng`. Which villager variant spawns: `entity_rng`.
- Clients need the same asset files (village.lmp, JSON variants); a mismatch changes layout. `verifyMapHash` marks the run modded (maps.cpp:1090).

Runtime spawns (wandering parties, traders): `summonMonster` sets `UPDATENEEDED`, so ENTU (net.cpp:2651, built ~480) creates the entity on clients. State via `serverUpdateEntitySkill` (net.cpp:739, ENTS 2826). After `monsterForceAllegiance` or `monsterStoreType` change, push skill 18 (store type, as monster_shopkeeper.cpp:1411) and `serverUpdateEntityStatFlag(e, 20)` (net.cpp:771). Followers' `leader_uid` is server-only and needs no packet.

Recruiting: server only. Packets: skill 42 (`monsterAllyIndex`, actmonster.cpp:2239), LEAD (net.cpp:5435; client creates `clientStats` with type and name, `giveClientStats` entity.cpp:25295), LDEL (`serverRemoveClientFollower`, net.cpp:1322), `serverUpdateAllyStat` / `serverUpdateAllyHP` (net.cpp:1367, 1418). `forceFollower` also sends LEAD (actmonster.cpp:11434).

Shops: SHOP (net.cpp:4795, carries store type), SHPI (item stream), SHPC (close, net.cpp:4836), SHPB/SHPS (client to server), SHPH (wanted level, actmonster.cpp:765, net.cpp:6345). The client closes the UI if it has no entity for that uid (shopgui.cpp:167), so a trader must exist on clients before the player can open it (always true with ENTU).

## Not verified

Sentry AI, minetown and shop map contents and sizes, tunnel/connectivity pass after room placement (I saw only `checkBorderAccessibility`, maps.cpp:663), achievement effects of `gameplaymodifiers.json`, whether runtime-spawned entities survive a save/load (levels appear to be regenerated), and the Deck/Cloud mailbox files (not read, per no-git rule).
