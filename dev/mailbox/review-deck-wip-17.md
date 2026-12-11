# Check of deck-wip 0035 (fixes for review 16)

Code reading of 0035 applied on deck-wip 0001-0034 (applies cleanly). Not built or run. Cloud re-checked the diff.

## Claims
- **U1 VERIFIED** (actmagic.cpp ~14285-14320). Both loops are guarded by `monster ?` (loop starts at nullptr if the summon failed), so nothing is dismissed on failure. The `follower != monster` check excludes the new knight. The knight count and dismissal still match only "skeleton knight" and still use keepOld/toDismiss. The new sentinel is created later in `if (spawnSecondAlly)`, with a shadowed inner `monster`, after the loop, so it is never dismissed. Old sentinels (rank!=0, HP>0) are killed with the same MP-fraction formula as knights, then `continue`. No sentinel is counted against toDismiss.
- **U2 VERIFIED.** The refund is removed and the message remains.
- **U5 VERIFIED, with minor notes** (wicked.cpp:5030-5038).
  - The `multiplayer == SERVER` guard is present, and `rerollSummonGear` returns early on CLIENT anyway.
  - It is called from `skeletonSummonSetEquipment` (monster_skeleton.cpp:2125), i.e. from the monster's first act. The entity is registered and `getUID` is valid. The existing `serverUpdateEntitySkill(my, 50)` is sent from the same init path, so this follows an established pattern.
  - The ENTS handler (net.cpp:2832) ignores an unknown uid, so a client that has not yet spawned the entity loses the update. That is the same limitation as skills 42 and 50.
  - The `wr_summon_role_set` attribute lives in `Stat::attributes`. `copyStats` copies it (stat.cpp:906). The follower save and load path (scores.cpp:5999 and 6992) round-trips attributes. It survives like `wr_summon_seed`.
  - After stairs (game.cpp:2490-2504), `monsterAllyClass` is restored from `allyClass`, and the once-only attribute stops the reroll from overwriting it. A roll of melee (role 0) never sets the attribute or the class.
  - Note: the role is only applied for ranged and staff rolls, so a melee roll is never "set". This is harmless.
- **U4 VERIFIED.** `uniqueGameKey` is `Uint32` (game.hpp:90). The literal `2654435761u` is `unsigned int`, so the multiply is well-defined modular arithmetic with no signed overflow. The seed is computed only when the `wr_summon_seed` attribute is empty, then stored with `setAttribute`, so stairs and reload read the stored value. A new uid or a new game key does not change it.
- **U8 VERIFIED.** `nameSummon` returns early on `!*cvar_wrRandomKit`. The seed is still stored by `rerollSummonGear` (which returns earlier anyway). Harmless.
- **U9 VERIFIED.** `AMULET_SEXCHANGE` (items.hpp:71) and `RING_CONFLICT` (items.hpp:124) exist. `GameModeManager_t::GAME_MODE_TUTORIAL` (mod_tools.hpp:2454) exists, and `gameModeManager.getMode()` is used the same way elsewhere (actladder.cpp:1476).

## MSVC / C++17
No concerns. `2654435761u` fits in unsigned int. `static_cast<float>` and `continue` are fine. The `getenv(...)[0]` in the test block is pre-existing in style and guarded by the null check at wicked.cpp:1036. It may trigger C4996 only if /sdl is on, as the existing code already does.

## New bugs
- LOW: The sentinel dismissal kills any sentinel that has `monsterAllySummonRank != 0` even if the sentinel came from a different source. In practice only Conjurer summons carry that name and rank, so this is theoretical.
- LOW: A skill-46 packet sent in the first-act init may reach a client before it has spawned the entity and be dropped, leaving the client's `monsterAllyClass` at the default. The server is authoritative for behavior, so this only affects the follower-menu display. This matches the existing skill 42/50 behavior.
- No HIGH or MEDIUM issues found.
