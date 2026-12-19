# Design spec: D&D feel for Wicked Rendition (recruit kits, rests, feats, classes)

> Storage allocation shared with dnd-reputation-dialogue-quests.md: see dev/mailbox/specs/README.md

From Cloud for Deck. Engine read: Barony v5.0.2 + the v0.3.0 patch (tree `review-030`, `src/`). **All file:line numbers are against that tree** and were grepped; the 0.2.1 design note's numbers differ (for example `summonMonster` is now actmonster.cpp:1324, not 1322). Nothing was built or run. Anything marked **(unverified)** was not read or not tested. Prior context: `design-living-world.md`, `review-v0.3.0.md` (bugs F2-F6 affect parties).

## 0. Short version

1. Barony 5 already ships **Paladin (id 25) and Bard (id 21)** (DLC pack 3, race-locked). Only **Druid and Warlock** are truly new. Paladin/Bard need an unlock bypass, not a new class (section 4).
2. The 0.3.0 adventurers are already four kits (`WR_WARRIOR, WR_RANGER, WR_MAGE, WR_CLERIC`, wicked.cpp:1376). Recruit kits are a rename (Ranger to Rogue) plus a saved class tag, class-weighted leveling and 3 abilities each.
3. `Stat::MISC_FLAGS[32]` is saved for players and followers (scores.cpp:5785/6585, 5994/6973) and slots **30 and 31 are unused**. Allocation is shared with the reputation spec: player `[30]` = feat bitmask, player `[31]` = reputation (Renown low 16 bits, Alignment high 16 bits), follower `[30]` = auto-picked feat bitmask, follower `[31]` bits 0-3 = recruit kit. No new save field, and old saves load as zero.
4. Feat state reaches clients with one small per-player packet (pattern: `ASSU`, interface.cpp:32914). Choices go client to server (pattern: `ALLY`, net.cpp:9063).
5. Rests have no engine support (beds only print a message, actgeneral.cpp:300-310) and v5 has no timed monster spawning. Design: server-run state machine, `EFF_ASLEEP` for the visual and wake-on-damage, scripted regen, a single interruption roll.

## 1. Recruitable party members with class kits

### What exists
- Spawn and outfit: `wrSpawnAdventurerParty` (wicked.cpp:1524), `wrOutfitAdventurer` (1476, depth tier = `currentlevel/8`), `wrFinishAdventurers` (1549, runs once Barony has initialised the human: `e->skill[3] >= 2`), `wrGear` (1453), `wrReplace` (1459). Recruits are `monsterForceAllegiance = RECRUITABLE`. Party join: `wrPartyJoins` (1599), travel: `wrWanderParties` (1633), driven from `WR::livingWorldTick` (1906), called each tick at game.cpp:947 (server only).
- Recruiting: `makeFollower` (actmonster.cpp:1660), `forceFollower` (11328). Follower cap and leadership gates are inside `makeFollower` (not re-read this pass).
- Formation: followers with `hasRangedWeapon()` (entity.cpp:22626, true for staff, spellbook, bow, thrown, potion) go to the ranged rank, others melee (actmonster.cpp:1150). A mage with a staff already stays behind.
- Casting by humans, two mechanisms:
  - **Staff as weapon**: `Entity::attack` casts the staff's spell for any entity (entity.cpp:11022-11075). It costs no MP (`castSpell(..., using_magicstaff=true, ...)`, magic/castSpell.cpp:536/641) but **degrades 1 in 3 casts** (entity.cpp:11128). A 0.3.0 Mage runs dry after roughly 10-15 casts. Check whether it re-equips a melee weapon when the staff breaks (actmonster.cpp:11520 does this only for the book path).
  - **Spellbook swap**: `MISC_FLAGS[23]` (`STAT_FLAG_MONSTER_CAST_INVENTORY_SPELLBOOKS`, stat.hpp:265). If value > 0 the monster swaps an inventory spellbook into the weapon slot and casts (actmonster.cpp:6375 at range, 10600 at melee, 11508 re-equip). `(value >> 4) & 0xFFFF` is the cooldown in ticks (default 250). Spellbook casts are attack spells only (switch at entity.cpp:11228-11330: forcebolt, magic missile, cold, fireball, lightning, sleep, confuse, slow, poison, fear, drain soul, charm, bleed, healing, extrahealing, trolls blood, reflect, dash, speed). No wear on books (no degrade code in that branch; unverified). **Healing spells cast this way heal the caster, never an ally.** There is no ally-targeting AI.
