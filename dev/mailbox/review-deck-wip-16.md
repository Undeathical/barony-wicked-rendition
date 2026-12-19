# Review of deck-wip 0034 (fixes for the 0033 review)

Code reading of 0034 applied on deck-wip 0001-0033 (applies cleanly). Not built or run. Cloud re-checked U1, U2 and U5 against the code; the rest are as the reviewer found them.
H1 from review 15 is withdrawn: doNewGame (menu.cpp ~8977 host, ~9345 others) re-runs clearStats + initClass at game start, after uniqueGameKey is set.

Line numbers refer to the patched tree. Nothing was built or run. Everything below comes from reading the code. Uncertain items are marked "(uncertain)".

## Findings

### HIGH

**U1. Old sentinels are never dismissed any more, so they pile up (regression from the M3 fix).** `src/magic/actmagic.cpp:14299` and `:14309`
- Both the count loop and the dismiss loop now require `nameMatchesSpecialNPCName(..., "skeleton knight")`.
- Vanilla dismissed every follower with `monsterAllySummonRank != 0`, which includes the sentinel. 0033 counted sentinels against the knight limit. 0034 never dismisses them.
- The second skeleton is spawned whenever `spawnSecondAlly` is true. That is true when INT plus Sorcery/Spell skill is at least `SKILL_LEVEL_EXPERT` (60), at `:14339`. Each cast then adds a new sentinel (`:14390-14420`) and nothing removes the old ones. I found no other dismissal path: grep for sentinel handling finds only the level-up and restore code.
- Scenario: an Expert Conjurer casts Summon 5 times and has 5 sentinels, plus the knights allowed by `summonLimit`. The sentinels also keep following across stairs. Balance and follower-cap problems follow, and each cast costs more CPU.
- Fix: run a second count and dismiss pass for sentinels. Keep 0 old sentinels when a new one is spawned; `spawnSecondAlly` is already known at that point. Or keep the original unified loop but give the knight and sentinel counts separate limits. Sentinels must be dismissed only when the new cast actually spawns a replacement sentinel.

### MEDIUM

**U2. The mana refund can refund more than was paid.** `actmagic.cpp:14289`
- The refund is the full `getCostOfSpell(&spell_summon, caster)`. `castSpell` charges less in several cases:
  - Tome or overcharge halves the cost, at `castSpell.cpp:200-209` and `:746`. In singleplayer the charge is `cast_animation.mana_left`, set in `act_HandMagic.cpp:1031`.
  - A Salamander with the heart effect pays 0 (`castSpell.cpp:214`, `:750`).
  - A Vampire overdraws HP instead of MP, and the refund returns MP.
- Scenario: a tome-cast summon with no room refunds 2x what was paid. This is a small free-mana exploit, but only if the failure can be triggered.
- Failure is hard to trigger. `summonNear` tries about 50 tiles around the target and the caster, and `summonMonsterNoSmoke` already tries 8 neighbours each time. Realistically it fails only when sealed in.
- The refund also does not undo `baseSpellIncrementMP(oldMP - stat->MP, skillID)` at `castSpell.cpp:~865`, which credits the spent MP to skill progress. A refunded failed cast therefore still earns skill progress.
- Fix: record the MP actually drained at cast time and refund that, or `min(that, cost)`. The cost is recomputed 40+ ticks later, and `playerSummonLVLHP` can change in between, so the cost can differ slightly. Accept that, or store the paid cost on the sap particle in a free `skill[]` slot.

**U3. `wrIsGun` depends on the item's localized name, so kit rerolls can differ between machines (pre-existing from 0033, uncertain).** `wicked.cpp:4853`
- It matches English substrings ("flintlock", "musket") in `items[t].getIdentifiedName()`. That string is `item_name_identified`, probably loaded from the language file.
- A host and client with different languages would build different pools for weapons. This feeds into the deterministic kit, which is supposed to be identical on every machine.
- Fix: list the gun item types explicitly, or use an item property such as `isRangedWeapon` or an `ItemType` list.

### LOW

**U4. Summon seed collisions.** `wicked.cpp:5077-5086`
- The seed is the summon's uid. Entity uids restart each level and come from a small range, a few thousand. A summon made on a later floor can get exactly the uid that seeded an older, surviving summon, which gives identical name, role and gear. The chance is small.
- Fix: mix in `uniqueGameKey` and `ticks`, for example `seed = uid ^ (ticks * 2654435761u) ^ uniqueGameKey`. The seed is server-only, so any entropy is fine.
- The `to_string` / `strtoul` round trip is fine (see "Checked and fine").

**U5. A player's ally-class choice is reverted on rank-up.** `wicked.cpp:5028-5031`
- `rerollSummonGear` runs from `skeletonSummonSetEquipment` on every rank-up, at `entity.cpp:4238` and `monster_skeleton.cpp:187`. For role != 0 it sets `monsterAllyClass` and `st->allyClass` back to RANGED.
- A player who toggled a bow knight to Mixed or Melee loses the setting at the next rank-up.
- The server also never calls `serverUpdateEntitySkill(summon, 46)` after changing the class, so clients show "Mixed" until the next toggle. The stairs path does send it, but only at transfer time.
- Fix: apply RANGED only on the first init, for example when `st->allyClass == 0` and the name was just assigned, and add `serverUpdateEntitySkill(summon, 46)`.

