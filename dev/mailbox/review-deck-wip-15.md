# Review of deck-wip 0033 (random kits, Conjurer summons, achievements)

Code reading of 0033 applied on deck-wip 0001-0032 (applies cleanly). Not built or run. Cloud re-checked H1, H2, H3, M1, M2, M3 and L5 against the code; the rest are as the reviewer found them.
Note: the Conjurer challenge-run race check is already in the tree from 0031/0032 (MainMenu.cpp ~13946); 0033 does not touch it.

Tree: deck-wip 0001-0033. Line numbers refer to the patched tree. This is a read-only review. I did not build or run anything.

## Summary of findings

| ID | Sev | One line |
|----|-----|----------|
| H1 | HIGH | Kit is seeded with `uniqueGameKey`, but `initClass` runs in the lobby before the key is set for this game. Each machine uses a stale, possibly different key, so worn gear differs between host and client (and between runs of a seeded run). |
| H2 | HIGH | Summon role and gear are seeded by entity uid, but a summon gets a new uid on every stair transfer and save load. Role, weapon and gear are re-rolled each time, which breaks "fixed for its whole life". The ranged class is also lost, because `Stat::allyClass` is never set. |
| H3 | HIGH (policy) | All `disableSteamAchievements = true` became `= false`. Any custom `gameplaymodifiers.json`, `monstercurve.json`, modded or custom maps or Workshop content now still earn achievements, compendium progress, global stats and hiscore upload. Ungated `/wr_warp` and `/wr_route` are now an achievement-farming path. |
| M1 | MED | Starting-kit reroll hits class-defining items (`POTION_EMPTY` for Brewer and Machinist, `GEM_ROCK` for Shaman, `SCROLL_*` and `GEM_LUCK` for specific classes). It can also roll harmful worn items (amulet of strangulation, ring of teleportation) and ignores challenge, seeded and event runs. |
| M2 | MED | Multi-knight bookkeeping: `playerSummonLVLHP`, `STRDEXCONINT` and `PERCHR` are one shared slot, "last level-up writer wins". With several knights of different levels this lowers new-knight level, spell cost and rank, and re-equalizes all knights on every stair or load. |
| M3 | MED | Dismissal counts every follower with `monsterAllySummonRank != 0`: sentinels, Earth Elementals and other summons, not only knights. With the Expert sentinel the cap is `limit + 1`, and the oldest-first order dismisses knights before sentinels. |
| M4 | MED | Names are assigned in the skeleton's init, after `forceFollower` has already sent `LEAD` (as `$skeleton knight`). Remote clients never see the name until a level change. |
| M5 | MED | `/wr_random_kit` is a per-machine cvar. Machines with different values build different worn gear in co-op. `wrIsGun` matches localized item names, so machines with different languages also build different pools. |
| L1 | LOW | `summonNear` can place a skeleton through a wall or into another room (no line-of-sight test), and repeats `summonMonster`'s own ring-1 search. |
| L2 | LOW | Hard-coded English hint string. The `[WR] summon` `printlog` fires on every cast. Mana is not refunded on failure. |
| L3 | LOW | `rerollSummonGear` renames blindly. If the name is not knight or sentinel, it produces `"Velora, "` or `"Velora, <other>"`. |
| L4 | LOW | `ALLY_CLASS_RANGED` has side effects beyond the claimed "keeps its distance": it lets the summon pick up floor bows and quivers and swap weapons. |
| L5 | LOW | Kit tier and value rule differs from the description. Level can go lower than the original, and `max(2,level)+2` and `max(60, 2*gold)` let cheap items jump higher than "within 2, at most 2x". Rerolled items do not re-stack. |
| L6 | LOW | WR test aids (`WR_TEST_CONJURE`, `WR_TEST_*`) mutate LVL and MP without setting the cheat flag. Env-var only. |

The "Conjurer challenge-run race check allows any race" change is not in HEAD's diff (`git show HEAD` touches no race code), so I did not review it.

---

## Findings

### H1. Kit seed uses a stale `uniqueGameKey` (`src/wicked.cpp:4881`, hook at `src/charclass.cpp:5098`)

