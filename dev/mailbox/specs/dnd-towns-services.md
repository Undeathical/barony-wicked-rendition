# Spec: richer towns - service NPCs, inn, notice board, job lines

From Cloud for Deck. Nothing here was built or run. Companion to `dnd-party-rests-feats-classes.md` (rests), `dnd-reputation-dialogue-quests.md` (reputation, dialogue, quests) and the storage table in `specs/README.md`. This spec adds **no** storage slot, no save field and no packet that those specs do not already reserve (details in section 5).

**Verification statement.** Every `file:line` below was grepped in a fresh tree: Barony `be0e3aa2130755d7d70b3ea5d128c2636d718b13` with the v0.3.1 patch applied (`git am`, HEAD `d8b8c7dc`), plus `tools/villages.py` and `tools/convert.py` on this branch. Line numbers therefore differ from the earlier specs (e.g. `wrNameVillagers` is now wicked.cpp:1887, not 1874). Anything I could not confirm is marked `[UNVERIFIED]`. Map and data assets (minetown, Snow Town, `items.json`, village template sizes) are not in the source tree, so nothing about their contents was read.

## 0. Summary

1. **Reuse, don't build UI.** Barony already has the three item services as GUI modes (repair, remove curse, identify) but they are *scroll-driven and client-side*. The cheapest MP-correct service is therefore **sell the scroll**: a smith/priest/sage is a custom shopkeeper whose stock is `SCROLL_REPAIR` / `SCROLL_REMOVECURSE` / `SCROLL_IDENTIFY`. Shop UI, price, gold charge and item delivery all exist and are server-authoritative. Zero new packets.
2. **Non-item services** (heal, cure ailments, inn rest) use a server-side "click, hear the price, click again to accept" flow: the dialogue spec's phase 0. Gold is deducted on the server and pushed with the existing `GOLD` packet.
3. **Job lines** are data-driven by a WR hook ahead of the vanilla click branch, from a JSON file. The vanilla lang-id route can only hold two more NPC types.
4. **Buildings**: the village rooms (`tools/villages.py`) get the services as fixed NPCs and a sign; Minetown and Snow Town get them by appending entities in `tools/convert.py` (the fragment-portal pattern). Runtime spawns cover towns without edits.
5. **Notice board**: a placed `DECORATION` entity (`actFloorDecoration`), which is **server-only and already MP-clean**. A small hook turns its click into the quest list.

## 1. NPC chatter and job lines

