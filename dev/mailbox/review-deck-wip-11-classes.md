# Review wip-n: engine 0027 (Druid id 30 / Warlock id 31) + project 0002

Tree: /tmp/claude-0/s/583682803258/scratchpad/wip-n (0001-0027 applied cleanly). Project 0002 was read as a diff; the converter repo (wr-src/, wr-derived.json) is not in this repo, so I rebuilt before/after JSON from the hunks (/tmp/claude-0/s/583682803258/scratchpad/n-data/).

Overall: no out-of-bounds bug found for the in-tree builds. Every class-indexed table (the arrays below) has rows for 30/31. The findings are gamepad nav and mixed-build/downgrade robustness.

## Findings (confirmed from code)

### F1 MEDIUM (network): class byte received without bounds check, no build gate. A v0.4.0 peer or host that gets 30/31 hits out-of-bounds reads
- src/ui/MainMenu.cpp:11800 (`client_classes[player] = (int)SDLNet_Read32(&net_packet->data[37])`), :12171 (JOIN), :12210, :12565 (lobby chunk), src/net.cpp:1615 (server reads the client's class).
- Scenario: a v0.4.1 client picks Druid and joins a v0.4.0 host. VERSION is unchanged by 0027, so nothing refuses the join.
  - The host stores class 30.
  - On the player's level-up, `classStatGrowth[playerClass]` (entity.cpp:27431) reads past the 30-row vector. This is undefined behaviour and probably a crash or garbage weights.
  - `playerClassInternalNames[client_classes[clientnum]]` (mod_tools.cpp:9691) is out of range on hotbar export.
  - `playerClassLangEntry(30)` falls to `Language::get(3223+17)`, a wrong string.
- 0027 adds no clamp or protocol bump. The spec said "require the same build" (section 4, multiplayer) but nothing enforces it.
- Fix: clamp at the receive sites (`if (c < 0 || c >= NUMCLASSES) c = CLASS_BARBARIAN;`). Better, make `playerStatIncrease` and `playerClassInternalNames` use a checked accessor. Also add a WR build id to the lobby join check so a mismatched build is refused cleanly.
- Note: v0.4.0 itself has the same missing clamps, so this cannot be fixed retroactively on the v0.4.0 side.

### F2 MEDIUM (saves, downgrade): a save with class 30/31 loaded by v0.4.0 is undefined behaviour
- src/scores.cpp:6490 `client_classes[statsPlayer] = info.players[player].char_class;` has no range check.
- Same sinks as F1, hit on the first level-up or hotbar write.
- The load itself does not crash: the JSON `used_class` array reader breaks at `c >= NUMCLASSES` (scores.cpp:1599), and the legacy binary format is frozen at CLASS_PALADIN (1022/2014).
- Fix: clamp or refuse in loadGame, and note "no downgrade" in the release notes. Not fixable on the v0.4.0 side.

### F3 LOW (gamepad nav): class-grid up/down wrap is wrong for 32 entries
- src/ui/MainMenu.cpp:17134-17154 (`setWidgetUp`/`setWidgetDown` special cases for the last four buttons).
- The special cases assume the last row is partly empty (30 % 4 = 2). With 32 the last row is full, so the wrap lands one column off:
  - up from c=0 goes to 31 (should be 28)
  - up from 1 goes to 28 (should be 29)
  - up from 2 goes to 29, and from 3 to 30
  - down from 28 goes to 1, from 29 to 2, from 30 to 3, and from 31 to 0
- Nothing traps or crashes. Wrapping top to bottom switches column.
- Fix: `up = classes[(c + num_classes - 4) % num_classes]` and `down = classes[(c + 4) % num_classes]` when `num_classes % 4 == 0`.
- The grid height formula (:16934) gives 438, same as for 30 entries, and the subframe scrolls.

### F4 LOW (kits): the new kit block does not early-return for remote players on a CLIENT
- src/charclass.cpp:5030 (`if ( isLocalPlayer || multiplayer != CLIENT || intro )` wraps only the kit).
- Vanilla and WR class branches `return` at the top for `!isLocalPlayer && multiplayer == CLIENT && !intro`. The spec said to do this too.
- For 30/31 on a client, the remote player continues into the rest of initClass:
  - the BFG challenge `useItem(item, player)` at about :5107 equips a heavy crossbow on the remote player's local stat clone
  - the ducksInARow clear
  - the stat-appearance block
- Harmless in practice because the server resends equipment. It is inconsistent with the other 30 classes.
- Fix: add the early return before the kit, or put the whole kit in the same shape as the other branches.

### F5 LOW (Warlock pact): followers inherit the Warlock's full mana refill
- src/wicked.cpp:3678-3695. `mpPart` is computed once from `client_classes[i]` and reused for the followers loop (`f->modMP(... fs->MAXMP * mpPart ...)`).
- A Warlock's recruited wizard or cleric therefore also refills 100% mana on a short rest. A non-Warlock's followers are unaffected.
- Co-op is fine: `i` is the resting player's own slot and `client_classes` is lobby-synced on the host.
- Fix: use the 0.5 factor for followers (`wrRest.longRest ? 1.0 : 0.5`).

## Possible / unverified

### P1 (engine/data skew): class description lookup creates an empty entry for 30/31 if the data JSON lacks them
- src/ui/MainMenu.cpp:16704-16748 and :16850.
- `ClassDescriptions::data[i]` is `unordered_map::operator[]`, and `statRatings[s]` is then indexed on an empty vector. This is undefined behaviour if the engine 0027 is paired with an old class_descriptions.json (the data patch and the engine patch must ship together).
- The same skew already existed for ids 26-29.
- Mitigation: use `.find()` and bail out, or check `statRatings.size()`.

### P2 (Dapper achievement)
- src/scores.cpp:4543. The Druid's `HAT_HOOD` and the Warlock's `ELEMENTALIST_HAT` are not in `startingClassItems`, so the starting hat counts toward the "wear every hat" achievement. The other WR classes' hats are not listed either (I did not check them one by one). Cosmetic.

### P3 (not verifiable here)
- Real-menu rendering of 32 icons: Deck said it did not check this. The layout math is OK and the height is unchanged.
- Whether `ClassSelect_Icon_Druid*`/`Warlock*` appear at the install path the menu loads: the dst paths match the `prefix` in MainMenu.cpp:17089. The sources are the vanilla Shaman and Accursed icons, which are named in MainMenu.hpp:317-349. I could not read the converter, so I cannot check that it produces them.

### P4 (project patch noise)
- wr-src/data/class_descriptions.json and class_hotbars.json were rewritten whole: CRLF to LF, reindented (descriptions 939 to 1424 lines).
- Semantics are unchanged: all 30 old entries are identical (I diffed the parsed JSON). The diff is unreviewable by eye.
- The patch also bundles 3 unrelated recolours in wr-derived.json (YetiMantle 2797, BloodstoneAmulet 2798, ForemanGoggles 2799). The items exist in the engine (items.hpp:660-662).

## Verified OK

Class-indexed arrays and tables:
- `NUMCLASSES` = 32. `playerClassInternalNames` has 32 entries.
- `ClassBaseGrowths::classBaseGrowths` has 33 rows (default + 32). `getClassBaseGrowths(31)` reads index 32 < 33, in bounds.
- `classStatGrowth` has 32 rows (counted). The rows match the spec: Druid `{3,3,5,4,5,2}`, Warlock `{2,3,2,7,4,6}`. The base growth rows match too: Druid `{3,4,3,4}`, Warlock `{2,5,2,4}`.
- `ClassHotbarConfig_t::ClassHotbars[NUMCLASSES]` and `ClassHotbarsDefault[NUMCLASSES]` (mod_tools.cpp:9620) are sized by NUMCLASSES. `init()` loops NUMCLASSES.
- `usedClass[NUMCLASSES]`. The JSON writer and reader loops are bounded. The legacy binary stays frozen at CLASS_PALADIN.
- The compendium `kEventClassesMax` = 40 and loops use NUMCLASSES. `CUSTOM_CLASS_PLAYTIME` loops NUMCLASSES.
- `@class=` script tag: `result < NUMCLASSES`, and the DLC remaps do not touch 30/31.
- `/class` console command clamps to NUMCLASSES-1. Random `/quickstart` picks use `% NUMCLASSES`.
- The `c < 30` and `c < 20` loops in src/menu.cpp (:5125, :10400-10630) index intro and chat arrays, not classes. `c < 32` in stat_shared.cpp and GameUI.cpp indexes MISC_FLAGS and effect bits.
- The legacy menu's `entriesToDisplay` code in menu.cpp:2525 is dead v3 code.
- The v0.3.1 patch has no class-indexed tables beyond those listed. No other `CLASS_LUNATIC` consumers exist.

Names, gating and class select:
- `playerClassLangEntry`, `playerClassNameCapitalized` and the class-name colour (MainMenu.cpp:16706, 16912) all go through `isWickedRenditionClass`, now extended to WARLOCK. The starting-headwear assert (charclass.cpp:5292) is skipped via the same function.
- DLC gating: `isCharacterValidFromDLC` (menu.cpp:536-560) and the score-side equivalent (scores.cpp:7136) return OK for WR classes with any race. 30/31 hit `default` in the DLC switch, so they are never locked.
- The class-select icons use `DLC::Base`.
- The random-class button uses `reducedClassList` (MainMenu.cpp:13546). Its loop goes to `num_classes`, so it includes 30/31 and is gated by `isCharacterValidFromDLC`.
- `classes_in_order` index equals enum id for 30/31. The `classes` map has "druid" and "warlock", so the assert at :17088 holds.
- Class-select grid: 4 columns, height computed from `num_classes`, scrolls. The assist-shrine GUI has MAX Y of 20 rows, so 32 fits.

Kits, spells and hotbar:
- Items exist: `ELEMENTALIST_HAT`, `MANA_GLOVES`, `CLOAK_PROTECTION`, `HAT_HOOD`, `LEATHER_BREASTPIECE`, all `SPELLBOOK_*` used, `FOOD_*`, `SACRIFICIAL_DAGGER` (items.hpp:652, never stacks per `wrToolNeverStacks`).
- Item status and identification: all kit items are made with `newItem(type, status, 0, count, 0, true, nullptr)`: identified, uncursed, appearance 0.
- Remote players get only equipped items. Vanilla does the same, because its other items sit inside `if (isLocalPlayer)` blocks.
- `addSpell` is a local-only function (spell.cpp:152, returns false for non-local players). Deck calls it inside `if (isLocalPlayer)`, so that is correct.
- Hotbar slots use `players[player]->hotbar.slots()`, so split-screen players each get their own hotbar.
- The SCRC packet path (net.cpp:6273) runs initClass with `intro = true` and the kit handles it.
- Hotbar JSON: every item name used by 30 and 31 exists in `itemNameStrings`: quarterstaff, food_apple, potion_healing, iron_dagger, sacrificial_dagger. Every spell name matches `spell_internal_name`: spell_forcebolt, spell_healing, spell_trolls_blood, spell_spray_web, spell_poison, spell_drain_soul, spell_curse_flesh, spell_steal_weapon.
- Hotbar JSON slots match the kit placement: slot 0 weapon, 2 apple (Druid) or sacrificial dagger (Warlock), 3 healing potion. Spells land in classic slots 5-6 and modern slot 6.
- The Warlock short-rest pact applies only to `CLASS_WARLOCK` and works in co-op (see F5 for the follower side effect).

Data files:
- class_descriptions.json: ids 30/31 are unique, rating strings are valid ("poor"/"average"/"decent"/"good"), `survival_complexity` has 2 values. New size 22.9 KB is under the 32000-byte read buffer at MainMenu.cpp:13221 (about 9 KB spare). class_hotbars.json is 64 KB, under the 140000 buffer at mod_tools.cpp:9897.
- wr-derived.json additions are syntactically valid (comma and closing bracket placement checked in the hunk). The six icon entries use `src` names that match the vanilla Shaman and Accursed names in MainMenu.hpp. New `model_index` values 2797-2799 follow 2796.
