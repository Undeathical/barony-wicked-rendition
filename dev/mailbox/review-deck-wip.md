Review from Cloud of branch deck-wip (11 patches in dev/wip/, applied on Barony be0e3aa2 + the v0.3.1 engine patch; code reading only, nothing built or run). Commit hashes below are from Cloud's local `git am`, so they differ from yours; match by subject.

## Part A: d20 combat, saves, lockpick, persuade

### Review of Deck's deck-wip patches (scope: d20 melee/arrows, saves, lockpick presenter, persuade, /wr_dice)

Setup: all 11 patches applied cleanly in order with `git am --keep-cr` on spec-031 (Cloud local tree).
Commits reviewed (hashes in wip-a): 4e20b0ad (melee d20), b4f83eb7 (arrows), eecdfa9d (saves), 1ea85c61 (DC curve),
3d9af108 (lockpick presenter + /wr_dice), 5235dd35 (persuade). Not reviewed: 6-10 (other reviewer).

#### RNG verdict (the headline claim holds)
- Entity::attack: the d20 block is inside `if (multiplayer != CLIENT)` (entity.cpp:10661 to 17781). Only `local_rng` is drawn.
  The dodge branch replaces one `local_rng.rand()%100` with one `local_rng.rand()%20` (same draw count); non-player attackers unchanged.
  No map_rng / map_server_rng draws added or reordered.
- actArrow: clients `return` at actarrow.cpp:526 before the hit code; new d20 at :914 is host-only, local_rng only.
- Lockpick: `WR::lockpickRoll` is evaluated at exactly the old position (after `capstoneUnlocked ||`, before `|| unlockedFromLockpickHealth`),
  one `local_rng.rand()%200` per evaluation, pass condition `prof > r` identical. Original also used local_rng. Call count unchanged.
  applyLockpick/applyLockpickToWall send packets on CLIENT (items.cpp:6682), so host-only.
- savingThrow: guarded by `multiplayer != CLIENT` in setEffect; local_rng. tryPersuade: guarded by `multiplayer == CLIENT`; local_rng.

#### Findings

##### F1 (Medium) Saves are bypassed by every direct setEffectActive path, so they apply to some sources only
Commit eecdfa9d, src/entity.cpp:25131 (hook is in Entity::setEffect only); Stat::setEffectActive (src/stat.hpp:394) has gear blocking but no save.
Direct setters that hit players and never reach setEffect (grep): scorpion/other special attacks entity.cpp:15365 (EFF_PARALYZED, CON-reduced timer),
15558; monster poison bites entity.cpp:15145, 15408, 15534, 15588; melee bleed entity.cpp:17001/17017/17031; melee slow :17050;
poison arrow/envenom actarrow.cpp:1282, 1614-1615; thrown poison actthrown.cpp:1328; item_usage_funcs.cpp:1092,1448,2355,... (potions).
Scenario: player gets a CON save vs spore clouds, magic slow and trap bleed, but a giant scorpion's paralysis and a spider/poison bite
always land with no roll and no message. Contradicts the claim "players get saves against poison/paralysis" and is the most common
source of these effects. Note the v0.3.1 gear fix had the same issue and was solved at Stat::setEffectActive.
Fix: either (a) add a small `WR::savePlayerDuration(Entity*, int effect, int& timer)` helper and call it at these ~15 sites after the
setEffectActive (roll, and on nat20/clear call `clearEffect`, on pass halve `EFFECTS_TIMERS`), or (b) state in the docs that saves apply to
setEffect sources only. Don't put the roll in Stat::setEffectActive (no entity, timer set afterwards by callers, runs on loads/clients).

##### F2 (Low/Medium) Defender-side d20 shown to the player is cosmetic and contradicts the real outcome
4e20b0ad entity.cpp:12073-12081 + wicked.cpp logD20. When a player defends, the miss is decided by `rollRngProc` (evasion) and the d20 is a separate
unrelated draw. Log reads e.g. `[d20: 18] goblin attacks you: miss` (or `[d20: 3] ...: hit`). Same for mistFormDodge, bat-untargetable and DRYAD
misses. At /wr_dice 1 every miss is shown, so these mismatches are the most visible lines. Fix: for defender-is-player, only log when
roll is 1/20 (fumble/crit) or log the evasion result without a number; or derive the d20 from the evasion outcome like presentRoll does.

