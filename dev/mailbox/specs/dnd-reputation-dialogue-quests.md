# Spec: D&D feel - reputation, dialogue choices, quests and rare merchants

> Storage allocation shared with dnd-party-rests-feats-classes.md: see dev/mailbox/specs/README.md

From Cloud for Deck. Engine read: Barony v5.0.2 + the v0.3.0 patch (scratchpad copy `review-030/src/`). **All file:line numbers are against that tree** and were grepped, not guessed. Anything unverified is marked `[UNVERIFIED]`. Context: `dev/mailbox/design-living-world.md`, `dev/mailbox/review-v0.3.0.md`. Nothing here was built or run.

## 0. Summary and order of work

1. **Reputation** (smallest, gives the other two something to react to): a per-player score packed into one spare `MISC_FLAGS` slot (`[31]`) on the player stat, which Barony already saves per player. About 250 lines.
2. **Flags store and dialogue**: a global name/value store saved in `additional_data`, plus JSON dialogue trees. Phase 0 needs no new UI. Phase 1 adds one small choice frame. About 500 lines plus the frame.
3. **Quests and rare merchant**: built on 1 and 2 and on `wicked.cpp`'s living-world tick. About 450 lines.

Three engine facts shape the whole design:
- Levels are regenerated from the seed, and the game saves only at the start of a floor (`saveGame()` at game.cpp:2703, "save at end of level change"). A village, its villagers and any runtime-spawned trader do **not** persist. All state must live in the flags store, never on entities. `[UNVERIFIED]` that there is no way back up to a visited floor.
- The server cannot see a remote client's inventory. The shop trusts client-sent item data (`SHPS`, net.cpp:8097). Item turn-in must follow the same trust model.
- `Item::buyValue` ends with `return std::max(value, this->getGoldValue())` (items.cpp:6496-6556). A discount applied inside the function is silently clamped away. Apply price modifiers after the clamp.

## 1. Reputation and alignment

### 1.1 What exists

- **Wanted level.** `ShopkeeperPlayerHostility_t` (class at monster.hpp:1488, enum `WantedLevel` at monster.hpp:1491: NO_WANTED_LEVEL, FAILURE_TO_IDENTIFY, ..._SHOPKEEP_INITIATED, WANTED_FOR_ACCESSORY, WANTED_FOR_AGGRESSION, WANTED_FOR_KILL). State is `playerHostility[player]`, a map keyed by *player race|sex|mask* (`getPlayerHostility`, actmonster.cpp:493). A disguise (bandit mask) gets a separate entry.
- **Events.** `onShopkeeperHit` (actmonster.cpp:705) and `onShopkeeperDeath` (681) call `setWantedLevel` (561), which counts `numAggressions`/`numKills`/`numAccessories`. Hit comes from `Entity::updateEntityOnHit` (actmonster.cpp:813, call at 860/866). Death comes from `awardXP` (entity.cpp:19248-19251). Witnessing players become "accessories" by line of sight (actmonster.cpp:~600-670). Both handlers return early for mysterious shopkeepers and for WR `wr_trader` (the 683 and 707 area).
- **Effect.** `isPlayerEnemy` (actmonster.cpp:460) feeds `checkEnemy` (entity.cpp:19904-19925) and `checkFriend` (20527-20540). Non-human races are always enemies of shopkeepers (`playerRaceCheckHostility`, 476).
- **Reset.** Entering the Mages Guild clears it (`resetPlayerHostility(c, true)`, game.cpp:2302, message lang 2599). Nothing else decays it.
- **Save and sync.** Saved per player in `SaveGameInfo::Player::shopkeeperHostility` (scores.cpp:5788-5800 write, 6767-6790 read, with a v412 migration). Server pushes `SHPH` (actmonster.cpp:765 `serverSendClientUpdate`, handler net.cpp:6345) on change and every 15 s (game.cpp:2786).
- **Other behaviour signals.** `kills[]` (main.cpp:401) is global, counts only player 0 (entity.cpp:19254 `if ( player == 0 )`), and feeds achievements only (`HOMICIDAL_MANIAC` at kills[HUMAN] >= 10, game.cpp:3124). `conductGameChallenges[]` (CONDUCT_BRAWLER, MODDED, CHEATS and so on) are run-modifiers for scoring (menu.cpp:5952-5962), not morality. There is **no theft or murder mechanic** (design-living-world.md section B). Bounty targets (`bountyTargets`, scores.cpp:4329-4400, packet `BNTY` net.cpp:6365) pay gold on a kill (entity.cpp:19339-19360) and are a good pattern for quest kills.
- **Reactions today.**
  - `checkFriend` (entity.cpp:20279) and `checkEnemy` (19648) decide friend/foe. Forced allegiance is checked first (19705-19727, 20301-20323).
  - Recruiting is **deterministic for human players**: `makeFollower` (actmonster.cpp:1660) sets `canAlly = true` for any friend (~1976). There is no chance roll. Limits are `allowedFollowers = min(8, max(4, 2*leadership/20))` (~1942) and, for named non-humans, leadership + CHR >= 60 (~1930).
  - Prices: `Item::buyValue(player)` (items.cpp:6496) and `sellValue(player)` (6564). Callers are shops.cpp:210-233 (client check and charge) and net.cpp:7988 (server charge). `buyValue(clientnum)` is also used at generation time for sorting (monster_shopkeeper.cpp:1074), which is harmless.
  - Shop greeting is a client-side random lang line: `shopspeech[player] = Language::get(194 + rand%3)` (net.cpp:~4800 `SHOP`, shops.cpp:~119).
  - NPC chatter is `handleMonsterChatter` (actmonster.cpp:12385), lang 2700 + (type-1)*10, `type:seq` or `type:rand` header.