`uniqueGameKey` is assigned only at game start: `src/ui/MainMenu.cpp:18846-18853` and 25749/28028 for the host, `'STRT'` at `MainMenu.cpp:12147` and `'RSTR'` at `net.cpp:6302` for clients. `initClass` is called from the lobby, before that:
- `MainMenu.cpp:14134` through `17959`, when a class is picked.
- `MainMenu.cpp:19090`, when the lobby is created.
- `MainMenu.cpp:12217`, on every machine, for every other player's class packet.
- `MainMenu.cpp:12595`, on joining.

At that point `uniqueGameKey` is `0` after a fresh launch (`game.cpp:241`), or the key of the previous game on that machine. After game start the equipment is not re-synced. The lobby packet carries only class, race, sex and name (`MainMenu.cpp:12563-12572`), plus equipment only when loading a save. Inside `initClass`, remote players on a client return early once `intro == false` (`if (!isLocalPlayer && multiplayer == CLIENT && intro == false) return;` in each class branch), so there is no later chance to fix it.

Scenarios:
- Host and client have different previous keys, for example the client has just launched (key 0) and the host has played a game. The host's copy of the client's worn weapon, armour, ring and amulet differs from the client's real equipment. The server computes AC and damage from its copy, and visuals can disagree between machines. This contradicts "worn gear matches on every machine".
- First game after launch: key is 0, so every fresh launch gives the same "random" kit for a class.
- Seeded or daily runs (`seededRun.seed`, `MainMenu.cpp:18846`): the kit is not reproducible, because the seed is applied after the kit is built.

Fix:
- Seed the kit from something both machines agree on at lobby time, or defer the reroll to game start. Deferral means a pass in `doNewGame` (`menu.cpp`) or on `STRT`/`RSTR`, after the key is set, over `stats[p]` worn slots for all players and the local inventory, guarded by `!loadingsavegame`.
- If deferred, drop the call from `initClass` or make it a no-op in the lobby.
- Do not use `uniqueGameKey` in the lobby. Use a value that was sent in the lobby, or a stable hash of player slot and class.

### H2. Summon identity and gear are not stable across stairs or saves (`src/wicked.cpp:4986-5013`)

`rerollSummonGear` seeds the role from `summon->getUID()` and the gear from `{uid, rank, k}`. It runs inside `skeletonSummonSetEquipment`, which is called on every init of a summon with `monsterAllySummonRank != 0` (`monster_skeleton.cpp:71`). That includes summons rebuilt after a level change (`game.cpp:2490-2498`, `menu.cpp:9194-9202`) and after loading a save (`scores.cpp:~6930`). Those paths create a new entity with a new uid. The name survives, because it contains `", "` and is not re-rolled.

Consequences:
- Role, weapon and shield change on every stair or load. "Velora, skeleton knight" can be a bow user on floor 3 and a sword user on floor 4. Gear quality and blessing re-roll.
- `monsterAllyClass = ALLY_CLASS_RANGED` is set on the entity only. `Stat::allyClass` (`MISC_FLAGS[3]`), which is what transfer and save use (`game.cpp:2490`, `menu.cpp:9194`), is never written. After a stair the summon is `MIXED` again. If the new role is ranged, it is set again. If it is melee, nothing resets it.
- `wicked.cpp:2097` already shows the right pattern: it writes `st->MISC_FLAGS[STAT_FLAG_ALLY_CLASS]`.

Fix:
- Derive the seed from something persisted, such as a hash of `st->name` (unique after naming), or store a seed in `st->attributes` (for example `setAttribute("wr_seed", ...)`). Attributes are saved and copied; see `scores.cpp:~6990`.
- Set `st->allyClass` as well as `summon->monsterAllyClass`.
- Set `monsterAllyClass` explicitly in both directions (`MIXED` for melee).
- Make the gear reroll idempotent: skip it if the attribute is already present and only re-apply on rank change.

### H3. Achievements gate removed globally (`scores.cpp:2823`, `mod_tools.cpp:11440-11457`, `maps.cpp` ×7, `menu.cpp` ×5, `game.cpp` ×2, `net.cpp:2439/2448`)