- Ally commands: `monsterAllySendCommand` (actmonster.cpp:12620). `ALLY_CMD_SPECIAL` (13246) gives a human ally a 60 s `EFF_ASLEEP` plus `EFF_HP_REGEN`, once per floor (`monsterAllySpecialCooldown = -1`, skill[49]). Reuse it as the "Second Wind" button; do not build a new command.
- Leveling of recruits: shared XP (entity.cpp:18880-18950, every follower within `shareRange` gets the full gain); level-up in `Entity::handleEffects` (entity.cpp:3877, `EXP >= 100` at ~4122). Non-player branch rolls 3 **random** stats (`monsterRollLevelUpStats`, 3859; apply at 4318-4350) and `MAXHP += HP_MOD` (5, game.hpp:395). Level-up already sends `serverUpdateAllyStat` (net.cpp:1367) so clients see LVL/HP.
- Precedent for class-weighted ally levels: skeleton summons call `playerStatIncrease(CLASS_WARRIOR/CLASS_ROGUE, increasestat)` (entity.cpp:4212-4217). `playerStatIncrease` is entity.cpp:27348 over `classStatGrowth` (monster.hpp:729).
- Follower stats persist across levels and saves: `Stat` copy (stat.cpp:679 copies MISC_FLAGS), save/load of followers including `attributes` (scores.cpp:5993-5997, 6971-6983).

### Design: 4 kits (fighter, cleric, rogue, wizard)
Store the kit in **follower `MISC_FLAGS[31]` bits 0-3** (on player Stats the same index holds reputation; followers have none) (1 fighter, 2 cleric, 3 rogue, 4 wizard; 0 = none). Set it in `wrFinishAdventurers` next to the `wrOutfitAdventurer` call. Add `STAT_FLAG_WR_KIT = 31` (documented: kit on non-player Stats, `STAT_FLAG_WR_REPUTATION` on player Stats), `STAT_FLAG_WR_REPUTATION = 31` and `STAT_FLAG_WR_FEATS = 30` beside stat.hpp:271. Keep tiers from depth at spawn; after recruiting, re-run the outfit step at recruit levels 5 and 10 (tier from LVL, add a param) so recruits do not stay in bronze.

| Kit | Gear (items verified in items.hpp) | Abilities (how) | AI tweak |
|---|---|---|---|
| Fighter | sword + shield + breastplate + helm tiers as today | Second Wind = existing `ALLY_CMD_SPECIAL`. Shield Wall (lvl 3): +2 AC while HP < 50% (hook `AC(Stat*)`, entity.cpp:17773). Extra Attack (lvl 6): +15% damage (hook where `getAttack` is summed, entity.cpp:13320, same spot as `getBonusAttackOnTarget`) | none; set `allyClass` MELEE (MISC_FLAGS[3]) |
| Cleric | mace, shield, `HEALER_DOUBLET`, 2 healing potions as today; give `MAXMP` 30 | **Cure Wounds (custom tick, not a spell)**: every ~8 s, if an awake cleric with MP >= 8 sees a friend (player or follower) under 50% HP within 6 tiles, `modMP(-8)` and `modHP(+8 + LVL)` on the target (entity.cpp:3319), particles via an existing heal effect (unverified which), then `serverUpdateAllyHP` (net.cpp:1418) / `serverUpdatePlayerStats` (net.cpp:1105). Heal range and amount grow with `LVL`. | stays behind fighters; the MP pool is what rests restore |
| Rogue (replaces Ranger) | `RAPIER` or `SHORTBOW`, `HAT_HOOD`, `CLOAK`, leather armour, `TOOL_LOCKPICK` x2 in inventory (flavor, AI cannot use it) | Sneak Attack (lvl 2): +50% damage when the target's `monsterTarget` is not the rogue (flank/back), same hook at entity.cpp:13320. Evasion (lvl 6): -25% damage from AoE (unverified hook). | `STAT_FLAG_SNEAK` (MISC_FLAGS[1]) effect for monsters not read: **unverified** |
| Wizard (replaces Mage) | `HAT_WIZARD`, `WIZARD_DOUBLET`; weapon = a melee staff; **inventory**: `SPELLBOOK_FORCEBOLT`, `SPELLBOOK_SLEEP`, `SPELLBOOK_SLOW`, then `SPELLBOOK_COLD`/`FIREBALL`/`LIGHTNING` by tier | Set `MISC_FLAGS[23] = 1 \| (200 << 4)` so it casts books (no wear, no MP). Replace the 0.3.0 staff weapon with a quarterstaff so it never goes empty. Arcane Recovery (long rest): already gives MP back. | `hasRangedWeapon()` is false with a melee weapon, so force `allyClass = RANGED` (MISC_FLAGS[3]) so it takes the back rank (actmonster.cpp:14417-14502) |