**U6. The cheat flag is not synced to clients.** `wicked.cpp:2713-2723`, `steam.cpp:922-935`
- `livingWorldTick` returns on `multiplayer == CLIENT`. `wrDebugRun` and the conduct are per machine. Clients get the achievement packet `SACH` and call `steamAchievement` against their own `CONDUCT_CHEATS_ENABLED`, which is 0.
- If the host used `/wr_warp`, `/wr_route` or `/wr_secretstart`, clients still earn achievements. Only the host's run and uploads are marked.
- This is acceptable for debug commands. Say so in a comment, or send the flag to clients.

**U7. Sticky and edge behaviour of `wrDebugRun`.** `wicked.cpp:306`, `:107`, `scores.cpp:6426`, `menu.cpp:8704`
- `wrDebugRun` is recomputed in `WR::reset`, which runs on new game (menu.cpp:8704), on return to the menu (menu.cpp:10201) and on load (scores.cpp:6426).
- `startMask` and `startSecret` persist for the whole session. After one `/wr_route 1`, every later new run is flagged, and so is any save loaded in that session. `livingWorldTick` re-sets the conduct on the next tick, so the loaded save is written back as a cheater save. `/wr_route 0` and `/wr_secretstart 0` clear it.
- `/wr_route` typed mid-run changes the live route via `setMask`, but the run is flagged only at the next reset. Set `wrDebugRun = true` in that command, too.
- `/wr_warp` sets the flag even when `customPortal` gets an unknown argument, and in the tutorial.
- The pre-existing `startSecret` branch of `reset()` runs `secretlevel = true` after `scores.cpp:6422` set `secretlevel` from the save. That is a load-time hazard, though not new in 0034. (uncertain)

**U8. `nameSummon` ignores `/wr_random_kit`.** `wicked.cpp:5089`
- `rerollSummonGear` returns early when the cvar is off. `nameSummon` is now called directly from `actmagic`, so knights and sentinels are named and seeded even with the cvar off.
- This is cosmetic and probably desirable. Mention it, or gate it on the cvar if names should follow the option.

**U9. Kit reroll edge cases.** `wicked.cpp:4877-4889`
- Items whose own `level < 0` (not randomly generated) get tier 2 and a floor of 0, so they become random level 0-2 items. Because of `wrKitKeep` this affects few items, but any class kit weapon, armour, ring or amulet with level -1 changes meaning. I could not check item levels: `items.json` is not in this tree. (uncertain)
- `wrKitHarmful` covers only two items. Other worn-slot harmful items still reach the pool: `AMULET_SEXCHANGE`, `RING_CONFLICT` (hostile allies). Consumables such as `POTION_ACID`, `POTION_PARALYSIS`, `SCROLL_DESTROYARMOR` and `SCROLL_SUMMON` can also appear as kit items. This is design, not a bug.
- `randomizeStartingKit` still runs in the tutorial (`GAME_MODE_TUTORIAL`) and hub-style modes, since only `challengeRun` and `seededRun` are tested. (uncertain)

## Checked and found fine

1. **Seed survives stairs.** The `wr_summon_seed` attribute is written at cast time by `nameSummon` → `summonSeed`, before `forceFollower`. `game.cpp:2054` stores `followerStats->copyStats()`. `stat.cpp:906` copies `attributes`. `game.cpp:2467-2471` and `menu.cpp:9138-9190` replace the new entity's Stat with that copy.
   - The transferred entity has `skill[3] = 1`. `MONSTER_INIT` is `skill[3]`, so the init block, including `skeletonSummonSetEquipment` and `rerollSummonGear`, is skipped. Stair gear, name and role therefore come straight from the copied Stat.
   - The seed matters for later calls. Without it, `rerollSummonGear` on a later rank-up would have used the new uid and changed role and gear after stairs. The attribute fixes that.
2. **Save/load of followers.**
   - `scores.cpp:5999` saves all `follower->attributes`. `scores.cpp:6991-6997` reads them back with a 32-byte key and 32-byte value buffer. The key "wr_summon_seed" is 14 characters and the value at most 10 digits, so nothing is truncated.
   - `MISC_FLAGS`, which includes `allyClass` in `MISC_FLAGS[3]`, is saved and loaded.
   - `menu.cpp:9194` restores `monsterAllyClass` from `Stat::allyClass`.
   - After a load, the name "X, skeleton knight" still matches `nameMatchesSpecialNPCName`, which accepts the suffix form (`monster_shared.cpp:564`).
   - If the attribute is missing, as in a 0033 save or an old follower, `summonSeed` falls back to the current uid. The summon works, but it is not stable across later stairs or reloads.