Nothing sets `Mods::disableSteamAchievements = true` any more (`grep` finds no `= true`), so it is always false, apart from the explicit resets at `mod_tools.cpp:11651/11840` and `MainMenu.cpp:28781`. The flag was the only thing that disabled achievements when:
- `gameplaymodifiers.json` or `monstercurve.json` is present (`verifyAchievements`);
- a map hash mismatches (`verifyMapHash`);
- the level list is modded (`physfsIsMapLevelListModded`);
- `items.json` differs (`scores.cpp:2821`).

The first two let a player apply HP, XP or damage multipliers or custom monsters and still earn achievements and compendium progress. `allowedCompendiumProgress()` (`mod_tools.cpp:17712`), `steam.cpp:846/993/1347`, `playfab.cpp:1496` (hiscore/global stat upload) and `AchievementObserver::updateGlobalStat` (`scores.cpp:5286`) all key off this flag and `CONDUCT_MODDED_NO_ACHIEVEMENTS`. `CONDUCT_MODDED` alone does not block anything. Modded WR runs may therefore now be uploaded to the official hiscores and global stats. That is a policy question I cannot answer from the tree.

Cheats still disable correctly (verified):
- Console cheat commands require `svFlags & SV_FLAG_CHEATS` (`consolecommand.cpp:433` and many more, including `/gimmeconducts`).
- `/enablecheats` sets the flag (`consolecommand.cpp:5939`).
- `scores.cpp:2815-2818` sets `CONDUCT_CHEATS_ENABLED`, and achievements check it (`steam.cpp:~850`).
- Starting on floor != 0 sets it (`menu.cpp:8711`).
- `allowedCompendiumProgress()` also tests `SV_FLAG_CHEATS`.

Not gated, so they now count toward achievements and compendium:
- `/wr_warp`, `/wr_route` and `/wr_secretstart` (`wicked.cpp:39-109`). `/wr_warp` takes side-area exits with no cheat check.
- `/debugkeys`, which is upstream, and some debug keys that check only `enableDebugKeys`.

Suggestions:
- Gate the WR debug commands on `SV_FLAG_CHEATS`.
- Rather than removing the flag globally, keep it for non-WR modifications: for example skip the disable only when the loaded `items.json` or map hash equals the shipped WR hash, and keep disabling for user `gameplaymodifiers.json`, `monstercurve.json` and unknown maps.
- Consider whether leaderboard and global-stat upload should stay off for a modded game.

### M1. Starting-kit reroll content problems (`src/wicked.cpp:4830-4870`)

- Source items are not filtered for class-defining items. The only exclusions are quivers and `SACRIFICIAL_DAGGER`. Kits that depend on specific consumables are broken by the reroll:
  - `POTION_EMPTY` ×3 for Brewer (`charclass.cpp:2558`) and ×2 for Machinist (`:3020`), category `POTION`, so they become random potions. This kills the alchemy loop.
  - `GEM_ROCK` ×3 for Shaman (`:2713`).
  - `GEM_LUCK` for Joker (`:1960`).
  - `SCROLL_SUMMON` (`:1497`) and similar class-flavour scrolls.
  - `SCROLL_LEGEND` for Tourist (`:4911`).

  Suggest: skip sources with `items[type].level < 0`, `POTION_EMPTY`, and class-specific item lists, or reroll only categories where the class does not depend on the exact type.
- The pool can contain harmful worn items. For example `AMULET_STRANGULATION` (`items.hpp:75`) or `RING_TELEPORTATION` (`items.hpp:127`) could replace a starting amulet or ring. I cannot see `items.json`, so I do not know whether their level is >= 0 and whether they pass the value cap. Please check; if so, add a blacklist for the worn slots (amulet and ring).
- It does not skip challenge, seeded or event runs (`gameModeManager.currentSession.challengeRun`, `CHEVENT_BFG` and so on) where the loadout is part of the rules.
- For the local player, a rerolled consumable can end up as the same type as another stack and not merge.

### M2. `playerSummon*` bookkeeping with several knights (answer to Q2)