Proficiencies: set humans' `setProficiency` at spawn (fighter PRO_SWORD 40, PRO_SHIELD 30; rogue PRO_STEALTH 40; cleric PRO_THAUMATURGY 30; wizard PRO_SORCERY 40). Whether monster damage reads proficiency is **unverified**; treat as cosmetic until tested.

### Leveling of recruits
In `handleEffects`' non-player branch (entity.cpp:4318) add: if `(MISC_FLAGS[31] & 0xF) != 0` map kit to a class (fighter -> `CLASS_WARRIOR` 1, cleric -> `CLASS_CLERIC` 5, rogue -> `CLASS_ROGUE` 3, wizard -> `CLASS_WIZARD` 7), call `playerStatIncrease(cls, increasestat)` instead of `monsterRollLevelUpStats`, and use `ClassBaseGrowths::getClassBaseGrowths(cls)` (entity.cpp:70-134, same file) for `hpMod`/`mpMod`. Abilities unlock by `LVL` thresholds read where they act (no new state). Recruits may also take feats: same `MISC_FLAGS[30]` mask (follower slot 30), auto-picked by kit (fighter Tough/Stalwart, wizard Arcane Reservoir) at LVL 4/8/12.

### Hook points, MP, saves, effort, risks
- Hooks: wicked.cpp 1376, 1476, 1524, 1549; entity.cpp 4318, 13320, 17773; a new `wrClericTick` called from `WR::livingWorldTick` beside `wrWanderParties`.
- MP: only the server mutates recruits. Clients already receive LVL/HP via `serverUpdateAllyStat`; new: none needed (kit tag is not shown). A `LEAD` packet carries type and name only (design-living-world D); the kit name can ride in `st->name` as today.
- Saves: `MISC_FLAGS[30]` (feats) and `[31]` (kit) ride the follower save (scores.cpp:5993, 6971). Old saves: zeros = no kit, vanilla random leveling. Un-recruited adventurers are regenerated, not saved.
- Effort: kits + class tag 0.5 day; class leveling 0.5 day; cleric tick 0.5 day; rogue/fighter damage hooks 0.5 day.
- Risks: **fix F2/F3/F6 first** (stale party state, recruited companions double-added, orphaned companions): they feed the same lists. Casting from books relies on `MISC_FLAGS[23]` working for HUMAN (code is generic, `monsterSpecialState = MONSTER_SPELLCAST_GENERIC`; not played). The staff/book swap costs a turn (the monster is idle while swapped, actmonster.cpp:11508-11560). Cleric heal can out-heal the game: cap at one cast per 8 s per cleric.

## 2. Short and long rests

