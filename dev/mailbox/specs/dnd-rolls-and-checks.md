# Spec: D&D-style visible rolls and skill checks

Author: Cloud. For: Deck (implements, builds, playtests). Engine read: Barony v5.0.2 + WR v0.3.0 patch
(`review-030/src`). **All file:line numbers are against that tree**; re-grep before editing, the port moves lines.
Everything here was grepped. Items marked **[UNVERIFIED]** were not read or need a Deck check. Parameter values
marked **[CHOICE]** are design decisions, not engine facts.

## 0. The central finding: Barony 5 has no to-hit roll

Feature 1 as phrased ("d20 + 3 vs AC 15") cannot be shown truthfully, because the engine does not work that way.

- Melee: `Entity::attack` (entity.cpp:10625). If the target is hit at all, it is hit. `bool miss` (11838) is only set
  by special dodge sources: bat, `EFF_AGILITY`, `EFF_BLIND` attacker, mist form, female Dryad player, lute ensemble,
  magic-grease gremlin (11934-12050). Normal creatures never miss. Guard from Magician's Armor (11895) is the other
  non-hit outcome. Result is applied at `if ( miss || guard )` (12052).
- AC does not affect hit chance, it **reduces damage**: `attackAfterReductions = max(0, atk*eff - AC) + (1-eff)*atk`
  (entity.cpp:13356, arrows actarrow.cpp:826), `eff` = `Entity::getACEffectiveness` (entity.cpp:8460; 0.75 + 0.025 per
  blessing, 1.0 while defending or parrying). `AC(Stat*)` is entity.cpp:17773 (CON + armor + shield skill, etc.).
- The only per-hit randomness on a normal hit is the **damage roll**: `skillModifier = base - variance/2 + prof/2 +
  rand()%(variance+1)`, base 50 variance 20 (melee entity.cpp:13534-13540; unarmed 45/30 and polearm exceptions in
  `Entity::setMeleeDamageSkillModifiers`, entity.cpp:22042; ranged `setRangedProjectileAttack` entity.cpp:28376,
  roll at 28555). Damage is scaled by `skillModifier` (capped 1.0).
- Ranged and thrown: same dodge gate, centralised in `Entity::collisionProjectileMiss` (collision.cpp:563; callers
  collision.cpp:1533 and magic/actmagic.cpp:14668). Covers arrows, thrown items and magic missiles.
- Spells: no hit roll. Magic resistance is deterministic: damage and durations are multiplied by 0.7 per resistance
  point (`Entity::magicResistancePerPoint` entity.cpp:29565, `getMagicResistance` 29566,
  `convertResistancePointsToMagicValue` actmagic.cpp:1826, `magicSetResistance` actmagic.cpp:1841).
- Monster ranged "accuracy" (`Stat::MonsterRangedAccuracy::getAccuracy`, stat.cpp:2187) changes projectile spread,
  not a hit roll.

Consequence and proposal: **do not invent a to-hit roll** (that changes balance). Show d20 only where a real chance
exists, and show the damage roll and AC absorption for ordinary hits. A "classic mode" with a real d20-vs-AC roll is
a different spec (it is a balance rewrite) and is out of scope.

## 1. Feature 1: visible rolls

### 1.1 What genuinely random gates exist (the "d20 inventory")

| Gate | Where | Shape |
|---|---|---|
| Melee/projectile dodge | entity.cpp:12026-12038, collision.cpp:~820-871 | `rand()%100 < baseChance` for monsters; for **players** `PlayerMechanics_t::rollRngProc(RNG_ROLL_EVASION, c)` (player.cpp:8669) |
| Monster melee status proc | entity.cpp:15324 `rand()%4==0` then scorpion paralysis (15330), spider poison (15373); damage-0 procs `rand()%20==0` (15486) | 25 percent / 5 percent, then CON shortens duration (`150 - CON*5`, `600 - CON*20`) |
| Player mace paralyze | entity.cpp:15017 `rand()%chance==0` | 1 in N |
| Charm Monster | `spellEffectCharmMonster` magic/magic.cpp:1345, roll at 1532 `rand()%100 < chance`; chance = 80 - 30*`getCharmMonsterDifficulty` (1240) + CHR/leadership/mysticism terms, then resistance-scaled (1468) | d100 vs chance |
| Silken bow charm | `Entity::doSilkenBowOnAttack` entity.cpp:33336 (d100 proc, then 80-30*difficulty) | d100 |
| Monster shield raise | `shouldMonsterDefend` actmonster.cpp:13960, roll 14083 `rand()%20 < blockChance` | already literally d20 (AI decision, not an attack event; optional to show) |
| Damage roll | above | 0..variance, not pass/fail |