Storage and use:
- `playerSummonLVLHP`, `playerSummonSTRDEXCONINT` and `playerSummonPERCHR` (`MISC_FLAGS[6..8]`; the sentinel uses `[9..11]`) are written in two places: when a knight levels up (`entity.cpp:4283-4309`, `leaderStats->... = myStats->...`) and at its first init (`monster_skeleton.cpp:~83-125`, only when the slot is 0).
- They are read by every new knight's init (`monster_skeleton.cpp:83-96`) to copy LVL, MAXHP, STR, DEX, CON, INT, PER and CHR.
- They are also read for the new knight's rank (`actmagic.cpp:14323`, `>>16` over 5).
- They are read for the spell cost (`spell.cpp:848`, `5 * (LVL/5)`).
- They are sent to the owning client (`net.cpp:1406`, `5731`).
- There is no write on death, dismissal, stair transfer or save. These slots are only written by level-ups and the first-init branch.

What breaks with several knights:
- "Last level-up wins". Knight A (LVL 12) and knight B (LVL 6) both exist. If B levels to 7 afterwards, the slot is overwritten with LVL 7, HP, stats and rank. The next cast starts a new knight at LVL 7, and the spell cost drops by 5 mana.
- On every stair transfer and save load, each knight's init reads the shared slot (`monster_skeleton.cpp:83-96`), so every knight is reset to the last writer's LVL, MAXHP and stats, and all get rank from `(playerSummonPERCHR & 0xFF00) >> 8` (`game.cpp:2494`, `menu.cpp:9198`).
- Before this patch there was only one knight, so the slot always matched it.

Fix: on writes (`entity.cpp:4283-4309`), only overwrite when `myStats->LVL >= stored LVL` (or compute max over live knights). On transfer, rank and stats should come from the knight's own saved stats, not from the shared slot. Alternatively, store per-knight stats and only use the slot as the "level a fresh knight starts at".

### M3. Dismissal counts and order (`src/magic/actmagic.cpp:14288-14320`)

Correct points:
- It uses `stats[caster->skill[2]]->FOLLOWERS`, so it is the casting player's followers only.
- It skips HP <= 0 and the new `monster`.
- `monster` is not yet in the list (added by `forceFollower` later), so `f != monster` is redundant but harmless.
- Dismissal happens after a successful spawn, so a failed spawn costs nothing.

Problems:
- It counts every follower with `monsterAllySummonRank != 0`: sentinels, and Earth Elementals (`actmagic.cpp:21410` sets rank 1). Casting Earth Elemental (`castSpell.cpp:3736`) still kills all summons at once.
- With the Expert sentinel (`spawnSecondAlly`), each cast adds two. Limit 3 (LVL 10): `keepOld = 2`, so after a cast you can have 2 old + knight + sentinel = 4, which is `limit + 1`. The loop dismisses the oldest first, so you can lose old knights while old sentinels stay.
- The cap is on all summons, but the name and doc say "knights".

Fix: count knights and sentinels separately, or count "pairs"; restrict the count to `type == SKELETON` and `special_npc` attribute knight or sentinel; or decrement `keepOld` by 1 when `spawnSecondAlly` will fire.

### M4. Name is assigned too late for remote clients (`wicked.cpp:4989-5003`, `net.cpp:5481`, `actmonster.cpp:11458`)

At the time `actParticleSapCenter` calls `forceFollower`, the name is still exactly "skeleton knight". `forceFollower` (`actmonster.cpp:11440-11470`) therefore sends `LEAD` as `$skeleton knight`, and the client sets `clientStats->name` to the plain special name. The unique name is created later, in the skeleton's first act, on the server only. No other packet carries the stat name (only `LEAD`, and `UDIE` for the killer). Result: remote players' party bars show "Knight" until the knights are re-created by a level change, when `game.cpp:2526` / `menu.cpp:9224` send the raw name (`name != getSpecialNPCName`) and the bar suddenly shows "Velora". The host and split-screen players see names immediately.

Fix: pick and assign the name in `actmagic.cpp` right after `setAttribute("special_npc", ...)` and before `forceFollower`, using the summon's uid. Keep the gear and role in `rerollSummonGear`.