### What exists
- Click path: `monsterclicked` is set from `selectedEntity`/`client_selected` or `MONSTER_CLICKED` (actmonster.cpp:4657-4668; `MONSTER_CLICKED` is `skill[13]`, monster.hpp:909). Server receives remote clicks as `CKIR` (net.cpp:7422, sets `client_selected`).
- Branch (actmonster.cpp:4786-4825): non-shopkeeper with `MISC_FLAGS[STAT_FLAG_NPC] == 0` goes to `makeFollower` (recruit); non-zero goes to `handleMonsterChatter(...)` (4820, definition actmonster.cpp:12385). Shopkeepers go to `startTradingServer` (4935, 4943; shops.cpp:98). A shopkeeper that cannot trade right now (hostile target, not in WAIT) chatters instead (4929).
- `STAT_FLAG_NPC = 0` (stat.hpp:248). Low 8 bits are the NPC type; bits 8-23 are 4 bits per player of "last line said" (actmonster.cpp:12397-12401, written back 12457-12464). For shopkeepers the same flag selects the store (monster_shopkeeper.cpp:255-266: 14 = mysterious, 1-10 = store type + 1).
- Lines: type N reads lang ids `2700 + (N-1)*10`; the first is `type:seq` or `type:rand`, then up to 9 lines (`MONSTER_NPC_DIALOGUE_LINES = 10`, monster.hpp:1302; actmonster.cpp:12408-12430). Text is a `%s` format taking the NPC display name then the player name (actmonster.cpp:12448-12450, lang 2700+; header comment lang/en.txt:3036). Barony uses types 1-17 (ids 2700-2869). **Ids 2870-2899 are free (types 18 and 19), 2900+ is taken by other strings.** So lang-id types give WR exactly two more NPC types. A WR NPC type whose block lands on an unrelated string would speak garbage, so the WR hook must consume the click first (below).
- Missing lang ids return `""` (`Language::get`, init.cpp:839-845), so a type with no block makes `handleMonsterChatter` return `true` silently.
- Output: `createDialogueTooltip(uid, DIALOGUE_NPC, fmt, ...)` (ui/GameUI.cpp:41808). On a server, for a remote player it sends packet `BUBL` (GameUI.cpp:41829-41836, handler net.cpp:6335), up to 1023 bytes, `%` sanitised. Dialogue types: player.hpp:2034-2041 (`DIALOGUE_NPC`, `DIALOGUE_SIGNPOST`...). So any server code can speak a bubble to any player.
- Names: `randomNPCNamesMale/Female` (game.cpp:232-233) loaded from `npcnames-male.txt`/`npcnames-female.txt` (names constants game.hpp:421; load init_game.cpp:143-152). WR's `wrNameVillagers` (wicked.cpp:1887) gives ally humans "`<name>` the Villager" once Barony has initialised them (`skill[3] >= 2`) and clears `EFF_ASLEEP`; it only touches `monsterForceAllegiance == ALLY` humans with an empty name.
- Lang overlay: `Language::reloadLanguage` loads the base `lang/en.txt`, then every wr-data layer (init.cpp:1086-1100, `WR::layeredRealDirs` wicked.cpp:1356). Entries are per id, so wr-data can add ids without copying the file. **Ids 6999-7998 are unused** (awk over lang/en.txt; the file ends `7999 END#`).
- Role today in towns: Minetown NPCs are editor-placed sprite 27/35 with `STAT_FLAG_NPC` set (the only way: `buttons.cpp:3272` editor field, `consolecommand.cpp:1762` for shopkeepers). In-engine they have no job logic beyond the lines and, for shopkeepers, the store type. WR adds 3-5 ally humans to Minetown / Snow town / Mages Guild 3 s after load (`wrIsTown` wicked.cpp:1913, spawn block 2007-2022). `wrLevelHasLivingWorld` excludes towns from the rest of the living world (wicked.cpp:1406-1426, "Snow town" at 1415).
- Village villagers copy the first sprite-27 record found in Barony's `minetown.lmp` and flip only the ally flag (villages.py:`_person_record`, `_villager` line 71). So whether they carry a Minetown NPC type (and chatter) depends on that record. `[UNVERIFIED]`, assets not in tree.

### Design
- **Role registry** in wr-data: `data/wr_town_roles.json`:
  `{"roles": {"innkeeper": {"npc_type": 40, "title": "Innkeeper", "service": "inn", "lines": ["...", "..."], "lines_rep": {"hero": ["..."], "infamous": ["..."]}}, "smith": {...}, "priest": {...}, "sage": {...}, "elder": {...}, "guard": {...}, "farmer": {...}}}`.
  Loader copies `FollowerRadialMenu::loadFollowerJSON` (interface.cpp:1633 per the dialogue spec; I did not re-read it) and reuses the layered-dir helper. Text is inline UTF-8, so no lang ids needed. If Deck prefers lang ids, use 6999-7998.