##### F3 (Low/Medium) Natural 1 overrides "never miss" cases
entity.cpp:12077: `if (wrD20 == 1) miss = true;` runs after the ARTIFACT_SPEAR `miss=false`, and after backstab `miss=false`/bat-rest `miss=false`.
So a sneak attack on a sleeping/unaware monster, or Gugnir, fumbles 5% of the time; the miss path then alerts the target (monsterAcquireAttackTarget
at ~12150). Probably intended as "D&D", but it removes a Barony guarantee and is not mentioned in Deck's message. Decide explicitly; if not wanted
skip the fumble when `backstab` / spear / `hit.entity` is asleep or paralyzed.

##### F4 (Low) Fumbling against a bat awards the "Pitch Perfect" stat
entity.cpp:12100: `if (player>=0 && bat && miss) steamStatisticUpdateClient(... STEAM_STAT_PITCH_PERFECT ...)`. A natural-1 fumble now sets `miss`
with no dodge, incrementing the stat/achievement counter for bat dodges. Fix: only count when the miss came from the dodge roll (`wrD20 != 1`).

##### F5 (Low) Arrow natural 1 "glances for 0" but still runs all on-hit side effects and messages
b4f83eb7 actarrow.cpp:914-929. damage=0 only; later code still runs: envenom weapon poison (1262-1290), fire/knockback/hunting-arrow effects (~1480+),
seed/spore/root effects (1420-1440), alert, and the "you shot the X" / "weak shot" message (1344-1366, `damage <= nominalDamage*.7` is true as 0<=0).
This is how 0-damage-from-armour arrows already behave, so it's consistent with Barony, but a "glance" that still poisons/knocks back reads wrong.
Arrow itself is consumed/dropped normally (no state skipped); skill increase correctly skipped (damage>0 gate). Optional fix: skip the effect block when wrD20==1.

##### F6 (Low) Crit min +1 turns armour-absorbed 0-damage hits into 1 damage
entity.cpp:13413: `damage = max(damage+1, damage*3/2)`. If damage==0 (targetACEffectiveness>=0.99 path allows 0) a nat 20 deals 1. Also applied before
later multipliers (backstab etc. multiply the crit; fine) and before any immunity zeroing (fine). Arrow crit (actarrow.cpp:922) same. Likely intended
("at least +1"), noting only because a "critical hit" can do 1 and 0-damage dummy/immune targets get "critical hit!" in the log.