### M5. Per-machine inputs to a "deterministic" kit

- `cvar_wrRandomKit` (`wicked.cpp:4819`) is a local console variable. Host with 1 and client with 0 give different worn gear. It is also consulted by `rerollSummonGear`, which is server-only, so it behaves differently depending on the host's setting. Suggest tying it to `svFlags` or a lobby option sent to all.
- `wrIsGun` (`wicked.cpp:4821`) matches substrings in `items[t].getIdentifiedName()`, which is the localized name (`mod_tools.cpp:1631`). Machines using different languages build different weapon pools. In this tree no gun items exist in the item enum, so it is currently dead code except for substring false positives. Use the item id or the tooltip type (`tooltip_ranged`) rather than a name.

### L1. `summonNear` placement (`wicked.cpp:5029-5050`)

- Behavior on total failure is clean: `summonMonster` removes the entity and returns nullptr; the loop ends with `nullptr`. Up to about 49 failed `newEntity` and `Stat` allocations, each consuming a uid and `local_rng` for yaw (`actmonster.cpp:1373`). The `local_rng` use is fine (not a synced RNG).
- `summonMonster` already tries the 8 neighbours (`actmonster.cpp:1424-1462`), so ring r=1 repeats work.
- `entityInsideSomething` only tests the destination tile. There is no line-of-sight or walkability test, so ring 2 can put a skeleton behind a wall, in another room, or in a closed cell. Out-of-map coordinates: not checked here, but `summonMonster` makes the same assumption.
- `double` to `long` conversion into `summonMonster(Monster, long, long, bool)`: fine in C++, but MSVC warns (C4244) if warnings are errors.

### L2. Small items

- `actmagic.cpp:14285` hard-coded English string; use `Language::get` or at least accept it as a WR-only string.
- `actmagic.cpp:14296` logs a `[WR] summon:` line on every cast.
- On spawn failure the mana is spent without a refund.

### L3. Naming guard (`wicked.cpp:4989`)

`const std::string special = st->name;` is used as the suffix without verifying that it is a known special name. If `rerollSummonGear` runs when the name is blank, it writes `"Velora, "`, which no longer matches any special NPC. Guard with `nameMatchesSpecialNPCName(*st, "skeleton knight" / "skeleton sentinel")`.

### L4. `ALLY_CLASS_RANGED` side effects (`actmonster.cpp:14439`, `entity.cpp:26384`)

`monsterAllyClass` only affects pickup and weapon-swap decisions (and the follower wheel for non-summons). Distance-keeping comes from the weapon type. With `RANGED`, a summon will pick up floor bows or quivers and drop its current weapon (`entity.cpp:26384-26395`). Its own gear is `isDroppable=false`, but a swapped-out weapon may still drop (not verified). Uncertain.

### L5. Kit rule vs. description

`wicked.cpp:4845-4846`: `tier = max(2, level) + 2` means level-0 and level-1 items can become level 4, and there is no lower bound. `valueCap = max(60, 2*gold)`. Docs say "level within 2, at most ~2x value".

### L6. Test aids

`wicked.cpp:1033-1073` (`WR_TEST_CONJURE`) sets `stats[0]->LVL = 10` and MP and casts, with no cheat flag. Env-var only, so only a tester would hit it. It also never fires for a normal player.

---

## Answers to the author's three questions

### 1. Other exact-string matches on summon names; client, save, UI, net

Everything name-based that deals with skeleton knight or sentinel goes through `MonsterData_t::nameMatchesSpecialNPCName`, so the new suffix rule covers it. Call sites (all checked): `entity.cpp:4216/4220` (level-up stat weighting, which slot to write), `monster_skeleton.cpp:67/626/630/1602/1840` (init, glow light, equipment), `game.cpp:2492/2496`, `menu.cpp:9196/9200` (rank carry-over on level change), `GameUI.cpp:2416/2422` (party bar). `entity.cpp:29795` is `fire sprite`, which is unaffected.