### 1.2 Design

**Two scores per player**, each a signed 16-bit half of one `Sint32` (`MISC_FLAGS[31]`), range -100..+100:
- **Renown (R)**, low 16 bits of `MISC_FLAGS[31]`: how common folk and merchants regard you. Moves fast.
- **Alignment (A)**, high 16 bits of `MISC_FLAGS[31]`: good/evil. Moves slowly. Optional; ship R first.

Indices 30 and 31 were unused (grep of `MISC_FLAGS\[3[01]\]` and `STAT_FLAG_* = 3x` found nothing; stat.hpp:346 declares `MISC_FLAGS[32]`, highest named flag is 29). Player MISC_FLAGS are already copied into every save (scores.cpp:5782-5785) and restored (6583-6585, guarded by `c < p.MISC_FLAGS.size()`). Old saves therefore load as 0 (neutral) with no migration. Slot 30 is taken by feats (`STAT_FLAG_WR_FEATS`, party/feats spec). Add `STAT_FLAG_WR_REPUTATION = 31` next to stat.hpp:271, packed as two signed 16-bit halves: low = Renown, high = Alignment. Accessors `WR::renown(stats)` / `WR::alignment(stats)` and setters `WR::setRenown` / `WR::setAlignment` clamp to int16 (and to -100..+100) and leave the other half untouched. On non-player Stats slot 31 means "recruit kit" (`STAT_FLAG_WR_KIT`, same index); followers have no reputation. `clearStats` (stat.cpp ~455) zeroes all slots but 4, so new characters start at 0/0; old saves load as 0 for both. Note MISC_FLAGS of the *player's* stats are not net-synced generically, so add a packet (below).

**Events** (all server side, one helper `WR::repEvent(int player, int dR, int dA, const char* why)` that clamps, flags dirty and prints a log line):

| Event | Hook point | R | A |
|---|---|---|---|
| Wanted raised from NO to any level (first offence) | `setWantedLevel`, the `h.wantedLevel == NO_WANTED_LEVEL && wantedLevel > NO_WANTED_LEVEL` block, actmonster.cpp:~575 | -10 | -5 |
| Hit a shopkeeper | `onShopkeeperHit`, before the `wr_trader` early return (so traders count too) | -5 | -3 |
| Killed a shopkeeper | `onShopkeeperDeath`, same place | -25 | -15 |
| Accessory | `setWantedLevel` accessory branch | -3 | 0 |
| Killed a villager or other peaceful human (`type == HUMAN`, `monsterForceAllegiance == ALLY`, or `STAT_FLAG_NPC != 0`) | `awardXP` victim block beside entity.cpp:19248 | -20 | -12 |
| Killed a recruitable adventurer who had not turned hostile | same place, `RECRUITABLE` | -10 | -6 |
| Quest completed | quest code | +5..+15 | +3..+8 |
| Dialogue choice marked in JSON | dialogue code | any | any |
| Entering a new floor | `loadnextlevel` branch near game.cpp:2288 | drift 1 toward 0 for R only | none |