3. **Seed round trip.** `std::to_string(Uint32)` then `strtoul` then `(Uint32)` is correct for 0..2^32-1. There is no sign problem, and no overflow on 32- or 64-bit `unsigned long`.
4. **Sentinels get a seed.** They are named through `nameSummon` at `actmagic.cpp:14395`, which calls `summonSeed`, and have the same path as knights. The role-roll consumption order matches `rerollSummonGear` (the first `who.rand()` is the role). Name and role stay consistent.
5. **Name before `forceFollower`.** The `LEAD` packet in `game.cpp` and `menu.cpp` now carries the full name, because it is no longer equal to the special NPC name. Clients identify knights by suffix, so this is fine.
6. **`allyClass` persistence.** `game.cpp:2490` and `menu.cpp:9194` restore it. Nothing else in the tree resets `monsterAllyClass` or `Stat::allyClass`. The only writers are the follower-menu toggles at `actmonster.cpp:12867-12890`, which update both. Level-up code does not reset it. The only reset is the rank-up call in U5.
7. **Refund is delivered once, to the right player, server-side.** `actParticleSapCenter`'s summon branch removes itself at `:14279-14283`, so the refund runs once per cast. `modMP` → `setMP(updateClients = true)` sends `UPMP` to a non-local client (`entity.cpp:3430-3444`). Local, host and singleplayer casters update directly. The caster is the entity from the sap particle's `skill[7]`. A client machine does not run this branch.
8. **Skill exp on failure.** `baseSpellIncrementMP` credits the MP spent at cast time, so skill progress is not reversed by the refund (see U2). The practical exploit risk is low because failure is rare.
9. **Compile and MSVC `/std:c++17`.** I found nothing that breaks it.
   - `wrDebugRun` is a non-static `bool` in `namespace WR`, defined before use. `WR::livingWorldTick` is defined as `void WR::livingWorldTick()` and the name resolves inside it.
   - `std::to_string`, `strtoul` and `snprintf` are standard. There are no VLAs. `first[...]` indexing uses a `size_t` modulus.
   - `ALLY_CLASS_RANGED` exists. `gameModeManager.currentSession.seededRun.seed` (`Uint32`) and `challengeRun.isActive()` exist and are reachable through `mod_tools.hpp`.
   - `getenv("WR_TEST_CONJURE")[0]` is inside the block already guarded by the non-null check.
   - `WR::nameSummon` and `WR::summonSeed` are declared in `wicked.hpp`, and `actmagic.cpp` already includes it. The inner `Entity* monster` shadow in the `spawnSecondAlly` block is pre-existing and still compiles.
10. **Cheat flag mechanics.**
    - `WR::reset()` runs at `menu.cpp:8704`, before `setDefaultPlayerConducts()` clears the conducts. `wrDebugRun` is already known by then, and `livingWorldTick` re-sets the conduct on the next tick for a flagged run.
    - On load, `scores.cpp:6504` restores `additionalConducts`, including `CONDUCT_CHEATS_ENABLED`, from the save. A `/wr_warp` run reloaded in a later session keeps its cheat flag even though `wrDebugRun` is false there.
    - `/wr_warp` has a `multiplayer != CLIENT` guard. `startMask` and `startSecret` are set before `WR::reset()` runs at game start.
11. **Kit reroll is deterministic across machines.**
    - The seed is `{ uniqueGameKey, player, it->type, salt }`. The RNG is `BaronyRNG`, with no shared global RNG.
    - The pool is built by iterating `items[]` in a fixed order from properties that do not vary by machine, apart from U3.
    - `seededRun.seed` and the challenge setup are sent to clients at lobby time (`MainMenu.cpp:11569`, `:12327-12365`), so the skip condition agrees on all machines. Setup reaches clients before `initClass`.
    - The bounds work as written: upper `level <= max(0, orig) + 2`, lower `level >= max(0, orig - 2)`, plus the existing `level >= 0` and gold cap. An empty pool leaves the item unchanged.
12. **`summonLimit` and the knight-only count.** For knights the count and dismissal are correct: `HP > 0`, `f != monster`, oldest first by list order, `keepOld = limit - 1`. Failure paths do not dismiss anything.
13. **Refund path semantics.** When the summon fails, `monster` is null, so no dismissal runs and no sentinel is attempted. The refund and the "no room" message come once, together.

## Summary

| ID | Severity | One line |
|----|----------|----------|
| U1 | HIGH | Sentinels are no longer dismissed on recast, so they accumulate without bound for Expert Conjurers. |
| U2 | MEDIUM | The refund is the full recomputed cost, so it over-refunds tome, overcharge and Salamander casts. Skill-progress MP is not reversed. |
| U3 | MEDIUM (pre-existing, uncertain) | `wrIsGun` matches the localized item name, so kit pools can differ between machines. |
| U4 | LOW | A uid-only seed can collide across floors. |
| U5 | LOW | A rank-up resets the player's ally-class choice, and the class is not synced to clients. |
| U6 | LOW | The cheat flag is not propagated to clients, so they still earn achievements. |
| U7 | LOW | `wrDebugRun` is sticky per session, and `/wr_route` mid-run does not flag the run. |
| U8 | LOW | `nameSummon` ignores `/wr_random_kit`. |
| U9 | LOW | The kit pool has edge cases for level -1 items and a few harmful items. |