Places that compare the whole name for equality and are NOT covered by the suffix rule:
- `name == MonsterData_t::getSpecialNPCName(...)` at `game.cpp:2526`, `menu.cpp:9224`, `actmonster.cpp:2258` and `actmonster.cpp:11458` (the `LEAD` packet builders). With a named summon the equality fails, so the raw name is sent instead of `$skeleton knight`. The client handles both forms (`net.cpp:5458-5481`; `strcpy` into `clientStats->name`, which is `char[128]`). That is correct, and the `LEAD` packet limit is `NET_PACKET_SIZE` 512 (`game.hpp:38`), so a ~30-byte name is safe. The server-side name buffer is `Stat::name[128]`, and the generated name is at most about 8 + 2 + 17 = 27 characters.
- On the client, `clientStats->name` is only filled by `LEAD`, and only for the owning player. Other clients have an empty name, so name-based checks (`actSkeletonLimb` glow, `monsterNameIsGeneric`) are already blank there (pre-existing). See M4 for the timing problem.

Other places checked and fine:
- `monsterNameIsGeneric` (`entity.cpp:29771`) uses `strstr(... "knight")` and `"sentinel"`, so named summons stay "generic" (no nametag, generic combat message). Same as before.
- Save and load: followers are saved by name string and restored with `stringCopy` bounded by `sizeof(Stat::name)` (`scores.cpp:6944`). Old saves with the plain special name work: they are renamed on first init.
- Death, kill and compendium: keyed by monster type or `CPDM_*` events, not by name. `UDIE` (`net.cpp:4858`) sends a bounded killer name; the client copies at most 127 bytes.
- `special_npc` attribute (used by `getSpecialNPCBaseModel`) is set separately from the name and is untouched.
- There is no `strcmp(stats->name, "skeleton ...")` anywhere in `src/` (only the commented-out block at `monster_skeleton.cpp:678`).
- Cost: `nameMatchesSpecialNPCName` now copies a `std::string` per call; it is called per frame from the party bar and per limb tick from `actSkeletonLimb`. Minor.
- The suffix rule applies to every monster type, since it is generic. A monster named `"X, <special name>"` of any type would match. Harmless unless something else generates such names.

### 2. Does dropping the cast-time dismissal break the summon-stat bookkeeping?

Not a crash or a corruption: the fields are plain ints written only by level-ups and first init. The semantics break once several knights exist: see M2. In short, the slot is "last level-up wins", new knights and stair-transferred knights are all reset to it, rank is read from it, and the spell cost uses it. Nothing is written on death, dismissal or stair transfer, so those paths are unchanged. M3 covers the counting and order of dismissal.

### 3. Multiplayer sync of `monsterAllyClass`, and RNG determinism

`monsterAllyClass`:
- The server sets `summon->monsterAllyClass` in `rerollSummonGear` without calling `serverUpdateEntitySkill(summon, 46)`, so clients are not told. Clients only get skill 46 when a follower is created via the `game.cpp:2504` / `menu.cpp:9208` paths or when the follow-menu toggles it (`actmonster.cpp:12873`).
- Nothing on clients reads it for summons. The follower wheel's class display (`interface.cpp:3031-3033`, `3092-3094`) and the `CLASS_TOGGLE` activation are skipped for `monsterAllySummonRank != 0`; summons get "Relinquish" instead (`interface.cpp:2428`, `3071-3078`). The only readers are server-side AI (`actmonster.cpp:14439`, `entity.cpp:26384`). So there is no visible desync today. If you later want it shown on the wheel, send skill 46.
- Because `Stat::allyClass` is not set, the value is lost on stair transfer: H2.

RNG:
- Kits (`wrRerollItem`), names, roles and gear (`rerollSummonGear`, `wrRerollSummonItem`) use a local `BaronyRNG` seeded with `seedBytes`. They never touch `local_rng`, `net_rng`, `map_rng`, `map_server_rng`, `map_sequence_rng` or `entity_rng`, so map generation and the shared sequences are unaffected. Verified: `seedBytes` fully determines the sequence (`prng.cpp`), and the pool is built by integer comparisons in ascending item id order. Floating-point `pow` weights are only used by the summon path, which is server-only (`multiplayer == CLIENT` returns), so cross-machine floating-point drift does not matter.
- The kit seed's determinism depends on `uniqueGameKey` being equal on all machines at call time, which it is not in the lobby: see H1.
- `summonNear` failures call `summonMonster` repeatedly, each consuming `local_rng` (yaw) and one entity uid on the server. `local_rng` is documented as "no client synchronization". Uids are server-assigned and sent to clients, so burning some is harmless. Item uids are untouched by the in-place type change.
- `skeletonDie`'s mana refund uses `local_rng` as before.

