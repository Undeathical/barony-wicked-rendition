# Review of deck-wip 0037 (per-knight levels)

Code reading of 0037 applied on deck-wip 0001-0036 (applies cleanly). Not built or run. Cloud re-checked the MONSTER_INIT finding (game.cpp ~2466 sets skill[3]=1 before the first act; monster.hpp:903) and the rank override.

## Verdict
No crash or data-loss bug found. Two real concerns, both about the claim, not about safety:
1. `loadKnightRecord` is effectively dead code on stairs and load. The patch's real fix is the **rank** fix in game.cpp/menu.cpp. The summon-seeding behaviour is unchanged.
2. Per-knight HP, level and stats were already preserved on stairs and load before 0037. So the "all three copied 3/65" symptom cannot have come from those paths. I could not find its cause by reading the code (see Q1).

## Findings

### MEDIUM - monster_skeleton.cpp:81 - `loadKnightRecord` never runs on stairs or load
- Stairs (game.cpp:2022-2060, 2445-2475) and load (menu.cpp ~9150-9200) both do `summonMonster`, then `monster->skill[3] = 1`, then replace the entity's Stat with `tempStats->copyStats()`.
- `MONSTER_INIT` is `skill[3]` (monster.hpp:903). `initSkeleton` guards its whole stat block with `multiplayer != CLIENT && !MONSTER_INIT` (monster_skeleton.cpp:~46). With skill[3]=1 the block is skipped, so `loadKnightRecord` is not reached.
- `copyStats` copies LVL, MAXHP, STR..CHR, MISC_FLAGS and attributes (stat.cpp:693, 906). Each knight already carries its own level and stats through stairs and load, with or without 0037.
- The author's description ("restores the knight's own record after stairs or a load", comment at monster_skeleton.cpp:83) is wrong for the current code paths.
- When the record branch could fire: only if a knight Stat that already has wr_knight_* attributes reaches init with `MONSTER_INIT == 0` (a re-summon, or a stat copied from a knight). I found no such path. grep shows no copyStats-based respawn of knights. Treat this as unverified, not proven absent.
- Consequences:
  - If the branch ever did fire, `HP = OLDHP = MAXHP` would silently full-heal the knight. HP is not stored in the record.
  - The record can also be stale: the level-up write sits inside `if (leader && leaderStats)` (entity.cpp:4271-4272). With no leader found, nothing is saved.
  - Both points are moot while the branch is dead.
- Fix: either correct the commit message and comments and keep the branch as harmless defensive code, or delete it. Do not claim it fixes stairs or load.

### MEDIUM - cause of "all three 3/65" not identified (Q1)
- What is shared in vanilla and in 0037:
  - **Summon time.** Every new knight seeds from the leader slot (monster_skeleton.cpp:86-98). Rank at summon is `1 + (slot LVL)/5` (actmagic.cpp:14335). The slot holds whatever the last knight to level up or to first-init wrote. A knight summoned together with others therefore gets the same level and HP as the slot, e.g. 3/65. 0037 does NOT change this, and the commit message says so.
  - **Rank on stairs and load.** game.cpp:2494 and menu.cpp:9198 give every knight the leader slot's rank, because `monsterAllySummonRank` is an Entity field, not part of Stat. This is the only per-knight value that really was overwritten on stairs and load. 0037 fixes it through `knightRank`.
- What is not shared: LVL, HP and stats across stairs or load. Nothing else in the tree reads playerSummon* for existing knights (grep: only monster_skeleton, entity.cpp level-up, game.cpp, menu.cpp, net.cpp, actmagic.cpp:14335/14405, spell.cpp:848).
- If the test showed three knights at LVL 3 / MAXHP 65 after the stairs, it was most likely because all three were summoned at 3/65 from the slot. Leveling one knight and then taking the stairs (WR_TEST_CONJURE=4) should show them diverge both before and after 0037.
- Suggest asking Deck to run test mode 4 on the pre-0037 build. The test log lines "before stairs ... LVL/MAXHP" and the post-stairs lines would settle it.
- If the owner wants distinct levels for simultaneously summoned knights, the fix is at summon time. For example, seed from the record of the knight being replaced, or use a per-summon level offset. 0037 does not do this.

### LOW - wicked.cpp:5176-5183 - Sint8 decode narrows DEX/CON/INT versus vanilla
- Vanilla decode for DEX/CON/INT gives 0..255, because the shift is on a Sint32 masked with positive masks. Only the top byte (STR) is sign-extended.
- 0037 casts every field to `Sint8`, so DEX/CON/INT of 128..255 decode as negative. This only matters in the dead load branch, and such stats need LVL > ~100 or so. Not worse in practice.
- On encode, 0037 uses `(Uint8)` masking per byte, which is better than vanilla. Vanilla `(Sint32 << 24) | (neg << 16)` smears sign bits and corrupts the neighbouring bytes.
- A negative stat in -128..-1 now round-trips. Stats below -128 or above 127 wrap. This is no worse than vanilla.
- The leader write-back in entity.cpp and the first-init write in monster_skeleton.cpp keep the old unmasked packing. A negative STR or DEX still corrupts the leader slot, as in vanilla. The own record is correct.