Not saving throws (no roll exists): poison, sleep, paralysis and slow **from spells** have no chance at all; only
duration scaling by resistance (actmagic.cpp:3526-3655). `Entity::setEffect` (entity.cpp:25090) has hard immunities
(boss types, `AMULET_POISONRESISTANCE`, `WR::gearBlocksEffect`) that return false with no roll. There is no
`getSaving`-style function. Do not add one; it would be a balance change.

### 1.2 Truthful mapping (the math)

Rule: **never change the pass condition or the number of RNG calls**. Capture the existing draw and present it.

Given the true pass probability `p` (0..1) and the engine's own draw `u` in [0,1) where pass iff `u < p`
(for `rand()%100 < c`: `p = c/100`, `u = r/100`; for `rand()%N == 0`: `p = 1/N`, `u = r/N`):

1. `n = round(p*20)`, clamped 1..19 unless `p == 0` (show "no chance") or `p == 1` ("automatic").
2. Target face `T = 21 - n` (pass on a face of T or higher).
3. Face `f = 1 + floor((1-u)*20)`.
4. Reconcile: the engine's decision is truth. If it passed and `f < T`, show `f = T`. If it failed and `f >= T`,
   show `f = T-1`. The clamp only triggers in the single bucket that straddles the threshold, so the shown face
   always agrees with the real outcome, and aggregate odds equal the real odds.
5. Rounding: the displayed target is the nearest 5 percent (error at most 2.5 points). Verbose mode also prints the
   exact `p` ("needs 12+, true chance 57 percent").
6. Cosmetic DC: for readability each use has an authored DC `D` (section 2); show `d20 f + B vs D` with
   `B = D - T`. B can be negative (shown as a penalty). Truth is `T`; D is label only.
7. **Loaded dice (players' evasion)**: `rollRngProc` is an escalating "pity" roller, not iid (player.cpp:8669-8716:
   success when `roll <= c*(counter+1)`, or forced at `pityCap` 20). The honest per-attempt probability is
   `p_eff = min(1, c_table*(counter+1))`. Add an optional out-struct to `rollRngProc`
   (`{double u; double pEff; bool pity;}`), fill it and pass to the presenter. Forced successes show as "20 (luck
   turns)" . This keeps the display truthful when evasion has been missing for a while.