---

## Checked and found fine

- Item ownership: `wrRerollItem` and `wrRerollSummonItem` only change `type`, `status` and `beatitude` in place, so nothing is freed or leaked, equipped pointers stay valid, item `uid`, `appearance`, `identified`, `count`, `x`, `y`, `node` and hotbar references (by uid) are preserved. `Item probe = *it` is a shallow stack copy used only to call `checkEquipType`.
- `done` set (`std::set<Item*>`) correctly avoids rerolling an item that is both worn and in the inventory. `<set>` is included at the top of `wicked.cpp`.
- Null and bounds: `pool.empty()`, `total <= 0`, `bows.empty()` guarded; `summon` and `st` null-checked; `name` buffer sized by `sizeof(st->name)` with explicit NUL; `first[]` and `last[]` indices use the array size; `Status` range `DECREPIT..EXCELLENT` is valid; `player` range checked in `randomizeStartingKit` and `summonLimit`.
- `summonNear` returns `nullptr` cleanly; `actmagic.cpp` checks `monster` before use; the inner `Entity* monster` at `actmagic.cpp:14370` shadows the outer one as in the original code and reads the outer one through `firstX/firstY` captured before the declaration.
- `stats[caster->skill[2]]` is checked before use; the follower loops tolerate dead `uidToEntity`.
- Dismissal uses the casting player's own follower list; there is no off-by-one for non-Conjurers (limit 1 gives `keepOld = 0`, same as before). Off-by-one with the sentinel is covered in M3.
- `summonLimit`: `std::min(4, 1 + LVL/5)`; `client_classes[player]` is valid on the server for remote players.
- Rank-up path (`entity.cpp:4238`) calls `skeletonSummonSetEquipment`, which calls the reroll; this is consistent with the name match, since both knight and sentinel names match by suffix.
- `skeletonSummonSetEquipment` has no early returns, so the appended reroll always runs.
- Conjured weapon durability: `entity.cpp:11397` and `:14039` already exempt summon skeletons from weapon breakage, so random bows and staffs are not an issue.
- `actParticleSapCenter` returns early on clients (`actmagic.cpp:14093`), so the summon logic is server-only.
- `LEAD` packet size and the 128-byte name buffer are within limits for the generated names (see Q1).
- Party bar: the `", "` split is bounded, falls back to the short name when absent, and uses `std::string(ptr, len)`.
- Cheats still disable achievements and compendium progress (see H3 for the list).
- MSVC (`/std:c++17`): all new code is standard C++17; `<set>`, `<algorithm>`, `<vector>` are available (`wicked.cpp` includes `<set>`, `<algorithm>`, and `main.hpp`). Possible warnings only: double to long (C4244) in `summonNear`, signed/unsigned `% sizeof(...)`, `strncpy` deprecation (used throughout the code base). `static const char* const first[]` and `last[]` do not conflict with macros I could find. `bool allowedCompendiumProgress();` at `wicked.cpp:31` matches the global definition at `mod_tools.cpp:17712`.
- `nameMatchesSpecialNPCName`: the `size() > special.size() + 2` guard prevents out-of-range `compare`; `special == name` handles the old form.
- `LEAD` handling for `$` keys: still works for unnamed summons.

## Not verified

- I could not see `items.json` data, so I do not know which bad amulets and rings are eligible for the kit pool (M1).
- I did not build or run; I did not confirm that the stale-key kit mismatch in H1 produces a visible desync in-game, only that the code path leaves the keys different on different machines.
- Whether swapped-out summon weapons can drop (L4).
- The Conjurer race change.