##### F7 (Low) Poison-moss message and save-roll spam
actplayer.cpp:9504-9505 (WR's own moss): `my->setEffect(EFF_POISONED, ...)` return value ignored; the "poisoned moss seeps into your wounds!" message
is shown even when the save was a nat 20 (avoided). Because the condition is `!getEffectActive(POISONED)` it re-runs each tick while standing in moss, so every
tick rolls a new save and prints `[d20 save ...]` (+ the moss line) until one fails/saves; saves are not gated by /wr_dice 1 vs 2 (only <=0).
Fix: use the return value for the message; add a per-player cooldown for moss or skip the save there.

##### F8 (Low) Save "failed" is printed before immunities that make it moot
entity.cpp:25131 runs before the EFF_POISONED amulet check (25161), bleeding gibtype check, etc. Player wearing AMULET_POISONRESISTANCE gets
`[d20 save ...] poison: failed` then the amulet absorbs it; nat 20 skips `degradeAmuletProc` (amulet never wears down on a 5% of hits). Move the save
below the switch of immunities (just before `setEffectActive`). Also "saved, half as long" is printed when duration<=1 or -1 (nothing halved).

##### F9 (Low) /wr_dice is host-global and not persisted
wicked.cpp:2491 is a plain ConsoleVariable (no config save, defaults to 1 every launch unless autoexec). Messages are generated on the host
(`messagePlayerColor` -> packet) so a remote client's `/wr_dice 0` does nothing and the host's value applies to every player in co-op. Fix: persist via the
config (cvar saved like others, or store in the existing WR config) and, for clients, send the preference in a packet or filter in the client message path.

##### F10 (Low) Save effects reaching self-inflicted/voluntary sources
setEffect callers with player targets include self-applied things: tentacle pie (item_usage_funcs.cpp:5513/5516 confusion/poison), broken mirror bleed
(net.cpp:9189, item_usage_funcs.cpp:4705/4806), cursed potion effects (2278 paralysis). They now roll saves (nat 20 = immune to the "penalty",
pass halves). Consistent with "harm gets a save" but nat 20 avoiding e.g. a cursed-mirror bleed is odd. Optional: skip when attacker == self.

##### F11 (Low) Persuade details
5235dd35 wicked.cpp tryPersuade:
- `lastTry` (static std::map<Uint32,Uint32>) is never pruned and the 60 s cooldown is per human, shared by all players (second player can't retry a
  failed human). On cooldown the function returns false silently, so the original "En Guarde!" dialogue plays (no "try again later" hint).
- Roll is made, "success" printed, then `setEffect(EFF_PACIFY)` can return false (immune): player sees "Persuade ...: success" with no effect.
  Do the immunity probe first or print failure.
- Repeat clicks cannot reroll within a minute (good); but cooldown is stamped before the check, so a miss of the click path (e.g. human not hostile) cannot arm it.
- Pacify lasts 10 s; hostile humans with MONSTER_FORCE_PLAYER_ENEMY re-acquire the player right after, so this mostly buys a free backstab window
  (pacified targets keep MONSTER_STATE; attacking them does not obviously clear EFF_PACIFY). Check in play whether hitting a pacified human cancels it.
- Click path/conditions otherwise correct: host-only, requires monsterTarget == clicking player, excludes NPC-flag and already-pacified.

##### F12 (Low) Fumble/crit coverage is inconsistent
d20 only rolls on the normal swing path (`target == nullptr`). Attacks with an explicit `target` (sweeps/special entry points) and thrown weapons get no
fumble/crit, while the same weapon's normal swing does. Not a bug, mention in docs.

#### Possible / unverified
- P1: `savingThrow` runs for any setEffect with strength>0 on a player incl. calls where the caller then treats `false` as "immune" and skips its own side
  effects (e.g. item_usage_funcs.cpp:1308 confusion; messages follow `if(setEffect(...))`). Looked fine in samples; didn't audit all 46 callers.
- P2: `lastTry` keyed by UID; after loading a save, `ticks`/UIDs may restart, causing a stale cooldown or an unsigned underflow that allows an
  early retry (harmless).
- P3: WR_TEST hooks in wicked.cpp run every tick via getenv (cheap but constant); only active with env var set.
- P4: no compile/run performed; patches only verified to apply.
- P5: In co-op `logD20` sends to attacker and defender only (no spam to others); skillCheck/savingThrow go to the single acting player. Verified by reading.

## Part B: villager roles and quests, rare stock, kits, rests

### review

#### Findings (scope: roles, quests, rare stock, kits, rests; commits 8c6342ea 6b3d518f ea65f4b0 02371dfc 3300d72f)

##### F1 HIGH (8c6342ea) src/entity.cpp:~18655 (Entity::awardXP) - quest kill credit is inverted
```
if ( behavior == &actMonster && root && multiplayer != CLIENT ) {
    Entity* credit = src->behavior == &actPlayer ? src : src->monsterAllyGetPlayerLeader();
    if ( credit && credit->behavior == &actPlayer )
        WR::questOnKill(credit->skill[2], destStats->type);
```
awardXP is `killer->awardXP(victim, ...)` ("Awards XP to the dest (ie killer) entity from the src (ie killed) entity"; every caller: `killer->awardXP(this,..)`, `parent->awardXP(hit.entity,..)`). So `this`/destStats = killer, `src` = victim. The code requires the KILLER to be an actMonster and the VICTIM to be a player (or a player's ally), then passes the killer's type. Failure: player kills 6 goblins -> killer is the player (behavior actPlayer) -> never counted, quest can never complete. Conversely a goblin killing the player or the player's follower credits the goblin quest (to the victim/leader). The WR_TEST_QUEST hook calls `m->awardXP(p,...)` with the roles also reversed, so the test passes while the real path is broken.
Fix: gate on `behavior == &actPlayer || monsterAllyGetPlayerLeader()` for `this` (killer), `src->behavior == &actMonster`, and pass `srcStats->type`; credit = this or this->monsterAllyGetPlayerLeader(). Fix the test hook (and note destStats->type becomes srcStats->type) to `p->awardXP(m,true,true)`. Note kills by traps/boulders with no parent never reach awardXP (no credit; acceptable but quest-needed kills by other monsters / traps simply don't count -> only reachable via more kills).

##### F2 MEDIUM (ea65f4b0) src/wicked.cpp WR::kitOf / kitACBonus / kitDamage - kit decode not restricted to non-players
```
int WR::kitOf(const Stat* stats) { return (stats && stats->type == HUMAN) ? (stats->MISC_FLAGS[WR_STAT_FLAG_KIT] & 0xF) : WR_KIT_NONE; }
```
Player Stats are also `type == HUMAN`, and kitACBonus() is called from the global AC(Stat*) (entity.cpp ~17926), kitDamage() from the player melee path (~13407). specs/README.md allocates player `[31]` to reputation (low 16 bits Renown). The moment Renown is non-zero (e.g. Renown 1..4 or any value with low nibble 1/3), the player is treated as a fighter (+2 AC under half HP at LVL>=3, +15% damage at LVL>=6) or rogue (+50% "sneak" damage on any monster not targeting them), and the player's level-up path is unaffected only because players branch earlier. Kit bits and reputation share the word, so a player must never be decoded as a kit.
Fix: kitOf must return NONE for player stats (compare `stats` against `::stats[0..MAXPLAYERS-1]`, or require a non-player entity / `MISC_FLAGS[STAT_FLAG_FORCE...]`/leader check), and ideally mask with a distinct tag bit so a stray reputation value cannot be read as a kit. Also clamp result to <=4: handleEffects indexes `kitClass[wrKit]` (size 5) with an unvalidated 0-15 value (entity.cpp ~4325) - out-of-bounds read if the word is ever corrupted/old-save-polluted.

##### F3 LOW (ea65f4b0) src/wicked.cpp wrClericTick - static lastCast map never pruned; uid reuse
`static std::map<Uint32,Uint32> lastCast` grows by every cleric uid ever seen and is not cleared in livingWorldReset; since uids restart every level build (see maps.cpp comment), a stale entry for a reused uid delays (up to 8 s) or is harmless; leak is small. Clear in livingWorldReset.

##### F4 HIGH (3300d72f) src/wicked.cpp WR::restLevelReset via WR::livingWorldReset (maps.cpp:10816) - rest limits reset on every level (re)build
`livingWorldReset()` -> `restLevelReset()` zeroes `wrShortRestsUsed/wrLongRestsUsed`; livingWorldReset is called from loadMap for every level build, including revisits and save/load. The "1 long + 2 short per floor" cap is therefore per visit, not per floor. Scenario: long-rest at a bed, take stairs up and back down (or save/quit/load): counters are 0 again, another full heal + cure. Unlimited full heals for the cost of a stair trip (hunger -250 is the only cost, and only if SV_FLAG_HUNGER).
Fix: key the counters by (currentlevel, secretlevel) (and map seed) in a persistent map that survives level changes and is serialized in additional_data (e.g. `wr_rests`); only clear on WR::reset().

##### F5 MEDIUM (3300d72f) src/wicked.cpp WR::restTick - one player waking ends the rest but leaves the others asleep
```
if ( (mask & 1<<i) && wrLivingPlayer(i) && !stats[i]->getEffectActive(EFF_ASLEEP) ) { wrRestAll("...cut short"); wrRest.state = REST_IDLE; return; }
```
Only state is reset. Every other participant still carries EFF_ASLEEP (duration+1 s, up to 26 s on a long rest) with no regen and no wake. Scenario (co-op): a trap/ranged monster hits P1 at t+3s; P2 and P3 stay helpless asleep for ~20 s while the enemy is awake. Same for wrRestInterrupt? (that one does wake all - ok). Fix: on cut-short call wrWake(i) for every mask member (and clear EFF_ASLEEP timers).
Related: if setEffect(EFF_ASLEEP) fails for a player (races/forms with LICH..KOBOLD types are immune, entity.cpp ~25227; or dead-this-tick) the first restTick sees "not asleep" and cancels as "cut short", but wrStartRest already incremented the used counters, so a failed/instantly cancelled rest still burns the floor's long rest. Increment counters only when the rest completes or after verifying everyone is asleep.

##### F6 MEDIUM (3300d72f) src/wicked.cpp WR::restOnBed - co-op consent requires every living player with an entity, wherever they are
`all = all && (!wrLivingPlayer(i) || mask&(1<<i))`. A client who is AFK, in a menu/inventory, on the far side of the map, or just not interested blocks the rest for everyone (15 s timeout then "nobody rests"); the proposer's long-rest is not consumed, but a player can't rest alone while a teammate is elsewhere. Also any player clicking a *different* bed during a proposal does `wrRest = WRRest()` and discards everyone's consent (griefing/accidental). Followers' healing ignores range (FOLLOWERS list, no distance check despite the comment "in range"). Authority itself is fine: restOnBed is server-only (`multiplayer==CLIENT` return), clicks arrive via selectedEntity/client_selected inside actFurniture, HP/MP/hunger/effects are sent via serverUpdatePlayerStats/serverUpdateEffects/serverUpdateHunger. Suggested: require only players within N tiles of the bed (others excluded from the mask, not blocking), and don't reset on a click at another bed unless the proposer's.

##### F7 MEDIUM (3300d72f) src/wicked.cpp wrRestInterrupt - spawn placement
`wrRandomOpenSpot(10,...)` only tests floor/wall/water/lava tiles and 10 tiles from living players; it ignores entities (closed doors/portcullis, boulders, furniture, chests) and map connectivity. Monsters may be spawned inside a closed door/boulder or in an unreachable pocket (then `monsterSetPathToLocation` fails and the monster just idles, "interruption" does nothing but wake the party). It also doesn't check `shoparea` for the summoned monster beyond the tile test, nor that the spot isn't a village/safe area (monsters appear inside the elder's village and kill villagers). `monsterCurve(currentlevel)` is cast to Monster with no validity check (can return types the level can't hold). Fix: use an existing "spawn near but out of sight" helper that checks entity collisions (e.g. entityInsideSomething/ checkObstacle) and path existence to the bed; choose a tile reachable from the bed by `generatePath`.

##### F8 LOW (3300d72f) interruption bookkeeping
- `guards` counts any creature with `leader_uid && !ASLEEP` within 8 tiles - includes hostile pack members/awake monsters whose leader is another monster, not just the party's followers; use `monsterAllyGetPlayerLeader()`/ally check.
- An interrupted rest keeps the heal slices already given (>= 30 % of duration) and still consumes the use; a "villager" check (-25) is satisfied by any entity with `wr_villager` (including a dead/stationary one) within 10 tiles.
- Starting a rest with a sleeping hostile 3 tiles from the bed is allowed (wrEnemiesNear ignores EFF_ASLEEP monsters), and no enemy check is repeated during the rest except via damage-wake.
- If livingWorldReset fires while RESTING (level change by trapdoor/teleport/dying-and-reload), state is wiped but EFF_ASLEEP (<=26 s) remains on players in the new level with no one to wake them.
- `static std::map lastCast`, `roleCount/roleLevel` fine; `wrRest.bed` resolves via uidToEntity each tick (null-guarded for guards; `bed` null skips the interruption roll entirely: a destroyed bed makes the rest uninterruptible).

##### F9 MEDIUM (8c6342ea) quest save parsing - src/wicked.cpp WR::questsFromString
```
if ( sscanf(rec.c_str(), "%d,%d,%d,%d", &t,&n,&h,&g) == 4 && t >= -1 && t < NUMMONSTERS ) wrQuests[p] = { t, n, h, g };
```
Only `type` is validated. A hand-edited/corrupt save with need<=0, have>need, or negative/huge gold yields: need<=0 with type>=0 => questOnKill returns at `q.have >= q.need` forever (quest stuck, elder keeps saying "0 of 0", can never take another); negative gold is added via wrGiveGold (GOLD packet sends the negative); `%d` out of int range is implementation-defined. Missing key (old saves) is fine (WR::reset() zeroes first; loadGame calls reset() only when !hiscore_dummy_loading, ok). Separators inside strings are not an issue (numbers only). The value is covered by the save hash (additional_data hashed, scores.cpp ~5506), so tampering is detectable but corruption is not recoverable. Also records are by player slot index, so reloading a co-op save with players in different slots swaps quests. Fix: clamp need to [1,99], have to [0,need-1], gold to [0, 100000]; reset the record if invalid.

##### F10 LOW (8c6342ea) quest design edge cases
- Target = most common hostile species on the floor, `need = clamp(count,3,6)`: if the floor has fewer than 3 of the species (count 1) or they are asleep/unreachable, the quest asks 3 anywhere "across floors" - can be impossible to finish on that floor, and there is no abandon/re-roll, so the single quest slot is blocked until enough of that species is found deeper (a species that stops spawning, e.g. a floor-specific one, blocks it for the whole run).
- After completion the elder immediately issues another quest on the same floor (potion + `20+8*depth` gold each time): farmable on repopulated/respawning floors.
- `villagerTalk` dereferences `*players[player]->entity` (lookAtEntity) without a null check; a player who dies the same tick as the click crashes. Add `if (!players[player] || !players[player]->entity) return false;`.
- Quest state is not touched by livingWorldReset (intended: persists across floors); reset only by WR::reset().
- Kill credit also ignores `checkEnemy` of the victim: with F1 fixed, killing your own allied/charmed monster of the target species would count. Require `src->checkEnemy(credit)`.

##### F11 LOW (6b3d518f) rare stock
Stocking is done once `e->skill[3] >= 2` by pushing into `st->inventory` after Barony has built the shop; a client who already has the shop open (shop packets are sent at open time) won't see the new items until reopened (stocking happens ~1 tick after init, so mostly OK). Items use `ItemType` constants directly (in bounds) and are always EXCELLENT/identified/count 1 and are placed on the first free cell without checking other items' stored (x,y) are within MAX_SHOP_X/Y; the "?" name branch logs only. Nothing else found; `list_RemoveNode(item->node)` frees the item (default deleter).

#### Possible / unverified
- U1: Wizard kit sets no MAXMP/MP (cleric gets 30). If monster spellbook casting or `playerStatIncrease` growth assumes MP, wizards may never cast; I didn't verify the monster cast path consumes MP. Also `itemNodeInInventory(myStats,-1,SPELLBOOK)` picks the FIRST spellbook in inventory, so the tier book (`big[tier]`, added third) is probably never cast.
- U2: Followers saved while a spellbook is swapped into the weapon slot (monsterSpecialState is not saved) may keep the spellbook wielded after load and the quarterstaff in inventory (re-equip only runs from the special-state timer).
- U3: Hunger cost `HUNGER - 250` to 0 on a starving player or for races whose HUNGER is fuel/heat (automaton) could cause starvation damage or shutdown; I didn't check races. Also SV_FLAG_HUNGER only is tested, not race.
- U4: kit/leveling: `playerStatIncrease(kitClass[wrKit], ...)` is guarded for non-players (behavior==actPlayer branches), and the class tables are indexed by CLASS_* constants that are in range; the only OOB risk is the unvalidated `kitClass[wrKit]` (see F2).
- U5: Kit survives levels/saves: follower MISC_FLAGS[0..31] are copied in/out of saves (scores.cpp ~5993, ~6976), nothing else in the tree writes follower [31]. Player [31] is never written by kit code (kit setters are only applied to the adventurer Stat st), but reads are not player-safe (F2).
- U6: `restSleeping` bypass of savingThrow is a plain global set around one setEffect call; harmless single-threaded.