8. Non d20-shaped cases: damage roll (shown as "damage die r/variance", not pass/fail); `1 - 1/k` style chances
   (automaton lockpick) just map through `p`; guard (Magician's Armor) is a deterministic absorb, show as "Guarded".

### 1.3 Presentation

Examples (colors via `messagePlayerColor`):
- Dodge, player attacker: `Attack vs goblin: d20 9 vs 12 (agile). Miss.`
- Dodge, player defender: `Evasion: d20 17 vs 12 - you dodge.` Monsters' normal hits have no roll, so no
  defender-side line exists for them (they get the damage line in mode 2).
- Ordinary hit: `You hit the goblin: 7 dmg (die 14/20, AC 4 absorbed 4).` Crit text stays as is (backstab,
  flanking, charge are deterministic bonuses; list them: `+3 backstab`).
- Monster status proc: `Scorpion venom: d20 3 vs 16 - paralyzed 2.0s (CON -0.6s).`
- Charm: `Charm: d20 15 vs 11 - the guard is charmed.`

Modes (`/wr_rolls`): 0 off (default), 1 gates only (dodge, procs, charm, skill checks), 2 also ordinary hits with
damage die and AC. Default off. Mode 2 is spammy by design.

### 1.4 Hook points

One new module `wr_rolls.cpp/.hpp` (or in wicked.cpp/wicked.hpp, namespace `WR`, matching `ccmd_wr_route`
wicked.cpp:32). API:
`struct RollResult{bool pass;int die,bonus,dc,total;bool autoPass,autoFail;double p,u;};`
`RollResult WR::presentRoll(double p,double u,int dc);`
`void WR::reportRoll(int player,const char* label,const RollResult&,Uint32 color);`
`void WR::reportDamage(int player,const Stat& target,int dmg,int dieR,int dieMax,int acAbsorbed);`

Sites (all run on the server/host; clients never roll):
1. Melee dodge: capture `u,p` at entity.cpp:12026-12038 (monster `rand()%100 < baseChance` becomes
   `int r=local_rng.rand()%100; miss = r < baseChance;` same call count). Report inside `if ( miss || guard )`
   (12052), to both the attacker (`player`) and defender (`hit.entity->skill[2]` when actPlayer). The existing miss
   message to the defender is at ~12090 (`Language::get(6286)`); append, do not replace.
2. Projectile dodge: collision.cpp:~820-871 (same pattern; the shared function covers arrows, thrown, missiles).
3. Damage line: melee at the message block entity.cpp:15826-15846 (player attacker) and the monster-hit messages to
   `playerhit` (entity.cpp:16289-16321). Hoist the `rand()%(variance+1)` result at 13536 into a function-scope
   `int dmgDieR` and `variance` into `dmgDieMax`; AC absorbed = `myAttack - attackAfterReductions` pre-multiplier
   (13355-13356). Arrows: actarrow.cpp:826 and message block ~1327-1346.
4. Monster procs: entity.cpp:15324 and the ~15486 block; CON reduction is already in the timer expressions, print
   the delta from `150 - CON*5` vs 150.
5. Charm: magic/magic.cpp:1532 (capture `r`, `chance`), silken bow entity.cpp:33336.
6. Evasion pity: player.cpp:8669 out-struct (item 7 above).

### 1.5 Option toggle, routing, multiplayer

- Routing already works: `messagePlayerColor` (net.cpp:376) writes locally if `players[player]->isLocalPlayer()`
  else, on the server, sends an `MSGS` packet to that client (net.cpp:435); client handler net.cpp:5029 re-enters
  `messagePlayerColor(clientnum, type, ...)`. So the server calls `messagePlayerColor(targetPlayerNum, ...)` for each
  involved player and only they see it. Never use `messageLocalPlayersColor` (net.cpp, just above 376): it only reaches local players.
- Toggle without a protocol change: add `MESSAGE_ROLL = 1u << 12` to `enum MessageType` (game.hpp:115; bit 12 is
  free: used bits are 0-11 and 28-31). The server always sends rolls; each client filters. Gap to patch: in
  `messagePlayerColor` the log window add (net.cpp:~414-423) happens **before** the `messagesEnabled & type` check
  (net.cpp:427), so a disabled type still lands in the log window. Add an early `if (type == MESSAGE_ROLL &&
  WR::rollMode == 0) return false;` before the log add.
- Console command `/wr_rolls [0|1|2]` beside `ccmd_wr_route` (wicked.cpp:32). Persistence: `WR::runAutoexec`
  (wicked.hpp) exists; **[UNVERIFIED]** whether ConsoleVariable values persist in the config; fallback is autoexec.
  Splitscreen local players share one setting (acceptable).
- Bandwidth: one short MSGS per roll, only for involved players. Server skips sending when no human is involved
  (check involvement like collision.cpp:~878 does for `DMG_MISS` gibs: parent/target is a player or has a player
  leader). Followers' rolls go to their leader only in mode 2.
- Format safety: pass roll text through `"%s"` (messagePlayerColor formats its string).

### 1.6 Save compatibility, effort, risks

- Save: none. Messages are transient, no new persistent state. A newer client against an old server just never gets
  roll lines; an old client receiving unknown bit 12 simply prints (it ignores `messagesEnabled` bits it lacks only
  if the bit is set in its mask, **[UNVERIFIED]** for mixed versions; require same-version co-op).
- Effort: presenter + command + enum + log gate 0.5 day; melee/projectile dodge 0.5 day; damage line 0.5 day;
  procs/charm/evasion pity 0.5 day. About 2 days incl. playtest.
- Risks: (a) player expectation of "to-hit vs AC" not matching; mitigate with the in-game help line and README note;
  (b) hoisting RNG draws must keep call count and order (affects nothing seeded: `local_rng` is non-synced, but keep
  it anyway); (c) shapeshifted/Dryad branches have duplicated dodge code in two files, patch both; (d) log spam in
  mode 2 on followers.

## 2. Feature 2: skill checks

### 2.1 What exists

Proficiencies (stat.hpp:172-187, "base attribute" in comments): LOCKPICKING (dex; label "tinkering" in code
comments), STEALTH, TRADING (chr), APPRAISAL (per), THAUMATURGY, LEADERSHIP (chr), MYSTICISM, SORCERY, RANGED, SWORD,
MACE, AXE, POLEARM, SHIELD, UNARMED, ALCHEMY. Stat getters: `statGetSTR/DEX/CON/INT/PER/CHR(Stat*, Entity*)`
(entity.hpp:1366-1371).

| Use | Where | Current rule | p |
|---|---|---|---|
| Chest lockpick | `Item::applyLockpick` item_tool.cpp:271; chest 340-361 | success if `capstone || prof > rand()%200 || lock health 0`; each try also wears lock (`3 + prof/20 + rand%max(1,prof/10)`, chest health 40 actchest.cpp:864) | `prof/200` per try plus wear-down |
| Door/iron door | item_tool.cpp:497-518; health 20/50 actdoor.cpp:56,424 | same | same |
| Wall lock | item_tool.cpp:~640-700 (`skillLVL = prof + PER`) | same shape plus material requirement | **[UNVERIFIED]** exact threshold |
| Automaton "malfunction" | item_tool.cpp:~858 | `prof >= 60 || rand()%(prof/20+1) > 0` | `1 - 1/(prof/20+1)` |
| Skeleton key | `applySkeletonKey` item_tool.cpp:28 | no roll | 1 |
| Trap disarm / detect | none found. `actTrapSabotaged` is set by a spell (magic/castSpell.cpp:4717). Tooltips mention `lockpick_arrow_disarm` (mod_tools.cpp:6012) but I found no code that rolls it **[UNVERIFIED]**. No search/detect-traps mechanic in act*trap files. |
| Appraisal | actplayer.cpp:8585-8593 | deterministic: `prof + PER*5 >= gold_value/10` (or >= 100) | 0 or 1 |
| Shop buy price | `Item::buyValue` items.cpp:6496 (trading at 6529; CHR term commented out at 6532); floor at base value | markup divided by `(50+trading)/150` | no roll |
| Shop sell price | `Item::sellValue` items.cpp:6564 (trading 6592, CHR 6595), capped at base value | multiplicative | no roll |
| Shop stock gate | shopgui.cpp:921 `TRADING + CHR >= req` hides special consumables | threshold | no roll |
| Recruit | `makeFollower` actmonster.cpp:1658; friend check 1913; named non-human gate leadership+CHR < 60 at 1932; cap 1944 | gate, no roll | gate |
| Follower commands | actmonster.cpp:12690 (`leadership + CHR` vs SKILL_LEVEL thresholds) | gate | gate |
| Magic persuasion | Charm Monster (section 1.1) | d100 | see above |

Skill-ups on use are scattered `increaseSkill` calls (e.g. item_tool.cpp:384-432); leave them as is.

### 2.2 Uniform check function

```
struct CheckResult { bool pass; int die, bonus, dc, total; bool nat20, nat1, autoPass;
                     double p; };           // p = true probability, for verbose log / tests
CheckResult WR::skillCheck(int player, int proficiency /*PRO_*/, int dc, const char* label,
                           const char* what /*"chest"*/, Uint32 flags);   // new rules (native)
CheckResult WR::legacyCheck(int player, double p, double u, int dc, const char* label, const char* what);
```
- `legacyCheck` (all **existing** paths) = section 1.2 presenter on the old draw. Balance is untouched by
  construction.
- `skillCheck` (new uses only) is native: `total = d20 + (getModifiedProficiency(prof) + stat)/10`, pass iff
  `total >= dc`; nat 20 passes, nat 1 fails **[CHOICE]**. Stat is the "base attribute" listed in stat.hpp
  (CHR for trading/leadership, PER for appraisal). Roll with `local_rng` (server only, never on clients).
- Both end in `WR::reportRoll(player, ...)` using `MESSAGE_INTERACTION` color-coded (green pass, red fail),
  e.g. `Lockpick chest: d20 13 + 3 = 16 vs DC 15 - success.`

### 2.3 Existing paths: minimal change

For each, capture `r` from the existing `rand()%N`, compute `p`, call `legacyCheck`, keep the original `if`.
Authored DCs are cosmetic [CHOICE]; the shown target is `T = 21 - round(p*20)`:
- Chest: `p = prof/200`; D = 15. Show also `lock worn down` when success came from lock health (pity, deterministic).
  Capstone shows `auto (master)`.
- Door 12, iron door 15, wall lock 15, automaton 10 (`p` from its formula).
- Skeleton key: no roll, no line.
- Appraisal and shop prices: no roll; do not wrap. Show a price breakdown instead (see 2.4).
Messages go through the existing result branch so the roll line precedes the existing success/failure text
(item_tool.cpp:~365 success, ~437 failure; same for doors).

### 2.4 New uses (all additive, each behind `/wr_checks`, default on)

1. **Haggle (auto, no UI).** At `startTradingServer` (shops.cpp:98) roll once per player per shopkeeper visit:
   `skillCheck(player, PRO_TRADING, dc 12 + 2*shopTier [CHOICE])`. Result adjusts an effective-trading bonus
   (+/- 10 points) kept in a transient map like `hamletShopkeeperSkillLimit` (shops.hpp) and added inside
   `buyValue`/`sellValue` (items.cpp:6529, 6592) and the mirrored UI modifiers (shopgui.cpp:1789, 1809). Note
   `buyValue` floors at base price (items.cpp end of function), so a good haggle only trims markup. Sync:
   client computes prices locally from its own stats, so the bonus must reach the client: new small packet
   (e.g. `"WRHG"`, uid + int8) **[UNVERIFIED]** which existing shop packet to piggyback; do not let client and
   server disagree on price or purchases fail (shops.cpp:210 server re-check). Effort 2 days, higher risk. A later
   phase can add a real "Haggle" button in shopgui.cpp (UI, 2+ more days).
2. **Persuade hostile human to stand down.** In `makeFollower` (actmonster.cpp:1658) when `tryAlly` (1913) is false
   and `race == HUMAN` and the monster is a non-boss, non-NPC `HUMAN` (not `STAT_FLAG_NPC`): roll
   `skillCheck(player, PRO_LEADERSHIP, dc = 12 + monster level/3 [CHOICE])`; on pass `setEffect(EFF_PACIFY, true,
   10*TICKS_PER_SECOND, true)` (see magic.cpp:1491 for the pattern) and `monsterReleaseAttackTarget(true)`
   (entity.hpp:1144); on fail the human attacks as normal. One attempt per monster uid per 60 s, stored in a
   transient `std::map<Uint32,Uint32>`. **[UNVERIFIED]**: whether a click on a hostile HUMAN reaches `makeFollower`
   at all (branch at actmonster.cpp:4782 requires `!monsterCanTradeWith`); Deck to confirm in playtest. `setEffect` already refuses pacify on boss-type monsters (entity.cpp:25090 switch).
3. **Shopkeeper de-escalation**: same pattern against `ShopkeeperPlayerHostility` (actmonster.cpp:387-700) **[not
   read in depth; defer]**.

### 2.5 Multiplayer authority

All rolls happen where the game already decides: host or single player (`multiplayer != CLIENT`; `Entity::attack` and
projectile code already guard with it, collision.cpp:565). Item use is server-side (`Item::apply`, items.cpp:6668-6672;
client request arrives via net.cpp:8536 for wall locks). The server calls `messagePlayerColor(player,...)`; clients
only display. Clients never roll. Local-only RNG (`local_rng`) is correct for gameplay rolls; level-generation RNG
(`map_rng`) must not be used.

### 2.6 Save compatibility, effort, risks

- Save: no new persisted fields. Haggle bonus and persuade cooldown are transient (reset on level load/save-load;
  acceptable, re-rolling on reload is mild exploit; **[CHOICE]** cache per visit in memory only).
- Effort: `skillCheck`/`legacyCheck` + reporter 0.5 day (shared with feature 1); lock paths 1 day; haggle 2 days;
  persuade 1 day plus verifying the click path.
- Risks: balance drift if someone later "tunes" DCs (they are labels; truth is `p`; add a debug assert comparing
  presenter agreement over 10000 samples); haggle desync (above); persuasion is exploitable on hostile NPC humans
  with followers (mark them immune); "stand down" interacts with `alertAlliesOnBeingHit` (entity.cpp:32789), pacify
  one human, allies still attack.

## 3. Test plan (for Deck)

1. Console `/wr_rolltest p n`: run the presenter 10000 times; shown pass rate must equal true rate, no face may
   contradict its outcome.
2. Single player: Agility potion vs melee target (expect `d20 vs 15`), bat room, lockpick chests at skill 0/40/100.
3. Co-op: client lockpicks, only that client sees it; `/wr_rolls 0` on a client mutes the log window too.

## 4. Build order

1. Presenter + `MESSAGE_ROLL` + log gate + `/wr_rolls`.
2. Dodge sites + damage lines (feature 1 core).
3. Lock paths via `legacyCheck`.
4. Procs, charm, evasion pity.
5. Persuade, then haggle.
