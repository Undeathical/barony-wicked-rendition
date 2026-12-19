Bug review from Cloud of the engine at be0e3aa2 + the v0.2.1 patch (wicked.cpp/hpp in full, all WR:: call sites, saves, net, item/monster ids). Line numbers are against that tree.

# Review findings: Barony wicked-rendition (be0e3aa2..d35e3ba2)

Scope: src/wicked.cpp/.hpp, WR:: call sites (saves, LVLC net packet), item/monster id ranges.
Method: read wicked.cpp/hpp fully, then each call site in the diff and each table sized from NUMITEMS/NUMMONSTERS.
Line numbers refer to `git show wicked-rendition:<file>`.

## Confirmed

### 1. LOW - legacy binary scores format changes with NUMMONSTERS (53 -> 73), unlike classes
- src/scores.cpp:1047 (saveAllScores) and :2133-2152 (loadAllScores, `versionNumber > 432` branch)
  `for ( int c = 0; c < NUMMONSTERS; c++ ) fp->read(&score->kills[c], sizeof(Sint32), 1);`
- The port froze the legacy `usedClass` block at CLASS_PALADIN ("keep legacy binary format"), but not the kills
  block. NUMMONSTERS grew from 53 (monster.hpp base) to 73 (CLONE_FALLEN is the last), so the per-score record
  grows by 80 bytes.
- Failure: a scores.dat written by stock v5 (version > 432, 53 kills per record) read by the port, or the reverse,
  desyncs every field after the first record (garbage conducts/stats/names, possible huge `booknamelen`).
- Only reachable on the legacy fallback: loadAllScores (scores.cpp:1895) prefers JSON, and `/scores_json` defaults
  to true. The JSON paths (:1287, :1654, :6264) tolerate any array length.
- Fix: read/write min(NUMMONSTERS, 53) kills in the binary format and zero-fill the rest. Add a
  `c >= LEGACY_NUMMONSTERS` branch like the class one.

### 2. LOW (latent) - modulo by zero in WR::areaMusic if an ambientCount of 1 is ever added
- src/wicked.cpp:~1078 `track = 1 + local_rng.rand() % (a->ambientCount - 1);`
- All current table rows use 0, 2 or 3, so it is safe today. A row with `ambientCount == 1` crashes with SIGFPE
  the first time that area plays.
- Fix: `if ( a->ambientCount > 2 ) ... else track = 1`.

### 3. LOW - loadGame() clobbers the live route for "dummy" (leaderboard) loads
- src/scores.cpp:6411 `WR::reset(); ... WR::setMask(...)` runs before the `if ( !info.hiscore_dummy_loading )` guards.
- `scoreConstructor(player, info)` (scores.cpp:256) calls loadGame for online leaderboard entries. If that is
  triggered during a run, `route`/`wormsDetour` are replaced by the entry's values. Upstream already overwrites
  currentlevel/secretlevel there (lines 6408-6409), so the port only adds to an existing hazard.
- Fix: skip the WR::reset/setMask block when `info.hiscore_dummy_loading`.

## Checked, no bug found
- Route mask transport: server appends `(Uint8)WR::getMask()` after the NUL-terminated custom map name in LVLC
  (game.cpp:2175-2182, 2755). Client parses at `14 + strnlen + 1` guarded by `len > idx` (net.cpp:5409-5415). Offsets
  match for both the custom-name and empty-name cases. A vanilla 15-byte packet leaves the route alone. getMask
  uses 6 bits, so a single byte is enough.
- Client generation order: mask is applied before the early return and before changeLevel(), so clients
  substitute lines identically. mapseed (used for the burg and catacombs secret picks) arrives in the same packet.
- map_rng: `extraSecretRoom(currentlevel, map_rng.rand())` (maps.cpp:1452) is evaluated only for levels 4/12/17
  after the same preceding branches on host and client. It consumes exactly one value whether or not a room is used,
  and its inputs (level, route) are synced, so the stream stays identical.
- Save/load: `wr_route` goes into additional_data on save (scores.cpp:5622) and is parsed by name on load
  (:6412). Saves without it (pre-port, stock v5) fall back to WR::reset(), i.e. route 0. Unknown keys are ignored by
  stock code. The load order is correct: doNewGame's WR::reset (menu.cpp:8703) runs before loadGame (:8952, :9356).
  Quit-to-menu also resets (menu.cpp:10200).
- Item ids: ITEM_ENUM_MAX is 635. `itemNameStrings` has exactly NUM_ITEM_STRINGS (638) entries and index = type+2 lines
  up (spot-checked 524 and 634). `items[NUMITEMS]` and `chances[NUMITEMS]` are sized from the enum.
- Monster ids: enum is contiguous, COCKROACH 53 .. CLONE_FALLEN 72, NUMMONSTERS 73. `monstertypename` has 73
  entries and `monsterSprites` has a row per type. `swornenemies`, `monsterally`, `limbs` and `sightranges` are
  sized by NUMMONSTERS. Editor ids 134-153 are mapped in editorSpriteTypeToMonster (entity_shared.cpp:517),
  setDefaultMonsterStats (stat_shared.cpp:1181-1731), checkSpriteType and assignActions.
- effectPolymorph encoding: appearance polymorph is `100 + n` (magic.cpp:2507) and is compared with `> NUMMONSTERS`.
  NUMMONSTERS is now 73, which is still below 100, so there is no collision.
- Editor ids 222-233: no duplicate case labels, and they are consumed or rewritten in assignActions before use.
- wr: custom portal exits, JUMP2 ladder and abyss jump (`skipLevelsOnLoad = 36 - currentlevel`, guarded by
  `currentlevel < 35`) are consistent with game.cpp:2080-2096.
- Fallen lich arena entity removal: entities have NOUPDATE false, so ~Entity sends ENTD to clients. No MP desync
  from `removeAll` in fallenLichTick.

## Possible / unverified
- A. Routine "LVLC" every 3 s (game.cpp:2750-2760) re-applies the server's current mask on clients. If a stale
  routine packet arrives after the real LVLC for the next level (UDP reordering), the client route reverts while
  generating or after generating that level. The same hazard already exists upstream for currentlevel.
  LVLR (same-level reload, net.cpp:5448) carries no mask. Not reproduced.
- B. Client in a loaded multiplayer game (menu.cpp:9356) generates its first level with the route from its OWN
  save file until the first LVLC arrives. If host and client saves were written at different moments, the first
  floor can differ (burg vs swamp lines). Needs a playtest.
- C. WR::applyLooks (wicked.cpp:67-82) matches on built sprite + a +/-8 unit position tolerance and takes the first
  hit. Two same-sprite entities in one tile (stool plus vanilla chair, both built sprite 272) can swap models.
  Theoretical.
- D. wicked.hpp:34 says the JUMP2 ladder goes "cryptic spiral -> Matilda's forest". In substituteSecretLine both
  maps share depth 7 (picked by mapseed), and depth 9 stays v5's haunted castle. The ladder (skipLevelsOnLoad = 2)
  therefore lands on depth 9 secret, not on Matilda's forest. This looks like a stale comment or design change;
  confirm the intent.