`awardXP` caveat: `this` is the killer and `src` the victim; `player` (entity.cpp:18695-18698) is set only when the killer is an `actPlayer`. A follower's kill goes through the leader branch (entity.cpp:~19393 "NPCs with leaders award equal XP to their master"). Whether that branch re-enters `awardXP` for the leader `[UNVERIFIED]`; for follower kills of villagers use `monsterAllyGetPlayerLeader()` (as `onShopkeeperDeath` does at actmonster.cpp:690-701).

**Why not just reuse wanted?** Wanted is binary-ish, per race entry, and resets in the Mages Guild. Reputation is the long memory. Keep wanted exactly as is for shopkeeper hostility; reputation adds *soft* effects and never makes a shopkeeper newly hostile, except via the "Outlaw" rule below.

**Reactions** (tiers: Infamous <= -60, Disliked -59..-20, Neutral -19..19, Liked 20..59, Hero >= 60):
- **Prices.** In `buyValue`/`sellValue` apply after the final `std::max/min`: buy x `f`, sell x `1/f`-ish, with f from 1.25 (Infamous) down to 0.85 (Hero). Applied only when `player >= 0`. Mysterious merchants (store type 10) are exempt. This must be computed identically on client and server, so the client needs R (packet below).
- **Recruit gate.** In `makeFollower` just before `tryAlly` is used (actmonster.cpp:~1913): a `HUMAN` with `RECRUITABLE` or `ALLY` allegiance refuses at R <= -40 (new message). Hero tier counts +10 toward the leadership + CHR check at ~1930, and +1 `allowedFollowers` capped at 8 (the `numFollowers >= 8` message check at ~2121 is the hard cap).
- **Villagers turn on you.** Crossing R <= -50 makes the server set `monsterForceAllegiance = MONSTER_FORCE_PLAYER_ENEMY` for every village villager on the floor (iterate `map.creatures`, tagged by `wrNameVillagers`, wicked.cpp:1874) and call `serverUpdateEntityStatFlag(e, 20)` (net.cpp:771, as actgeneral.cpp:3952 does). Forced allegiance is checked before the tables (entity.cpp:19705-19727), so no `checkEnemy` edit is needed. New villagers read R at spawn. This is one-way for the floor. "Guards" are simply the villagers (or a named guard variant in the village room) at tier Infamous.
- **Dialogue lines.** Shop greeting: client picks a rep-tiered line from the JSON (below) instead of lang 194-196 when R is not neutral. Villager chatter: dialogue JSON `when` conditions on `rep`.
- **Outlaw rule (optional).** At R <= -80 wandering traders do not stop for the player (skip the `playerNear` stop in `wrTraderTick`, wicked.cpp:1774).

### 1.3 Multiplayer

Per-player, server authoritative (matches `buyValue(player)` and `SHPH`). Co-op witness rule, mirroring the accessory logic: players within `sightranges[SHOPKEEPER]` with line of sight of a crime take half the penalty. Village hostility uses the *worst* R among players present (a single hostile flag per villager).

New client-bound packet `WRRP` (name unused: grep shows only `WRKC`/`WRKO`, net.cpp:6601/6614/9296): `[4]=player, [5..8]=the packed `MISC_FLAGS[31]` value (R low half, A high half)`. It writes only slot 31 and never touches slot 30 (feats, `WRFT`). Send on change, on join, and with the 15 s refresh next to `serverSendClientUpdate` (game.cpp:2787). Handler goes in `clientPacketHandlers` (net.cpp:2644) writing `stats[player]->MISC_FLAGS[31]`; copy the `ASSU` handler (net.cpp:6536) as the template.

### 1.4 Save compatibility, effort, risks