### LOW - wicked.cpp:5155 and 5170 - MAXHP above 0xFFFF
- `MAXHP & 0xFFFF` truncates, and a MAXHP that is an exact multiple of 65536 reads back as 0, so the load returns false. A knight with MAXHP above 65535 is unreachable (warrior knights gain HP_MOD per level, capped at LVL 255).
- Vanilla `|= MAXHP` would instead corrupt the LVL bits. 0037 is better.

### LOW - game.cpp:2492 and menu.cpp:9196 - rank override sits inside the slot guard
- `ownRank` is applied only when `stats[c]->playerSummonPERCHR != 0`. If the slot is 0 (an old save, or a fresh player), the knight gets no rank at all, as in vanilla. The attribute is then never consulted.
- Apart from that, the fallback is correct: attribute missing (a v0.4.2 save) gives `knightRank == 0`, the slot rank is used, and behaviour is unchanged.
- Sentinels and other summons are untouched (the knight-name check is the same, and the sentinel branch is not edited).
- Rank is not clamped to 7 (0xFF max). `initSkeleton` clamps with `min(rank, 7)`, and vanilla's `(slot>>8)&0xFF` is unclamped as well. Only the entity's own rank is written, so no new risk.
- Minor: a knight leveled before 0037 stays rank-from-slot until it next levels. Harmless.

### LOW - mode 4 conjure test, wicked.cpp:~1090-1106
- `getenv("WR_TEST_CONJURE")[0]` is dereferenced without a null check (as in the existing code, which is probably under an env gate; not verified).
- `loadnextlevel` is set from inside the test tick. Test-only code, no product impact.

## Verified claims
- **saveKnightRecord at first init:** TRUE. monster_skeleton.cpp:127, at the end of the `!secondarySummon` branch. It is inside `if (leader && leaderStats)`, after stats are set in either the seeded or the first-cast sub-branch. `monsterAllySummonRank` is set by actmagic.cpp:14337 before init, so the rank is correct.
- **saveKnightRecord at level-up:** TRUE. entity.cpp:4294 is in the `!secondSummon` branch, after `LVL++` (entity.cpp:4152), the stat increments and `MAXHP += HP_MOD`. It uses the right entity (`this`, the knight) and the right stat (`myStats`). It runs only in the server and single-player path. The client guard `multiplayer == CLIENT` is also inside the function.
- **No rank-up changes the entity rank:** at rank-up, `monsterAllySummonRank` is not modified (only `skeletonSummonSetEquipment` is called). The stored rank equals the summon rank and matches the slot semantics.
- **Encode and decode bit layout:** the encode and decode shifts match each other, and match the vanilla layout (lvlhp 16/16, sdci 24/16/8/0, pc 24/16/8). Rank uses `&0xFF`, and 8 bits are enough because the real max is 7.
- **Parsing:** `strtoul` base 10 on decimal strings written by `std::to_string(Uint32)` is correct. An empty string is checked first. `<cstdlib>` is presumably available (wicked.cpp already includes enough; not verified).
- **Save and load string round-trip:**
  - Saves are JSON (scores.cpp:5999 writes, 6991-6997 reads) with std::string pairs. There is no count limit (a std::map).
  - On load, `key[32]` and `value[32]` are copied with `stringCopy`. "wr_knight_lvlhp" is 15 chars and the longest key is 15; values are at most 10 digits. All fit.
  - `copyStats` copies the attributes (stat.cpp:906), so they survive stairs.
  - Old binaries that load the new save simply ignore the unknown keys.
- **Sentinels unchanged:** TRUE. No edits to the secondary branches, entity.cpp's `else` branch, or the sentinel rank branches.
- **MSVC /std:c++17:** no problems seen.
  - Function bodies use plain C++11 constructs, and casts are explicit.
  - The empty `{ }` block with a comment compiles cleanly.
  - `std::max<Uint32>(1, ticks)` in the test code is fine.
  - The `(Sint8)` cast of a value above 127 is implementation-defined before C++20, but MSVC wraps. Fine.
  - The wicked.hpp declarations match the definitions (the `Entity` and `Stat` types are already in scope there).

## Multiplayer (Q5)
- Clients need nothing. Attributes are server-only. Rank reaches clients through `serverUpdateEntitySkill(monster, 50)`, already called after the rank override (game.cpp ~2507).
- The SUMM packet (net.cpp:1406-1408) still carries the leader slot, i.e. the last-levelled knight's LVL and stats. That feeds `serverUpdatePlayerSummonStrength` and spell.cpp:848 (`summonLevel`), so the spell and summon-strength UI shows only one knight's level. Pre-existing, and 0037 does not change it.
- Per-ally LVL and HP in the follower UI come from `serverUpdateAllyStat` (the per-entity path), which is unaffected by 0037.
- Nothing in 0037 breaks a client. Optional follow-up: show the per-knight level in the UI instead of the slot.

## Uncertainty
- Whether any path other than stairs and load calls `initSkeleton` on a knight with wr_knight_* attributes and `skill[3]==0`: not found, not proven impossible.
- The origin of the observed "3/65": inferred from code, not reproduced. It was not run.