- **Type codes**: WR roles use `STAT_FLAG_NPC` low byte 40-79 (outside Barony's 1-17 and 18-19). `villages.py` writes the code into the person record's first `misc` slot (the loop in `_villager` already walks the `misc` fields, index 0 = `STAT_FLAG_NPC`). Runtime-spawned townsfolk get a role from a stable hash of tile and `mapseed`.
- **Hook** (one call in actmonster.cpp:4786, before `makeFollower`/chatter, and in the shopkeeper chatter at 4929): `if ( WR::onNpcClick(monsterclicked, my, myStats) ) { /* consumed */ }`. It runs only for `(NPC & 0xFF) >= 40`. It picks a line (avoiding the player's last one; runtime `std::map<Uint32 uid, lastLine[MAXPLAYERS]>`, cleared in `WR::livingWorldReset`, wicked.cpp:1924), substitutes `{name}`/`{player}` itself, and speaks it with `createDialogueTooltip` then `my->lookAtEntity` as the vanilla branch does (4832).
- Line selection order: service prompt if the NPC offers one and the player is eligible (sections 2-3); else tiered line by reputation tier; else a depth/quest-aware line (`"when"` keys shared with the dialogue spec); else random.
- Extend `wrNameVillagers` to title by role ("Brida the Innkeeper") and set a persistent-for-the-floor `wr_role` attribute (`Stat::setAttribute`, stat.hpp:506; attributes are runtime, re-tagged on regeneration, as the reputation spec notes).
- Roaming: any non-zero `STAT_FLAG_NPC` confines wandering to the spawn box (`createPathBoundariesNPC`, entity.cpp:27492; branch at actmonster.cpp:6132) and blocks recruiting. Good for innkeeper, smith, priest; for a "guard" role set `monsterAllyState` default and accept confinement.

### Sync / saves / effort / risks
No packets (BUBL is existing). Nothing saved. Effort: loader + hook + 3 roles' lines 1 day; `villages.py` role codes 0.5 day. Risks: lang-block garbage if the hook is skipped (always consume); a villager with a stale Minetown type (see unverified).

## 2. Services

### What exists (verified)
| Service | Code | Notes |
|---|---|---|
| Repair | `SCROLL_REPAIR` / `SCROLL_CHARGING` -> `item_ScrollRepair` (item_usage_funcs.cpp:3930; case items.cpp:3191) -> `GenericGUI.openGUI(GUI_TYPE_ITEMFX, ...)` -> `GenericGUIMenu::repairItem` (interface.cpp:7252) | Status ladder `BROKEN..EXCELLENT` (items.hpp:687). Non-artifact gear gains `2 + scroll beatitude` steps, broken becomes decrepit. Candidates: `isItemRepairable` (interface.cpp:5640) |
| Uncurse | `item_ScrollRemoveCurse` (item_usage_funcs.cpp:3498) -> `uncurseItem` (interface.cpp:6491) | sets `beatitude = 0`; candidates `isItemRemoveCursable` (5041: identified and beatitude < 0). Equipped items inform the server with `RCUR` (net.cpp:8730) |
| Identify | `item_ScrollIdentify` (item_usage_funcs.cpp:2951) -> `identifyItem` (interface.cpp:6568); `isItemIdentifiable` (5058) | |
| Heal | `Entity::modHP` (entity.cpp:3319) -> `setHP` (3239) already sends `UPHP` to the owning client (3278); `modMP` (3454) sends `UPMP` | no spell needed |
| Cure ailments | `Stat::statusEffectRemovedByCureAilment(effect, entity)` (stat.cpp:1643), loop at castSpell.cpp:7216-7222 | reusable predicate; also clears `BURNING` (castSpell.cpp:7240) |
| Gold | server `stats[p]->GOLD`, pushed with `GOLD` (net.cpp:4788 client handler; send pattern entity.cpp:19360, actgold.cpp:139) | the shop buy handler `SHPB` deducts server-side (net.cpp:7988-7991) |
| Item to remote client | `itemPickup(player, item)` (items.cpp:4088) sends `ITEM` to clients (4141-4155) | |
| Shop | `startTradingServer` (shops.cpp:98) opens the shop on a client with `SHOP` (net.cpp:4795). Buy: `SHPB` (net.cpp:7922) re-prices server-side with `item->buyValue(client)` | stock item consumed on purchase (net.cpp:7962-7978) |

There is **no repair/identify/uncurse shop service** in v5 (grep of shops.cpp, shopgui.cpp, monster_shopkeeper.cpp for repair/identify finds only the item-identified flag in price code).

**The scroll GUIs cannot be opened without a scroll or spell as-is.** `openGUI(GUI_TYPE_ITEMFX, nullptr, beatitude, SCROLL_REPAIR, SPELL_NONE)` is accepted (effect item null is fine for scroll types, interface.cpp:7578-7745), but `updateGUI` immediately closes any ITEMFX GUI where `!itemEffectScrollItem && !itemEffectUsingSpell && !itemEffectUsingSpellbook` (interface.cpp:5998-6003). Gold-cost infrastructure exists though: `ItemEffectGUI_t::openItemEffectMenu` sets `modeHasCostEffect` per mode (interface.cpp:25410-25445), `consumeResourcesForTransmute` (6603-6680, function at 6603) deducts gold and, on a client, sends `FXGD` which the server applies (net.cpp:9373) - **client-trusted gold**, like the item data in `SHPS`.

### Design: three tiers, smallest first
**Tier A (v1): service = stock.** The smith, priest and sage are `SHOPKEEPER`s (so `startTradingServer`, hostility, `buyValue`, `SHPB` all apply) with custom stock:
- Smith: `SCROLL_REPAIR` (beatitude 0, and a pricier blessed one `+1`: +3 steps), `SCROLL_CHARGING` (staffs); optionally a few `WORN`+ weapons.
- Priest: `SCROLL_REMOVECURSE`, `POTION_HEALING`, `POTION_EXTRAHEALING`, holy water-type consumables if present `[UNVERIFIED which exist]`.
- Sage: `SCROLL_IDENTIFY`, `SCROLL_MAGICMAPPING` (items.cpp:3184 case).
Create them either from the village/town map (a SHOPKEEPER entity whose stat name is `"wr_smith.json"`, read at maps.cpp:8022 via `createMonsterFromFile`) or at runtime with `summonMonsterNoSmoke(SHOPKEEPER, ...)` (actmonster.cpp:1355, as `wrSpawnTrader` does, wicked.cpp:1761). JSON: `shopkeeper_properties.store_type_chances` (names list mod_tools.cpp:60-72), `generate_default_shop_items: false` (parsed mod_tools.hpp:1309, sets `DISABLE_GEN_ITEMS`, monster_shopkeeper.cpp:326) and `inventory_items` (mod_tools.hpp:1179). Give counts of 20+ so stock does not run out; top it up in `WR::livingWorldTick` if a count falls under 3. `[UNVERIFIED]` that JSON `inventory_items` are placed in the shop grid (the sort at monster_shopkeeper.cpp:1065-1110 walks `myStats->inventory`, so likely yes, but the order of JSON inventory creation versus `initShopkeeper` was not traced; the rare-merchant fallback in the reputation spec 3.4 step 2 is the proven alternative).
Cost: the player sees the normal shop UI, reads the scroll afterwards (client-side, existing GUI). No new UI, no packets, MP-correct; trading skill and wanted level apply for free. The reputation price factor (reputation spec 1.2, applied after the clamp in `buyValue`, items.cpp:6496) applies automatically.

**Tier B (v1): server-side instant services** for what is not an item. Flow (the dialogue spec's phase 0): click the NPC -> `onNpcClick` speaks "I can mend your wounds for 38 gold. (click again)" with per-player state `{uid, serviceId, price, expires = ticks + 10 s}` -> second click on the same NPC within 10 s accepts. Server checks: still in range (TOUCHRANGE 32, game.hpp:373), `stats[p]->GOLD >= price`, not hostile (`!my->checkEnemy(player entity)`), then:
- Gold: `stats[p]->GOLD -= price`; send `GOLD` (pattern entity.cpp:19360); small renown gain (`WR::repEvent`).
- **Heal** (priest): `players[p]->entity->modHP(MAXHP)` (syncs `UPHP` itself); optional `modMP`.
- **Cleanse** (priest): loop `statusEffectRemovedByCureAilment` and `clearEffect` (copy castSpell.cpp:7216-7232), then `serverUpdateEffects(p)` (net.cpp:971).
- **Followers**: heal each follower in range (`modHP`, then `serverUpdateAllyHP`, net.cpp:1418).
- Uncurse of *worn* gear for the host could be direct, but the server cannot see a remote client's non-equipped inventory; keep uncurse as scrolls (tier A).
Price for non-item services: `price = base * (1 + depth/8) * repFactor`, where `repFactor` is the reputation spec's tier table (1.25 Infamous .. 0.85 Hero) and `base` is e.g. heal = 10 + 0.5 * missing HP, cleanse = 25. All proposals, to be tuned against actual gold income `[numbers unverified]`. Infamous (R <= -60) players are refused by the innkeeper and priest ("We don't serve your kind"), the smith charges full tier price.

**Tier C (v2, optional): pay-and-apply GUI.** Add `ITEMFX_MODE_WR_SERVICE` (enum interface.hpp:720-746) with `COST_EFFECT_GOLD` (case list at interface.cpp:25416), accept the null-scroll case at 5998-6003 with a new flag, route in `shouldDisplayItemInGUI` (6340), `executeOnItemClick` (8205) and the title/prompt switches (26524, 26830). Lets a player repair/uncurse *everything* in the inventory for one fee with no scroll. About 6 sites in the biggest file in the engine, client-trusted gold through `FXGD`. Effort 2-3 days. Only if tier A feels clunky.

### Sync / saves / effort / risks
- Server authority: tier A is unchanged vanilla shop trust. Tier B is fully server-side. State (`pendingService`) is runtime, reset in `WR::livingWorldReset`.
- Saves: none.
- Effort: tier A (3 JSON shopkeepers, wiring, stock top-up) 1.5 days; tier B (3 services, prompt, price function) 1 day.
- Risks: shop stock grid and sort `[UNVERIFIED]` for JSON stock; shopkeeper wanted-level is global per race (reputation spec, Hostility): the smith being hit makes real shopkeepers hostile unless he carries the `wr_trader`-style exemption (actmonster.cpp:684/708 check `getAttribute("wr_trader")`); reuse that attribute on service shopkeepers if the owner wants them exempt.

## 3. Inn (long rest) and notice board (quests)

### Inn: what exists
- Beds are `actFurniture` with `furnitureType == FURNITURE_BED` (editor id 122, maps.cpp:9763; `FURNITURE_BED = 2` entity.hpp:1490). A click only prints lang 2493 (actgeneral.cpp:300-303 in `Entity::actFurniture`, defined 215). No rest logic.
- `EFF_ASLEEP` blocks player actions (actplayer.cpp:9158) and ends on damage/free action (entity.cpp:8263-8315 region; the rests spec cites 8379-8399, I did not re-verify there). `Entity::setEffect` (entity.cpp:25090), `serverUpdateEffects` (net.cpp:971), hunger `serverUpdateHunger` (net.cpp:1043).

### Inn design (reuses the rests state machine)
`WR::restTick()` and the `pendingRest` struct from the rests spec are reused unchanged, with one new parameter on the proposal: `source = {BED | BEDROLL | INN}`. Differences for `INN`:
- **Trigger**: click the innkeeper (role `innkeeper`, tier B prompt: "A room for the night, 60 gold each. Click again.") - not a bed. This removes any dependency on beds existing in a given town map (Minetown bed placement `[UNVERIFIED]`). The village home house's bed is decoration.
- **Safe spot**: guaranteed. The rest starts where the player stands; skip the "enemy awake within 14 tiles" test (the rests spec's safe-spot test) **but keep wake-on-damage**, since village rooms sit inside ordinary levels where a roaming monster can wander in. Towns (`wrIsTown`) are fully safe by design.
- **Interruption roll**: none (the rests spec's single roll is skipped for `INN`).
- **Cost**: per participating player, deducted when the rest *starts* (after the co-op agreement, same 15 s window and `readyMask`; if the proposal expires nothing was charged, so no refunds). `price = (30 + 5 * depth) * repFactor`. A long rest only (short rests stay bed/bedroll). Uses per floor unchanged (1), plus inn counts against it.
- **Perk**: the same long-rest benefits (full HP/MP, cure, follower cooldowns, optional re-grade) and no hunger cost, or a reduced one (the inn feeds you): `HUNGER` charge halved. Proposal.
- Out of range party members are left out, as in the rests spec.
- Console test hook: extend the rests spec's `/rest` command with `inn`.

### Notice board: what exists
- Interactable text entities: editor id 127 `DECORATION` (maps.cpp:9996-10009 sets `actFloorDecoration`, `UNCLICKABLE` if no text). Its text is stored 4 chars per `skill[8..59]` (actgeneral.cpp:2506-2530, skipping skill 28) so up to ~200 chars inline. Text starting `$key` is looked up in `ScriptTextParser.allEntries` (actgeneral.cpp:2538-2551), loaded from `data/scripts/*.json` (`readAllScripts`, mod_tools.cpp:7551; JSON keys `sign`, `message`, `bubble_sign`/`bubble_dialogue`/`bubble_grave`, parsed mod_tools.cpp:7640-7960; 64 KB buffer). Per type: `sign` opens `signGUI.openSign(key, uid)` locally or sends `SIGN` (net.cpp:6284) to a remote player (actgeneral.cpp:2557-2576); `message` is a chat line; `bubble_sign` is a `createDialogueTooltip(DIALOGUE_SIGNPOST)` (2592-2600).
- **`actFloorDecoration` returns at once on clients** (actgeneral.cpp:2431-2434); all processing is server-side and the server forwards to remote players. A hook here is therefore MP-clean with no double handling.
- There is no `actSign`; signs are decorations or text sources. `Entity::actTextSource` (actgeneral.cpp:4828) is the power/script variant, not needed.
- Existing in the repo: no WR board; `villages.py` places only doors, torches, fountain, table, chair, bed, shopkeeper, humans (villages.py:`ents.append(...)` block).

### Notice board design
- **v1, static**: a `DECORATION` with text `$wr_board` and `data/scripts/wr_town.json` entry `{"wr_board": {"sign": ["Notices", "..."]}}` (flavour, rumours, a "ask the Elder for work" line). Pure data; works for every player with no code (SIGN packet exists). Needs the `s` text fields written by `villages.py`/`convert.py` (`add_entities` already packs a str into the repeated `s` field, convert.py:141-162; `_entity` in villages.py takes ints only so it needs a 4-char packer; the layout has 52 `s` fields, verified with `lmp.prop_layout`).
- **v2, dynamic quests** (needs the quest core from the reputation spec 3.2): in `actFloorDecoration`, right after the `find != end` lookup (actgeneral.cpp:2551), add `if ( key.rfind("wr_board", 0) == 0 && WR::onBoardUse(i, my) ) return;`. `onBoardUse` runs only on the server (the function is server-only anyway), builds the text from the quest registry: up to 3 postings valid for `currentlevel` and the player's reputation (`{title, reward, turn-in}`), and speaks it as `createDialogueTooltip(my->getUID(), DIALOGUE_SIGNPOST, text)`, which becomes `BUBL` for remote players. Taking a job: the next click within 8 s on the board accepts the posting just shown (same expiry pattern as tier B); the Elder NPC does the same via the dialogue hook; quest state lives in the flags store (`wr_quests` in `additional_data`, reputation spec 2.2/3.2). Postings cycle per player with a runtime index.
- A board only exists where a map places it. Runtime creation of a clickable `DECORATION` is possible in principle but not verified (client creation of the text-bearing entity and its UI tooltip); do not rely on it.

### Sync / saves / effort / risks
Inn: reuses the rests packets (none new); charge on the server, `GOLD` push. Board v1: none. v2: `BUBL` only. Nothing stored beyond the quest flags the reputation spec already saves. Effort: inn 0.5 day on top of the rests machine; board v1 0.5 day (data + map entity), v2 1 day on top of quests. Risks: rests machine must exist first; `serverUpdateEffects` and hunger on remote players are the rests spec's risks; the board text cap (BUBL 1023 bytes, the `$`-key text ~200 chars).

## 4. Placing service NPCs and buildings

### Village rooms (`tools/villages.py`)
- Engine side: one `Village` room per set (burg25 / tundra11 / farm11 templates, villages.py:`VILLAGES`), picked 35% per level and placed first (maps.cpp:1569-1590, 2090-2101); map flags disable monsters and traps inside (villages.py: `MAP_FLAG_DISABLETRAPS/MONSTERS` write). Template size varies by set (`hw = 5 if W < 15 else 6`, villages.py `build_village`); exact `W`,`H` `[UNVERIFIED]`, the code only assumes a width for two houses plus a plaza.
- **Edit `villages.py`** (fixed, deterministic, same on all peers because it is map data):
  - House 1 (home): becomes the **inn**: keep bed(s) and table, add an `innkeeper` person (role code in the person record's first misc, `_villager(person, role=...)`).
  - House 2 (market): the shopkeeper stays; add a second `SHOPKEEPER` person with `STAT_FLAG_NPC` = store type and stat name `wr_smith.json`/`wr_priest.json` on larger templates only (the `W >= 15` branch). On small templates alternate by set (burg: smith, tundra: priest, farm: sage) so each village offers one extra service, which also keeps the entity count small.
  - Plaza: a `DECORATION` notice board (`$wr_board`) beside the fountain, one `elder` person, the existing four villagers get `commoner`/`guard`/`farmer` role codes (`_villager` loop already patches `misc` index by index).
  - Keep the stable-hash fallback so a village built by an older `villages.py` still works.
- **Runtime alternative** for places without edited maps: `livingWorldTick` town branch (wicked.cpp:2007-2022) after the existing townsfolk spawn: `summonMonsterNoSmoke(SHOPKEEPER, ...)` at `wrRandomOpenSpot` (wicked.cpp:1427) with the smith/priest/sage JSON, plus an innkeeper human. They have no building, so the stand-alone design above (inn by clicking the innkeeper, no bed) matters here. Runtime NPCs vanish with the level (the level regenerates; reputation spec section 0), which is fine because nothing is stored on them.

### Barony's own towns
- Minetown: fixed map `"minetown"` (files.cpp:2059, entry in `officialSecretlevelsTxtOrder`; reached through the secret-level list; depth `[UNVERIFIED]`). Not converted by WR: v5's file is used (NOTES.md:142). Existing shopkeepers/NPCs are editor entities with `STAT_FLAG_NPC`; contents and positions `[UNVERIFIED]` (asset).
- **Add entities the way fragment portals are added**: `add_time_fragment_portals` reads v5's `GAME/maps/<name>.lmp`, appends records with `add_entities` (convert.py:141-162; count patch at `tiles_off + 4*w*h*3`) and writes the result to the output (convert.py:181-189), which mounts over v5's copy. Do the same for `minetown`: an `EXTRA_ENTITIES` table (innkeeper, smith, priest, sage, board, elder) at tiles chosen by Deck after looking at the map (no coordinates here, unverified). `add_entities` only knows int fields and `str` for repeated fields; person records need the full `_person_record` bytes (use villages.py's `_entity(..., person=...)` instead).
- **Snow Town** (WR's `tundrasnowtown`, Tundra route secret depth 12; NOTES.md:77, wicked.cpp:466 `substituteSecretLine`, convert.py:34 `STAGE1` regexp, map name `"Snow town"`): converted with `lmp.rebuild` in the loop at convert.py:410-424, which already calls `add_items(data, m, fn)` (165-168) with a per-map table `EXTRA_ITEMS`. Add the same kind of per-map hook `EXTRA_ENTITIES["tundrasnowtown"]`. WR's own NPCs there (names, types) are unread `[UNVERIFIED]`.
- **Mages Guild** (Hamlet): has dedicated shop logic (shops.cpp:286-321, `hamletShopkeeperSkillLimit`); leave it alone, only add townsfolk lines via the runtime branch.
- All three are in `wrIsTown`, so they already receive the runtime townsfolk; extend that block to give each new townsfolk a role from the hash.

### Depth / route rules
- Villages: only in sets that contain the `Village` room (Burg, Tundra, Farm), 35% per level, so services appear exactly where those routes' generated levels are. Non-village levels get no service NPCs except the traveller (below).
- Never in `wrLevelHasLivingWorld`'s excluded maps (boss floors, Sanctum, Hell, Labyrinth etc., wicked.cpp:1411-1416).
- Prices and stock scale by `currentlevel`: scrolls stay normal items (their price already scales via `buyValue`), non-item prices use `1 + depth/8`.
- **Travelling smith/priest**: add a "tinker" option to `wrSpawnTrader`'s store list (`storeTypes`, wicked.cpp:1762) so the 25% trader roll sometimes yields a stock of repair/charging scrolls; costs one JSON and a few lines, works on any floor.
- Consume `map_rng` only where the engine already does (the village roll, maps.cpp:1580-1581); every choice here is either map data or server-only `local_rng` (as the living world already requires, wicked.cpp:1427-1431).

### Sync / saves / effort / risks
Map data and JSON must be identical on host and clients (the installer ships wr-data; modded-hash risk like any custom room, maps.cpp:1090 per the living-world note). No saves. Effort: villages.py 1 day; minetown + snow town entity tables 1 day after Deck picks tiles; runtime fallback 0.5 day. Risk: building collision on small templates; entity limits per room unknown; NPC placement inside walls (verify with `WR_TEST_TELEPORT` screenshots, wicked.cpp:1954).

## 5. Multiplayer and saves

| What | Authority | Sync | Saved |
|---|---|---|---|
| Role / lines | server click | `BUBL` (existing) | no (re-tagged each level build) |
| Item services (scrolls) | server shop (`SHPB`) then client-side GUI | existing `SHOP`/`SHPI`/`SHPB`/`ITEM`; equipment effects via `REPA` (net.cpp:8776) / `RCUR` | inventory as usual |
| Heal / cure / inn charge | server | `UPHP`/`UPMP`, `serverUpdateEffects`, `GOLD` | no |
| Inn rest | rests state machine (server) | rests spec | no |
| Board v1 | server `actFloorDecoration` | `SIGN` to remotes | no |
| Board v2 / quests | server | `BUBL`; `WRQL` from the quest spec | quest flags in `additional_data` (reputation spec) |
| Reputation price factor | server `buyValue` | `WRRP` (reputation spec) | `MISC_FLAGS[31]` (README table) |

- **No new `MISC_FLAGS`**; slots 30/31 stay as the README allocates (confirmed unused in this tree: grep finds no `MISC_FLAGS[30/31]`, array is `[32]`, stat.hpp:349). Runtime state (`pendingService`, last-line maps, stock top-up timers) lives in `wicked.cpp` file-level containers cleared in `WR::livingWorldReset`; this also covers the stale-uid risk (review F2) as long as the reset is hooked to the level-build counter as it is now (wicked.cpp:1924, 1938-1952).
- **Old saves**: unaffected. Villages are map data regenerated from the seed; the new NPCs appear in newly built levels only. A save made inside a floor reloads the floor from the seed, so new service NPCs appear (and gold already spent is simply saved with the player).
- **Client mismatch**: a client without the updated wr-data would see different map entities (hash/mod mismatch). Treat like the other WR maps.

## 6. Order of work (for Deck)
1. Role JSON + hook + names (section 1). 2. Tier A shopkeepers (smith, priest, sage JSON) in the runtime town branch and as the travelling tinker. 3. Tier B services (heal, cleanse). 4. `villages.py` edits; board v1. 5. Convert.py entity tables for Minetown/Snow Town once tile positions are chosen. 6. Inn (after the rests machine). 7. Board v2 (after quests). Tier C only on request.

## 7. Not verified
Map contents: Minetown, Snow Town, Mages Guild, village template sizes (assets not in tree). Whether village villagers carry a Minetown NPC type. Whether JSON `inventory_items` land in the shop grid before the sort. Which holy-water-type items exist for the priest. Gold balance for all prices. The interaction of a shop-hosted service NPC with `shoparea` marks (harmless at runtime per the living-world note, not retraced). Controller behaviour of the shop UI is unchanged and therefore assumed fine. Runtime creation of clickable `DECORATION` boards. The wake-on-damage lines in entity.cpp for rests (taken from the rests spec).