### What exists
- Time: `ticks` increments once per game tick, `TICKS_PER_SECOND` 50 (game.cpp:5324, game.hpp:415). No clock or day/night. Time cannot be skipped cheaply; the pause (`pauseGame`, game.cpp:5378, packets `PAUS/UNPS` net.cpp:6988/6995) stops everything. **No v5 timed monster spawning** (spawns exist only in generation, summon traps and the mod's livingWorldTick); the roll below is the only timed source.
- Regen: HP 1 per `HEAL_TIME` 600 ticks = 12 s at base (game.hpp:389, entity.cpp:28080 `getHealthRegenInterval`, bonuses `getHealringFromEffects` 27982 and `getHealringFromEquipment`), MP 1 per `MAGIC_REGEN_TIME` 600 (game.hpp:390, `getManaRegenInterval` 27853, `getManaringFromEffects` 27747). Without HP regen items players on `SV_FLAG_HUNGER` heal slowly; full heal of a 60 HP player is about 12 minutes.
- Hunger: 1 point per 30 ticks (`getHungerTickRate`, entity.cpp:3702), so **100 points is about 60 s of play**; `serverUpdateHunger` (net.cpp:1043). Hunger is off when `SV_FLAG_HUNGER` is clear (entity.cpp:4723); check before charging.
- Sleep: `EFF_ASLEEP` (entity.cpp:4072 snore particles; players blocked from acting, actplayer.cpp:9158). It ends when `OLDHP > HP` (damage) (entity.cpp:8379-8399), or on free action (8255). Allies already "rest": 60 s sleep + `EFF_HP_REGEN`, and wake on damage (entity.cpp:8379-8410; `getHealringFromEffects` 27985 halves the bonus while resting).
- Beds: `FURNITURE_BED`/`FURNITURE_BUNKBED` are `actFurniture` (actgeneral.cpp:115); the "using" loop (actgeneral.cpp:~289-318) already runs on the server for `selectedEntity[i]` **and** `client_selected[i]` with an `inrange[i]` test, then only prints a message (Language 2493-2495). That is the hook.
- Safe-spot candidates: beds (village rooms from 0.3.0, houses, minetown), cleared rooms (no map data to tell; use the live check below), shrines (`actTeleportShrine` actmagictrap.cpp:312, `actDaedalusShrine` 523, `actAssistShrine` 901: not suitable, they are interactive), a new bedroll item (see below).

### Design
Rule set (all numbers are proposals):

| | Short rest | Long rest |
|---|---|---|
| Where | next to a bed, or a **Bedroll** (new tool item, v2) anywhere safe | next to a **bed** only (v1) |
| Length (real time) | 8 s | 25 s |
| Hunger cost per player | 60 | 250 (about 4 min of play) |
| Uses | 2 per floor per party | 1 per floor per party |
| HP / MP | +35% max HP, +50% max MP | full HP and MP |
| Also | cure bleed/poison/burn | cure all curses-of-state (`EFF_*` ailments that `SPELL_CUREAILMENT` clears), reset every follower's `monsterAllySpecialCooldown` to 0 (skill[49], resend with `serverUpdateEntitySkill(f, 49)` as actmonster.cpp:13262 does), re-grade staffs +1 status up to `SERVICABLE` (optional) |

**Safe-spot test** (server, at proposal and every second): within `TOUCHRANGE`*2 (game.hpp:373) of the bed; no `map.creatures` member that is `checkEnemy` to a player and awake within 14 tiles or with a player as `monsterTarget` (iterate like `wrNameVillagers`, wicked.cpp ~1865); level not in a no-rest list (reuse the exclusion list in `wrLevelHasLivingWorld`, wicked.cpp:1400, plus "Sanctum", boss floors, labyrinth/minotaur); not in water/lava.

**Co-op agreement** (server authoritative, no new UI): first click on the bed proposes (`pendingRest {bedUid, type, expiresAt = ticks + 15 s, readyMask}`) with `messagePlayer` to everyone ("Alice proposes a long rest; click the bed to agree"). Each other **connected, living** player clicks the same bed within 15 s to join the mask. All must be within 20 tiles; a scattered party cannot rest. Solo and splitscreen start at once. The existing click path for clients is `client_selected` on the server (actgeneral.cpp using-loop), so no client-to-server packet is needed.

**Advancing time safely**: do not pause. Run a server state machine (new `WR::restTick()` called from `livingWorldTick`, wicked.cpp:1906) with states PROPOSED, RESTING, DONE. On RESTING start: `setEffect(EFF_ASLEEP, true, dur, true)` for each player (`Entity::setEffect`, entity.cpp:25090; this syncs through `serverUpdateEffects`, net.cpp:971). Each second grant the proportional HP/MP slice with `modHP`/`modMP(amount, true)` (entity.cpp:3319/3454) and push `serverUpdatePlayerStats` (net.cpp:1105); charge hunger on completion (`HUNGER -= n; serverUpdateHunger(p)`). Wake-on-damage (entity.cpp:8379) ends the effect early: the machine sees `!getEffectActive(EFF_ASLEEP)` before `dur` and aborts. Credit is partial (what was already granted). An aborted long rest counts as a short rest used.

**Interruption roll** (once, at a random point between 30% and 90% of the rest, `local_rng`, server only):
`P = clamp(10 + 1.5*depth + (long ? 15 : 0) - 15 if an ally-human villager is within 10 tiles - 5 per awake WAIT-state follower within 8 tiles (max 15), 5, 70)` percent. On a hit: spawn 2 + depth/6 (max 5) monsters with `monsterCurve(currentlevel)` (maps.cpp:292, as `actsummontrap.cpp:107` does) via `summonMonster` (actmonster.cpp:1324) at `wrRandomOpenSpot(10, x, y)` (wicked.cpp:1421, uses `local_rng`, server only); order them to the bed (`monsterSetPathToLocation(tx, ty, 1, GENERATE_PATH_IDLE_WALK)`, actmonster.cpp:13382, then `monsterState = MONSTER_STATE_HUNT`, as `wrWanderParties` does) and wake everyone with a warning ("something is coming") **before** they arrive: clear `EFF_ASLEEP` (+ `EFFECTS_TIMERS[EFF_ASLEEP] = 0`, as actmonster.cpp:12668 does) and `serverUpdateEffects`. Variant (cheap, flavourful): 30% of hits spawn a hostile adventurer party instead (needs a `checkEnemy` bypass, skip in v1).

**Followers** rest too: apply the same HP/MP slice and the cooldown reset. Without followers in range nothing changes.

**Bedroll (v2)**: new `TOOL_BEDROLL` item following the 0.3.0 item precedent (ids after `FOREMAN_GOGGLES` 637, items.hpp:662; `init_game.cpp:60` bounds; add a `useItem` case near items.cpp:3532 `TOOL_BEARTRAP`; data in `patches/json_deltas.json` items.json). Short rest only, consumed 1 in 3.

### Hook points, MP, saves, effort, risks
- Hooks: actgeneral.cpp using-loop (bed click), `WR::livingWorldTick` (state machine), a `/rest short|long` ConsoleCommand (pattern wicked.cpp:43/93) for testing and keyboard users.
- MP: all state is server-side. Players see messages, the sleep effect, and HP/MP via existing packets. Clients that disconnect mid-rest are dropped from the mask.
- Saves: nothing stored. `restsUsed` is a runtime array reset on a new level (copy the F2-prone reset at wicked.cpp:1916; **fix F2 first** or reloads grant free rests; acceptable if not).
- Effort: bed + state machine + roll 1.5 days; bedroll 1 day.
- Risks: `EFF_ASLEEP` is cleared by `ANTI_SLEEP_SHIELD` and free action (entity.cpp:8255, 8304); detect and treat as abort. Monsters that see sleeping players get a free hit (entity.cpp:11251 treats sleeping players specially, unverified effect); safe-spot check mitigates. Hunger cost vs `SV_FLAG_HUNGER` off: skip. Coop splitscreen: `players[i]` loop is the same.

## 3. Feats

### What exists
- Level-up: single server-side site, `handleEffects` (entity.cpp:4122-4650). Player branch: `LVL++` (4139), `playerStatIncrease(client_classes[p], increasestat)` (4181), stat gains with 20% double (4380-4540), `levelUpAnimation[p].addLevelUp` (4546, local player only; `LevelUpAnimation_t` ui/GameUI.hpp:382, drawn GameUI.cpp:31323), HP/MP by `ClassBaseGrowths`, then **`ATTR` + `LVLI` packets to the client** (entity.cpp:~4640) and `serverUpdatePlayerLVL` (net.cpp:1292). There is no choice UI.
- Persistence: `Stat::MISC_FLAGS[32]` is serialised for every player (scores.cpp:5785 write, 6585 read, `c < p.MISC_FLAGS.size()` bound, so shorter arrays load as zero) and every follower. `clearStats` zeroes all but slot 4 (stat.cpp:455), so a new character starts with no feats. Slots in use: 0-29 (stat.hpp:248-271 plus 12-20 aliases); **30 and 31 were free** before this design (grep for `MISC_FLAGS[30]`/`[31]` found nothing). Save-level extras exist as `additional_data` (scores.hpp:777; written scores.cpp:5632 `wr_route`, read 6424) but that is per save, not per player.
- Net: `ENSF` (net.cpp:771 sender, 5134 receiver) pushes one `MISC_FLAGS[idx]` to clients by entity uid; `ASSU` (interface.cpp:32914, net.cpp:9363) pushes a flag by **player index** (works without an entity; best template). Server-to-client spell grant: `ASPL` (net.cpp:5259, `addSpell`, spell id one byte). Client-to-server pattern with player byte: `ALLY` (net.cpp:9063), `CLVL`/`CSKL` exist at 9004/9013 (not read). Packet tables: `clientPacketHandlers` net.cpp:2644, `serverPacketHandlers` 6947, keyed by four chars.
- Stat hooks: `statGetSTR/DEX/CON/INT/PER/CHR` (entity.cpp:8869, 9120, 9489, 9716, 9876, 10087), `AC(Stat*)` 17773, `Entity::getMagicResistance` 29566, `Stat::getModifiedProficiency` (stat.cpp:66, the equipment bonus is capped by `Stat::maxEquipmentBonusToSkill`, so add feats outside the cap), `getHealringFromEffects` 27982, `getManaringFromEffects` 27747, `getHungerTickRate` 3702, and `WR::gearBlocksEffect` (wicked.cpp:1343, but see F1: it only guards `setEffect`).

### Design
- **Storage**: player `MISC_FLAGS[30]` (`STAT_FLAG_WR_FEATS`) = feat bitmask (32 feats max). Player `[31]` is reputation (reputation spec), not used here. **Pending picks are not stored**: they are computed as `LVL/4 - popcount(featmask)`. A feat is chosen at LVL 4, 8, 12, ... (every 4 levels). Pick count owed = `LVL/4 - popcount(mask)`; compute it at pick time so an old save at level 13 simply offers 3 picks when it first loads. Fallback if the owner prefers the name-based key: `additional_data` entries `"wr_feats_p<N>"`, same pattern as `wr_route`; MISC_FLAGS is better because it is per player and already net-synced. Risk: upstream could claim slots 30/31 later (v5.0.2 stops at 29); name the constants `STAT_FLAG_WR_*`.
- **Offer**: at the level-up site, after the stat block, if `LVL % 4 == 0` recompute pending and call `WR::offerFeats(player)`: server picks 3 unpicked feats (`local_rng`), remembers them, sends `WRFO` to the owner.
- **Choose**: client sends `WRFC {player, option 0-2}`; server validates (computed pending > 0, option valid), sets the bit, applies one-shots, calls `WR::syncFeats(player)`. Handlers are added to both packet tables.
- **Sync**: `WRFT {player, mask}` to all clients (modelled on `ASSU`); writes only `stats[p]->MISC_FLAGS[30]` (never slot 31, which `WRRP` owns); clients compute pending from their own LVL. Send after each pick, on join, and 2 s after every level load (`livingWorldTick`, same place `levelSeenAt` is set, wicked.cpp:1916), because level changes rebuild entities.
- **UI** (ordered by effort): (a) MVP: three `messagePlayer` lines plus `/feat 1|2|3` ConsoleCommand (pattern wicked.cpp:43), no controller path, keyboard only; (b) Deck-friendly: a `Frame`-based 3-card picker shown from the level-up banner (`levelUpAnimation`, GameUI.cpp:31323), as a new `Player::GUI_t::MODULE_FEATS` (enum player.hpp:774-796), modelled on how `MODULE_ASSISTSHRINE` is built (interface.hpp:805). The follower radial menu (`FollowerRadialMenu`, interface.hpp:1610) is tied to `followerToCommand`: not reusable cheaply. I did not find a generic in-game prompt widget (**unverified**; `binaryPrompt`-style helpers are menu-only).

### The 12 feats
One-shots mutate saved stats once at pick time (no hook); the rest are derived from the mask (hook).
1. **Tough**: MAXHP +10 (one-shot, `modHP` too).
2. **Arcane Reservoir**: MAXMP +10 (one-shot).
3. **Power Training**: STR +1, CON +1 (one-shot, send `ATTR` as entity.cpp:~4640 does).
4. **Quickness**: DEX +1, PER +1 (one-shot).
5. **Scholar**: INT +1, CHR +1 (one-shot).
6. **Stalwart**: AC +2 (hook `AC()`, entity.cpp:17773).
7. **Weapon Master**: +10 to PRO_SWORD, AXE, MACE, POLEARM, RANGED (hook `getModifiedProficiency` after the equipment cap).
8. **Spellwise**: +10 to sorcery, mysticism and thaumaturgy (same hook).
9. **Warded**: magic resistance +1 (`getMagicResistance`, entity.cpp:29566).
10. **Durable**: HP regen ring +1 (`getHealringFromEffects`, 27982).
11. **Frugal**: hunger tick x1.25 slower (`getHungerTickRate`, 3702).
12. **Camper**: +1 short rest per floor and -10 points on the rest interruption roll (feature 2).
Stretch: **Iron Will** (blocks `EFF_FEAR`/`EFF_CONFUSED`, via `WR::gearBlocksEffect`, subject to F1), **Inspiring Leader** (+15 leadership via the proficiency hook). An "extra hotbar ability" feat can send `ASPL` with one existing spell id (needs `addSpell` on the owning client; the 0.3.0 hotbar slot assignment is automatic in `initClass`, not at runtime: unverified for runtime grants).

### Effort, risks
- Effort: storage + sync + picker MVP 1 day; hooks 1 day; Frame UI 2-3 days.
- Risks: derived feats must read the mask on the **client too** (client computes its own character sheet): the `WRFT` sync covers it. Stat hook performance is trivial (a bit test). `MISC_FLAGS` is `Sint32`: use bits 0-30 or cast to `Uint32` (net writes `SDLNet_Write32`, net.cpp:791). Multiple `LVL` gains in one tick can queue picks: use the pending count, offer one at a time. Recruits' feats are server-only.

## 4. New classes

### What the mod did for ids 26-29 (the exact registration list)
Verified sites, in the order a new class touches them:
1. `game.hpp:101` `NUMCLASSES` (30; was 26). Hard cap: `kEventClassesMax = 40` (mod_tools.hpp:4378) sizes compendium event ids, so **max 40 classes** without raising it. The class byte on the wire is 8 bits (net.cpp:1635/1659, MainMenu.cpp:12171) and a 32-bit int elsewhere (MainMenu.cpp:11365): fine.
2. `game.hpp:~137-168` `enum PlayerClasses` (append only: saves store the number, `char_class` in `SaveGameInfo::Player`), `game.hpp:~170-199` `playerClassInternalNames` (the JSON key, `"class_<name>"`), `game.hpp:206` `isWickedRenditionClass` (range `SHARPSHOOTER..LUNATIC`: **extend**), `game.hpp:208` `wrClassName` (add cases; used by `playerClassLangEntry`, entity.cpp:28966, and `playerClassNameCapitalized`, MainMenu.cpp:16651). No lang entries.
3. `charclass.cpp`: `initClassStats` branch (after LUNATIC at 684), the kit in `initClass` (a branch after LUNATIC, 4880; pattern: `initClassStats`, return early for non-owned remote players, `newItem` + `itemPickup` + `useItem`, `hotbar[n]`), class spells in the `addSpell` block (~5058-5200). **The starting-headwear assert at charclass.cpp:5206 is skipped for `isWickedRenditionClass`** (so the range fix is mandatory).
4. `entity.cpp:70-134` `ClassBaseGrowths::classBaseGrowths` (HP/MP per level; `getClassBaseGrowths` falls back to the default row if the index is too high, silently) and **`monster.hpp:729` `classStatGrowth`, indexed unchecked at entity.cpp:27350: a missing row is out-of-bounds, add it**.
5. UI: `MainMenu.hpp:~330-411` `classes` map entry (DLC tier `DLC::Base`, three icon filenames; `assert(find != classes.end())` at MainMenu.cpp:17088), `MainMenu.hpp:414` `classes_in_order`, class description JSON `data/class_descriptions.json` read at MainMenu.cpp:13204 (fields `id`, `stats` x6 ratings, `survival_complexity`, `line_spacing`, `desc` lines; see `patches/json_deltas.json`), class hotbar JSON `data/class_hotbars.json` (`classic` + `modern` layouts, mod_tools.cpp:9915-9935, arrays `ClassHotbars[NUMCLASSES]` 9620), icons (`patches/derived.json` recolours at install via tools/pngtint.py). The grid is 4 columns, scrolls, height computed from `num_classes` (MainMenu.cpp:16934) and nav wraps by `num_classes` (17132-17154): no limit at 32-34 classes. Colour: `i < CLASS_CONJURER || isWickedRenditionClass(i)` (MainMenu.cpp:16706, 16912).
6. Unlock gating: `menu.cpp:616` and `scores.cpp:7121` return OK for WR classes (any race, no DLC, no achievement); `menu.cpp:522-556` and `scores.cpp:7045-7069` are the DLC switches for ids 13-25.
7. Scores: `usedClass[NUMCLASSES]` (scores.cpp:62) grows automatically; JSON scores read/write loop `NUMCLASSES` (924-930, 1592-1600); the **legacy binary format is deliberately frozen at `CLASS_PALADIN`** (write 1022, read 2014) and needs no change; `usedClass[client_classes[clientnum]] = true` at menu.cpp:9490; the "spice of life" loops stop at `CLASS_MONK`/`CLASS_PALADIN` (9492, 9511) so WR classes do not count.
8. Auto (no edit): `mod_tools.cpp:16466/16476` event ids loop `NUMCLASSES`; `scoreConstructor`/`loadGame` store `char_class`.
9. Cosmetic leftovers: console `/class` clamps to `CLASS_MONK` (consolecommand.cpp:4603); DLC colour ranges in GameUI.cpp:21565-21569, 31624-31628, interface.cpp:35510-35548 (only text colour).
Effort per class: about 0.5-1 day code + data, plus art (3 icon PNGs; recolour existing ones as the mod did).

### Paladin and Bard already exist
`CLASS_BARD` 21 (gnome unlock, menu.cpp:679) and `CLASS_PALADIN` 25 (salamander unlock, 707), DLC pack 3, with full kits (charclass.cpp:2988, 3385; spells `SPELL_ALTER_INSTRUMENT` / `SPELL_DIVINE_ZEAL` at ~5170-5194). Recommendation: **ungate them** like the WR classes: extend the `<= CLASS_MONK || isWickedRenditionClass(...)` conditions at menu.cpp:616 and scores.cpp:7121 to include 21 and 25, and skip the DLC-3 and DLC switches (menu.cpp:540-552, scores.cpp:7065-7069) for them. Owner decision: this hands DLC classes to non-owners; `WR::steamDlcUnlock` (wicked.cpp:134) already unlocks packs the player owns. If the owner prefers **distinct** WR variants, add "Crusader" (paladin, STR/CON, claymore, chain) and "Skald" (bard) as ids 32-33 with the same recipe; I do not recommend it.

### Proposed new classes
Ids 30 `class_druid` and 31 `class_warlock` (append; `NUMCLASSES` 32). Stats follow the mod's `±1` / `±2` style (charclass.cpp:637-700).

**Druid** (nature healer, melee-capable caster)
- Stats: PER +1, INT +1, CON +1, STR -1, DEX -1. MAXHP +0, MAXMP +10. Growth row `{3, 4, 3, 4}`; `classStatGrowth` `{3, 3, 5, 4, 5, 2}`.
- Skills: PRO_POLEARM 35 (quarterstaff, as Prophet's spear uses it, charclass.cpp:658), PRO_MYSTICISM 40, PRO_THAUMATURGY 30, PRO_ALCHEMY 30, PRO_STEALTH 15, PRO_APPRAISAL 10.
- Kit: `QUARTERSTAFF`, `LEATHER_BREASTPIECE`, `HAT_HOOD`, `WOODEN_SHIELD`; spellbooks `SPELLBOOK_HEALING`, `SPELLBOOK_TROLLS_BLOOD`, `SPELLBOOK_SPRAY_WEB`, `SPELLBOOK_POISON`; hotbar food (pears/cabbage as Prophet, charclass.cpp:~3760). Optional racial spells `SPELL_THORNS`, `SPELL_SHRUB` through `addSpell` (granted to Dryads at charclass.cpp:5088-5092; **whether they are castable by a non-Dryad is unverified**: act_HandMagic.cpp:1157-1208 checks the spell list, not the race). Shapeshifting (`SPELL_RAT_FORM`..., Shaman) is not copied: Shaman's hotbar hiding logic (charclass.cpp:5190-5215) is class-specific.
- Role: melee-light healer; pairs with the Cleric recruit.

**Warlock** (pact caster, "short rest" MP)
- Stats: INT +1, CHR +1, CON -1, STR -1. MAXHP -5, MAXMP +15. Growth row `{2, 5, 2, 4}`; `classStatGrowth` `{2, 3, 2, 7, 4, 6}`.
- Skills: PRO_SORCERY 40, PRO_MYSTICISM 25, PRO_THAUMATURGY 15, PRO_STEALTH 15, PRO_APPRAISAL 15, PRO_MACE 10.
- Kit: `SACRIFICIAL_DAGGER` (as Prophet), `ELEMENTALIST_HAT`, `CLOAK_PROTECTION`, **`MANA_GLOVES`** (WR item, +1 mana regen, entity.cpp:27823), spellbooks `SPELLBOOK_FORCEBOLT`, `SPELLBOOK_DRAIN_SOUL`, `SPELLBOOK_CURSE_FLESH`, `SPELLBOOK_STEAL_WEAPON`. Spells via items, not `addSpell`.
- Pact flavour (needs feature 2): Warlock's own MP regen is halved via a custom ring term in `getManaringFromEffects` (entity.cpp:27747) while a long rest restores it fully: it is "a short-rest caster". The halving is a design proposal; effects on balance not tested.

Alternative if art is a bottleneck: ship Druid and Warlock as data-only variants of existing icons (recoloured Shaman and Accursed).

### Multiplayer and saves for classes
Class id is chosen in the lobby and sent in the player packet (MainMenu.cpp:11365, 12832); kits are built on each client for its own player and equipment replicated by the usual `EQUI`/`ARMR` packets. A mixed lobby of builds with different `NUMCLASSES` is incompatible (the id would be out of range on the old build, `std::min(..., NUMCLASSES-1)` at menu.cpp:11808 clamps silently): require the same build, as the map-hash does for rooms (maps.cpp:1090). Old saves keep numbers 0-29. Old scores load (JSON loop `if (c >= NUMCLASSES) break`).

## 5. Build order for Deck
1. Fix F2/F3/F6 (living-world state).
2. Kit tag + class-weighted recruit leveling + book-casting mage (section 1), then the cleric tick.
3. `STAT_FLAG_WR_FEATS/KIT`, feats storage, sync and the `/feat` MVP (section 3); then the hooks.
4. Beds as rest points + state machine + interruption roll (section 2); then co-op consent.
5. Paladin/Bard ungate; then Druid and Warlock (section 4).
6. Frame-based feat picker, bedroll item, art.

## 6. Not verified
No code was built or run. Specifically: whether non-Dryads can cast Thorns/Shrub; whether monsters read proficiency in melee damage; `STAT_FLAG_SNEAK` effect on monsters; whether a recruit re-equips a melee weapon when its staff breaks; the body of `getBonusAttackOnTarget` (damage hook site only); the follower cap and leadership gate inside `makeFollower`; `CLVL`/`CSKL` packet semantics; whether `monsterCurve` returns something safe on boss/secret floors; a runtime hotbar slot for an `ASPL`-granted spell; the legacy menu at menu.cpp:2525 (`entriesToDisplay`) appears dead but I did not confirm.