- Save: nothing new; the slots ride on player stats. Old saves and saves from builds without the feature load as 0.
- Effort: 1 day. Risk: price mismatch if a client misses a `WRRP` (shop shows one price, server charges another; the server charge at net.cpp:7988 uses `buyValue(client)` with the server's copy of R). Mitigation: resend with the shop open (`startTradingServer`, shops.cpp:98).
- Risk: only shopkeepers consult `Item::buyValue`; the fixed minetown shops are covered the same way.
- Risk: a griefing co-op player with a bad R changes prices only for themselves (per-player). Villager hostility is shared on the floor; accepted.

## 2. Dialogue choices with consequences

### 2.1 What exists

- **Click path.** A click sets `MONSTER_CLICKED` (actmonster.cpp:4667; set from net `client_selected`). Branch at 4783-4795: `STAT_FLAG_NPC == 0` goes to `makeFollower` (recruit); non-zero goes to `handleMonsterChatter` (12385). Shopkeepers go to `startTradingServer` (4935/4943). Note: the 0.3.0 village villagers have `STAT_FLAG_NPC == 0` and the ALLY flag, so a human player clicking one reaches `makeFollower` and, with a friend, can **recruit** them (`canAlly` for human players, ~1976). Whether this is intended `[UNVERIFIED]`. Quest givers fix it: give them a non-zero NPC type.
- **NPC flag layout.** `STAT_FLAG_NPC` low 8 bits = type, bits 8..23 = 4 bits "last line said" per player (actmonster.cpp:12396-12464). Non-zero NPC also confines wandering to the path box (actmonster.cpp:6132-6153) and blocks recruiting, both desired for villagers.
- **Output.** `createDialogueTooltip(uid, DIALOGUE_NPC, fmt, ...)` (ui/GameUI.cpp:41808). On the server it forwards to a remote player with packet `BUBL` (net.cpp:6335, receives uid, type, text). So any server code can speak a bubble to any player.
- **Existing choice UIs.** There is no general dialogue-choice UI.
  - Follower wheel `FollowerRadialMenu` (interface.hpp:1610, per player `FollowerMenu[]`, JSON layout `data/follower_wheel.json` loaded by `loadFollowerJSON`, interface.cpp:1633). It is an 8-way wheel tied to `followerToCommand` and the `ALLY_CMD_*` enum (monster.hpp:768-787); commands go to the host via `ALLY` (net.cpp:1509 client send, 9063 server handler).
  - `CalloutRadialMenu` (interface.hpp:1735).
  - `binaryPromptGeneric` / `monoPromptGeneric` (ui/MainMenu.cpp:1540, 1809) are file-`static` and menu oriented; not reusable in game `[UNVERIFIED]` beyond reading the declarations.
  - In-game panels are `Frame`/`Button`/`Field` objects (ui/Frame.hpp etc.), e.g. `createVoicePromptFrame` (ui/GameUI.cpp:960) and the shop GUI (`Player::ShopGUI_t`, player.hpp:1198, interface/shopgui.cpp:381).
- **Data loading template.** `FollowerRadialMenu::loadFollowerJSON` (interface.cpp:1633): `PHYSFS_getRealDir`, rapidjson. WR layered folders: `WR::layeredRealDirs` (wicked.cpp:1351), wr-data mounted at init.cpp:86. Use `data/wr_dialogue.json` so it overlays like other data.
- **Save store.** `SaveGameInfo::additional_data` is a vector of name/value string pairs (scores.hpp:777; serialised at 798). WR already writes `wr_route` (scores.cpp:5632) and reads it in `loadGame` (6423-6430, inside `!info.hiscore_dummy_loading`). It is hashed (scores.cpp:5506) and the hash is computed at 6062, after line 5632, so new pairs pushed there are covered. Player `Stat::attributes` are **not** saved (scores.cpp:5787, 6587), only follower attributes are (5996). Do not use stat attributes for persistence.

### 2.2 Design

**Flags store** (`wicked.cpp`): `std::map<std::string,int> wrFlags;` Keys `g.<name>` (party-wide) and `p<slot>.<name>` (per player). Functions `WR::flagGet/flagSet/flagAdd`. Server only; clients never need raw flags because the server sends resolved dialogue nodes.
- Save: in `populateFromSession` after scores.cpp:5632 push `("wr_flags", "k=v;k=v;...")` and `("wr_quests", ...)` (section 3). Keep under about 2 KB. Reject `;` and `=` in keys.
- Load: in `loadGame` beside 6423-6430; `WR::reset()` (wicked.cpp:293, called at menu.cpp:8703, 10200 and scores.cpp:6423) clears the store for new games.
- Old saves: keys absent mean empty store.

**Dialogue data** `data/wr_dialogue.json` (English text inline, no lang ids; lang ids 7000-7998 look free since the file ends at 7999 END, but inline text avoids the `END` sentinel question):

```
{ "version": 1,
  "npcs": { "burg_elder": { "nodes": {
     "start": { "when": [ {"rep_min": -49} ],
                "text": "Thieves hit the mill again. Will you help us?",
                "choices": [
                  {"text": "I will.",        "set": {"g.mill": 1}, "quest": "mill_thieves", "rep": 3,  "next": "end"},
                  {"text": "What's in it for me?", "next": "pay"},
                  {"text": "Not my problem.", "set": {"g.mill": -1}, "rep": -2, "next": "end"} ] },
     "pay":   { "text": "Forty gold and our thanks.", "choices": [ ... ] } } } } }
```
Fields: `when` (all must pass): `flag` (name, eq/min/max), `rep_min/rep_max`, `align_min/max`, `quest` state, `depth_min`. Choice effects: `set`, `add`, `rep`, `align`, `quest`, `give` (item and count), `gold`, `next`, `cost`. First node whose `when` passes is the entry. `<= 4` choices.

**Hook.** In the click branch at actmonster.cpp:4783-4795, before `makeFollower`/`handleMonsterChatter`, call `WR::onNpcTalk(monsterclicked, my, myStats)`; if it returns true the click is consumed. Role is assigned to villagers in `wrNameVillagers` (wicked.cpp:1874): choose deterministically from tile position and `mapseed` (so it is stable, since attributes are lost on reload), set `MISC_FLAGS[STAT_FLAG_NPC] = WR_NPC_BASE + role` (a type with no lang block is fine, `handleMonsterChatter` returns early when `numLines == 0`, actmonster.cpp:12425-12432), and mark it with an attribute `wr_npc=<id>`. The attribute is runtime only; that is fine because the level regenerates and `wrNameVillagers` re-tags.

**UI, two phases.**
- **Phase 0 (no UI, ships first).** Linear offers only: NPC speaks node text as a bubble (`createDialogueTooltip`, or `BUBL` for remote players) ending in "(click again to accept)". A second click within 10 s on the same NPC accepts choice 1; walking away or waiting declines. Costs about 60 lines and is MP-correct since only server clicks matter.
- **Phase 1 (real choices).** A per-player `Frame` ("wr dialogue") with the NPC text and up to four `Button`s, built like `createVoicePromptFrame` (ui/GameUI.cpp:960) and parented to the HUD frame (`hudFrame`, ui/GameUI.cpp:12710). It opens on `WRDL`, sets `players[p]->shootmode = false` the way the shop GUI does (see `openStatusScreen`, player.hpp:835) and returns the pick via `WRDA`. Gamepad: use Barony's existing widget navigation (`Widget` in ui/Widget.hpp; `[UNVERIFIED]` exact calls). Do **not** extend the follower wheel; it is coupled to `followerToCommand` and `ALLY_CMD_*`.

### 2.3 Multiplayer

Server runs the node logic and holds the session. New packets:
- `WRDL` (server to the talking client): `[4..7]=npc uid, [8]=node id, then text and up to four choice strings (NUL-separated, under 900 bytes)`. Sent with `sendPacketSafe` the way `createDialogueTooltip` sends `BUBL` (ui/GameUI.cpp:41829-41836).
- `WRDA` (client to server, in `serverPacketHandlers`, net.cpp:6947): `[4]=player, [5..8]=npc uid, [9]=node id, [10]=choice`. Server re-resolves the node from its own session table, ignores stale node ids, and requires the player entity to be within `TOUCHRANGE` of the NPC (the shop does this check at actmonster.cpp:8592-8650). Never trust the player index in the packet alone (existing handlers such as `ALLY` do, net.cpp:9063; do better). One open dialogue per NPC at a time; put it in state 4 TALK so it stops wandering (`skill[0] = 4` as `startTradingServer`, shops.cpp:~165).
- Who chooses: the player who clicked. Effects on `g.` flags apply party-wide; `p<slot>.` flags and rep apply to the chooser only.

### 2.4 Effort and risks

Phase 0: 1 day. Phase 1: 3-4 days (frame, controller focus, text wrap, localisation of buttons). Risks: save size of flags (cap at 2 KB and log on overflow); `STAT_FLAG_NPC` non-zero villagers lose recruitability, which also removes a possible exploit; NPCs killed mid-dialogue (check the uid on every `WRDA`).

## 3. Quests, villagers and rare merchants

### 3.1 What exists (0.3.0)

- Village rooms `Village` per set are rolled 35% per level via `map_rng` (maps.cpp:1569-1593, placement 2090-2100), built by `tools/villages.py`, which writes two houses, a fountain, a shopkeeper and ALLY humans. Monsters and traps are disabled in the room.
- `WR::livingWorldTick` (wicked.cpp:1906) runs server-side every tick, resets per-floor state when `mapseed` or `currentlevel` changes, and rolls once, 3 s after floor start (`rolled`): 35% adventurer party, 25% trader. Helpers: `wrRandomOpenSpot` (1421), `wrSpawnAdventurerParty` (1524), `wrFinishAdventurers` (1549), `wrSpawnTrader` (1747), `wrTraderTick` (1774), `wrNameVillagers` (1874), `wrIsTown` (~1899). A freshly spawned monster is initialised by Barony a tick later; `skill[3] >= 2` means ready (used at 1774-ish and 1884).
- Traders: `summonMonsterNoSmoke(SHOPKEEPER, ...)`, store type from `MISC_FLAGS[STAT_FLAG_NPC] = store + 1`, one of arms, jewelry, potions, food, tools, hunting.
- Shop stock: `initShopkeeper` (monster_shopkeeper.cpp:139) rolls `monsterStoreType` (252-271; 14 means mysterious/type 10), `numitems = 10 + rand%5`, level-curve items by `shoplevel = currentlevel` (`itemLevelCurveEntity`, items.cpp:336), blessing by depth, then sorts into the grid by `buyValue` (1065-1110) and appends consumables. Stock is a list in `myStats->inventory`; the client gets it item by item at open (`SHPI`, shops.cpp:~145-185). The mysterious merchant (type 10, monster_shopkeeper.cpp:995-1040) sells a fixed table keyed by orb/WR key (`shopkeeperMysteriousItems`, shops.cpp:33-38). Items can be gated by trading skill (`itemRequireTradingSkillInShop`, sent in `SHPI` bits 4-7, shops.cpp:~170). All WR gear items exist (BLOODSTONE_AMULET 636, FOREMAN_GOGGLES 637, YETI_MANTLE, INQUISITOR_*, symbols, GOLDEN_KEY 651; items.hpp:575, 651, 661-662).
- Reward plumbing: `itemPickup(player, item)` gives an item to anyone, and on a server it already sends `ITEM` to remote clients (items.cpp:4088, 4141-4155). Gold: set `stats[p]->GOLD` and send `GOLD` (net.cpp:4788, pattern at entity.cpp:19360). Bounty-style kill reward: entity.cpp:19339-19360.

### 3.2 Quest model

Quest record in the flags store (so it saves and syncs): `q.<id> = stage` (0 none, 1 active, 2 ready, 3 done, -1 failed) plus `q.<id>.n` progress and `q.<id>.p` owner slot. Definitions in `data/wr_quests.json`:

```
{ "mill_thieves": { "type": "kill", "target": "rat_king", "depth": [4,7],
    "title": "...", "reward": {"gold": 60, "items": [{"item":"POTION_HEALING","n":2}], "rep": 8, "align": 4},
    "turnin": "any_villager", "expires_floors": 4 } }
```

**Persistence rule (critical).** The giver's village is gone after the next floor. Therefore:
- Every quest has a `turnin` that can be satisfied on later floors: `"any_villager"` (any role NPC in any village/town, on any later floor), `"trader"` (any wandering trader, via the dialogue hook), `"minetown"`, or `"recipient"` (a named NPC the quest spawns on a target floor).
- Accepting is instant and the tracking is global; leaving a floor never fails a quest except `expires_floors`.
- Because saves happen only at floor start, accepting then quitting loses the acceptance. That matches how loot behaves.

**Types that fit Barony:**
1. **Kill a named monster** (`target` is a custom-monster JSON, same loader as `rat_king*.json`; spawn with the runtime recipe at actsummontrap.cpp:152-185: `summonMonster` actmonster.cpp:1322, then `seedEntityRNG`, then `createMonsterFromFile`). On the first `rolled` pass of livingWorldTick on a floor inside `depth`, spawn it at `wrRandomOpenSpot(12, ...)` with a distinct name and drop. Completion: in `awardXP` at the kill block (entity.cpp:~19336-19350, where bounties are checked) test victim name/attribute `wr_quest` against active quests whose owner slot matches the killer or the killer's leader; set stage 2. `[UNVERIFIED]` that followers' kills reach this block (see 1.2).
2. **Fetch from deeper** (`item` + `n` + `depth`, e.g. a WR gear piece or a named quest item). Place one with `newItem` on a floor item entity or in a monster's inventory at spawn. Turn-in checks `stats[p]->inventory` for host and local players; for a remote client the client sends the check (`WRQT`, below) and the server trusts it as `SHPS` does (net.cpp:8097). Removal uses `consumeItem` (items.hpp:985) client side.
3. **Rescue / escort**: a captive `HUMAN` (`RECRUITABLE`) spawned in the living-world roll; the quest completes when the player reaches the next floor with the rescued human still in `FOLLOWERS` (`makeFollower` actmonster.cpp:1660; `forceFollower` at 11325 is the scripted join). Check at floor change via `stats[p]->FOLLOWERS` (scores.cpp:5956 shows the iteration). Followers are saved with attributes (scores.cpp:5996), so a tag attribute `wr_rescue=<quest>` survives a save.
4. **Deliver**: item given by the giver into the player's inventory (`itemPickup`), with a `recipient` NPC spawned on a later floor by livingWorldTick (same mechanism as the traders: pending list, init wait). Dialogue node `deliver` consumes it.

**Hooks:** accept via dialogue `quest` effect; progress in the kill/pick/follower checks above; completion by dialogue node `complete` when stage is 2; rewards via `itemPickup`, GOLD packet and `WR::repEvent`; an on-floor-start sweep in livingWorldTick increments `q.<id>.floors` and fails expired quests.

**Journal.** Client needs the active quest list: `WRQL` (server to client): `[4]=player, [5]=count, then (id u8, stage u8, n u8)*`. Show with `messagePlayer` on update (no new UI in phase 0); a journal tab later `[UNVERIFIED how to add to the character sheet]`.

### 3.3 Quest-giving villagers

Give each village a role set in `wrNameVillagers`: elder (quest giver), merchant (existing shopkeeper), guard, commoner (rumours). A quest giver in a village that has no free quest says a rumour line instead. Also apply the roles to minetown's added townsfolk (`wrIsTown`, wicked.cpp:~1990). Role pick must be derived from position + `mapseed` so it is stable. `tools/villages.py` needs no change unless you want a fixed elder; stable derivation avoids touching map data (`person` entity fields at villages.py:`_entity`).

### 3.4 Rare-stock travelling merchant

Reuse `wrSpawnTrader` (wicked.cpp:1747) with a `rare` flag (about 8% of trader spawns, depth >= 3, forced when a quest rewards it):
1. Spawn as today (store type from the list). Add the uid to a new `wrPendingRare` list.
2. In `livingWorldTick`, once `e->skill[3] >= 2` and `initShopkeeper` has finished, append 2-4 rare items to `st->inventory` with `newItem(type, status, beatitude, count, appearance, identified, &st->inventory)` and give each a free grid cell (`item->x/y` < `Player::ShopGUI_t::MAX_SHOP_X/MAX_SHOP_Y`; the grid placement code is monster_shopkeeper.cpp:1065-1110 and `getShopFreeSlot`, interface/shopgui.cpp:57). Must happen before the first `startTradingServer`, which streams the inventory (shops.cpp:~145).
3. Pool in `data/wr_rare_stock.json`: `[{ "item": "BLOODSTONE_AMULET", "weight": 3, "min_depth": 5, "price_mult": 3.0, "min_renown": 20 }, ...]`. Resolve names through an explicit table in `wicked.cpp` (do not rely on `itemNameStrings`; review-v0.3.0 notes its 641-entry layout with the WR names).
4. Price and gating: no new `Item` field and no new packet. Add `WR::isRareStock(type)` and apply a flat multiplier (the JSON `price_mult`, looked up by type) after the clamp in `buyValue` (items.cpp:6496), so the client display and the server charge (net.cpp:7988) agree. Gate by `min_renown` in `buyItemFromShop` (shops.cpp, function after line 190; refuse with a message). `itemSpecialShopConsumable` (items.cpp:6536-6542) is the model for a per-item multiplier but would need a new `SHPI` bit.
5. Mark the trader so it is more careful: it keeps the existing escort guard (`wrSpawnTrader`, wicked.cpp:1766-1768) with probability 100%. Quest hook: dialogue `trader` lets players ask "any rumours?" which can hand out a `turnin: trader` quest.

### 3.5 Multiplayer

Entirely server-side spawn (livingWorldTick returns for `CLIENT`, wicked.cpp:1906-1909; it uses `local_rng`, which review F7/2 notes is only consumed on the host). Packets: `WRQL` and `WRQT` (client turn-in claim), plus the dialogue packets from section 2. A quest accepted by one player is owned by that slot; `q.<id>.p` stops another player's kills counting. Shared quests (`"shared": true`) pay all present players.

### 3.6 Effort and risks

Quest core plus kill/fetch/deliver: 3 days; rescue/escort: 2 days more; rare merchant: 1 day. Risks:
- **Stale uids (review F2):** wicked.cpp:1912-1925 resets only on seed/level change and `entity_uids` restarts at 1 on every load (menu.cpp:8650). Pending quest spawns keyed by uid must also reset on a level-load counter, or they alias unrelated entities.
- **Trader/party tag loss (review F4):** `wr_trader` is a non-saved attribute. Only relevant if mid-floor persistence exists `[UNVERIFIED]`; assume none.
- **Packet size and trust:** quest turn-in from a remote client is trusted; acceptable for co-op, noted.
- **Balance:** rare gear plus rep discounts stack; clamp total discount at 0.80 and put rare items only behind `min_renown`.
- **RNG:** use `local_rng` only for spawn choices on the host. Never consume `map_rng` in this feature (maps.cpp:1299; desync). The village roll consumes it unconditionally already.

## 4. Implementation order for Deck

1. `STAT_FLAG_WR_REPUTATION` and the `WR::renown/alignment` accessors, `WR::repEvent`, `WRRP`, the three event hooks in `actmonster.cpp`, and the price multiplier after the clamp in `items.cpp`. Test with `WR_TEST_LIVING`-style env hooks (wicked.cpp tests) and a hit on a shopkeeper.
2. Flags store, `additional_data` read/write (scores.cpp:5632, 6423), `data/wr_dialogue.json` loader, role assignment, phase 0 click-to-accept.
3. Quest core with kill and deliver, `WRQL`, rewards.
4. Rare merchant. 5. Phase 1 dialogue frame, rescue/escort.

## 5. Not verified

Runtime behaviour (nothing was built). Whether follower kills reach the `awardXP` player-kill block. Whether runtime-spawned entities survive a save/load, and whether any floor can be revisited. Controller navigation calls for a new `Frame`. How the loader treats lang ids near the `7999 END` sentinel (avoided by inline JSON text). Whether recruiting village ALLY humans is intended. Minetown map contents and village room sizes (assets are not in the tree). The exact `shops.cpp` line range of `buyItemFromShop` (read at 136-250, not fully).
