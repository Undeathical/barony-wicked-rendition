# v0.4.0 pre-release sweep (0001-0022)

Cloud's notes: F1 (`near` clashing with windows.h) is a false positive, because main.hpp:976 undefines `near` and `far` after including windows.h, and wicked.cpp includes main.hpp. Cloud downgraded F3 (narrow ifstream path) to low, since the game already opens its other files the same way. F2 and F4 were checked in code.

# Sweep of v0.4.0 (deck-wip 0001-0022 on Barony be0e3aa2 + v0.3.1 engine patch)

Tree: /tmp/claude-0/s/583682803258/scratchpad/sweep-040 (22 patches applied cleanly, `git diff HEAD~22..HEAD` = 3234 lines,
12 files; saved as /tmp/claude-0/s/583682803258/scratchpad/sweep-040.diff). Line numbers below are in sweep-040/src/*
at HEAD unless marked "diff:" (line in sweep-040.diff). Not compiled (no MSVC here); portability is by reading.

## Findings

### F1 HIGH (Windows build): `near` used as a variable name
- src/wicked.cpp (WR_TEST_QUEST/dialogue test hook), diff:579:
  `auto near = [](Entity* e) { players[0]->entity->x = e->x + 12; ... };` and uses `near(elder)`, `near(guard)` (diff:585-590).
- Scenario: src/main.hpp:123 includes <windows.h> on WINDOWS builds; windef.h does `#define near` (empty). The line becomes
  `auto = [](...)...` and wicked.cpp stops compiling under MSVC. Linux/Deck build is fine, so only CI would catch it.
- Fix: rename to `stepNextTo` (and the call sites), or delete the test hook (see F8).

### F2 MEDIUM (shipping): data/wr_dialogue.json is not shipped by anything
- Code: src/wicked.cpp ~3033 `PHYSFS_getRealDir("data/wr_dialogue.json")` (diff:1670). Repo: the file exists only as
  dev/wip/wr_dialogue.json on origin/deck-wip. dev/wip/README.md does not mention it. tools/convert.py (l.243-244)
  copies `patches/files/` into wr-data and nothing else; install.sh builds wr-data via convert.py only; the Windows installer
  (exists only on origin/ccr-ff2bca83-906385: dev/windows/install.ps1 + wr_install_entry.py) stages tools\ and patches\ and runs
  the same converter. Neither branch has anything copying dev/wip/.
- Scenario: a user who installs v0.4.0 from the installer gets no data/wr_dialogue.json. getRealDir returns null, the loader
  returns silently (no log line), `wrDialogueLoaded` stays true, so villagers fall back to the old rumour/quest text and the
  whole "D&D 8" feature is invisible. Deck's own tests pass only if the file was hand-copied into wr-data.
- Fix: `git mv dev/wip/wr_dialogue.json patches/files/data/wr_dialogue.json` (copytree ships it on Linux and Windows with no
  installer change), list it in the release notes/README, and log once when the file is missing.
- Note: origin/main has no dev/windows at all; the Windows installer is Cloud-branch only, so the release PR must carry both.

### F3 MEDIUM (Windows): dialogue file is read with std::ifstream and a narrow path
- src/wicked.cpp ~3036, diff:1672: `std::ifstream in(std::string(dir) + PHYSFS_getDirSeparator() + "data/wr_dialogue.json");`
- Scenario: PhysFS returns a UTF-8 path; MSVC's narrow ifstream interprets it in the ANSI code page. A Windows user whose install
  folder or profile has non-ASCII characters (C:\Users\José\...) silently loses all dialogue. Also fails if wr-data is ever
  mounted from an archive (getRealDir gives the archive file).
- Fix: read through PHYSFS (PHYSFS_openRead / PHYSFS_readBytes / PHYSFS_fileLength, as the rest of Barony does) and drop <fstream>.

### F4 MEDIUM (network): WRFT and WRRP client handlers have no length check
- src/net.cpp:6622-6638, `{ 'WRFT', ...}` / `{ 'WRRP', ...}` read `SDLNet_Read32(&net_packet->data[5])` without `net_packet->len >= 9`.
  (WRFO checks `len >= 8`; WRFC on the server does not check `len >= 6` either, net.cpp:6976.)
- Scenario: a short/forged/garbled packet makes the client take stale bytes left in the shared 4096-byte net_packet buffer as the
  feat mask or renown (no memory-safety problem, data[] is large). Result: feat/renown display wrong, and since MISC_FLAGS[31]
  low half is renown, a bad value shows as e.g. "Infamous" and prices on the client UI. Host values are re-sent every 15 s, so it self-heals.
- Fix: `if ( net_packet->len >= 9 && player >= 0 && ... )`, and `net_packet->len >= 6` in WRFC.

### F5 LOW (network): clients accept WRFT/WRRP/WRFO for any player slot / from any source address
- src/net.cpp:6622-6638. Same as vanilla client handlers (none verify net_server), so consistent with the engine; WRFO does check
  `player == clientnum`. Noting only because WRFT/WRRP overwrite MISC_FLAGS[30]/[31] for any slot including the client's own.
  A client that wrote its own MISC_FLAGS locally is not trusted by the host anyway (host is authoritative), so no fix needed beyond F4.

### F6 LOW (resets): a few new statics are not cleared by WR::reset / newgame
- `WR::restNewGame()` (wicked.cpp ~3834) clears short/long rest counters and floor key but not `wrRest` (REST_RESTING state/mask);
  it is only reset by `restLevelReset()` on the next level build. A new game always builds a level, so the stale state is
  gone before it is used. No bug in practice.
- `static std::map<Uint32,Uint32> lastTry` in the persuade function (diff:1472) is never cleared, not by level or new game, and
  is keyed by entity uid; uids restart at every level build, so after a floor change a different human reusing a uid that was
  persuaded <60 s ago (TICKS_PER_SECOND*60) refuses the attempt silently. Same for the clerics' `lastCast` map
  (diff:1033) which only suppresses spell casting. Fix: clear both from livingWorldReset (or key by wrLevelGeneration).
- `static Uint32 offerUid[]/offerExpires[]` (innkeeper offer, diff:1996) not cleared on new game either; the 15-second expiry makes
  it harmless.
- Function-local statics inside test hooks (stage/at/foes/done) never reset; test-only, see F8.

### F7 INFO (save compat, behaviour change): a v0.3.1 save at level >= 4 gets retroactive feats
- `featsPending = min(FEAT_COUNT, LVL/4) - popcount(mask)` (diff:2957). A v0.3.1 character at LVL 12 loads with 3 feat picks
  waiting, one offer per tick-check; with "(If you don't choose, you'll take the first on the next floor)" the first is auto-taken at
  the next stairs. Not a crash; confirm that is intended (retro grant) and mention in release notes.
  Similarly renown starts at 0 and wr_quests/rests/flags are absent, which reset() handles.

### F8 LOW (release hygiene): 35 getenv("WR_TEST_*") hooks left in the shipping tick path
- src/wicked.cpp testTick() (35 `getenv("WR_TEST...")` calls, about 12-15 per game tick even with nothing set: DIALOGUE, FEAT, RENOWN, TOWN,
  REST, QUEST, PERSUADE, LOCKPICK, ATTACK, LIVING, TELEPORT, LOADSAVE), src/game.cpp:942 WR_TEST_HEARTBEAT (getenv every tick),
  src/maps.cpp:1580 WR_TEST_LIVING, src/init.cpp:64 WR_TEST_MOUNT, 2301/2407 WR_TEST_REST ("safe" skips the enemies-near check,
  "interrupt" forces 100% chance). Silent unless the env var is set, but they change game rules (rests with enemies near, lockpick
  guarantees, teleport, set gold/HP, spawn items) for anyone who has the variable set, and cost a getenv per tick (MSVC getenv is a
  linear environment scan + CRT lock).
- Fix: wrap in `#ifdef WR_TESTHOOKS` (off in release builds) or cache once in a static bool at startup. None are noisy: no printlog
  per tick found (all new printlogs are event-driven: renown change, feat learned, rest interrupt, town services spawn, dialogue load).

## Console commands / settings (area 5)
- `/wr_dice` (ConsoleVariable int, default 1 = notable rolls only): local log verbosity only. OK.
- `/wr_renown`: read-only, local. OK.
- `/feat [N [P]]`: a client sends WRFC and the host validates against its own offer (or clamps to pending count); on host/solo it
  calls chooseFeat for the local player, `/feat N P` limited to local split-screen players. It grants nothing the player is not owed.
  Not cheat-gated and does not need to be.
- Pre-existing and unchanged: `/wr_route`, `/wr_secretstart` (no multiplayer guard seen; `/wr_warp` was not examined); not part of v0.4.0 diff.
  Sanity note: `/wr_route` changes `startMask` + live route for any client locally even in multiplayer (cosmetic on the client; host decides levels).
- No new setting is cheat-enabled; no new svFlags used except reading SV_FLAG_HUNGER.

## Verified OK

### Save compatibility
- Slots: player MISC_FLAGS[30] = feat mask (bits 0-11, `& ((1<<FEAT_COUNT)-1)`), player MISC_FLAGS[31] = renown in low 16 bits;
  non-player (follower/NPC) MISC_FLAGS[31] = kit bits 0-3. Vanilla defines flags 0-29 only (stat.hpp: last is
  STAT_FLAG_ASSISTANCE_PLAYER_PTS = 29), MISC_FLAGS has 32 entries, so [30]/[31] are unused by vanilla.
- v0.3.1 engine patch: MISC_FLAGS uses are only STAT_FLAG_DISABLE_MINIBOSS (21) and STAT_FLAG_NPC (14/store+1); no clash. The v0.4.0 diff adds
  STAT_FLAG_ALLY_CLASS, STAT_FLAG_MONSTER_CAST_INVENTORY_SPELLBOOKS, STAT_FLAG_NPC (all vanilla slots, set the vanilla way).
- No clash between player [31] (renown) and follower [31] (kit): `WR::kitOf` explicitly returns NONE for any `stats == ::stats[i]`
  (wicked.cpp:3415-3417), and renown is only read via `stats[player]`. wrRepSet preserves the upper 16 bits.
- MISC_FLAGS are saved/loaded for all 32 entries (scores.cpp 5788 / 6599, and followers 5997), so feats and renown persist; v0.3.1 saves
  carry 0 there = no feats, renown 0 ("Unknown"). Vanilla saves likewise. Stat::clearStats zeroes all but [4] (new character = fresh).
- Permanent feat bonuses (Tough/Reservoir/Power/Quick/Scholar) are baked into saved stats at pick time and guarded by the mask bit,
  so loading does not re-apply them; the +10 proficiency feats (Weaponmaster/Spellwise) are computed in getModifiedProficiency, not stored.
- New additional_data keys wr_quests, wr_rests, wr_flags: absent in old saves (loadGame just never sees them; reset() has already
  cleared quests/rests/flags), parsers validate ranges (quests: type, need 1-20, have<need, gold<=10000; rests clamped 0-3/0-1; flags
  clamped +-1e6, key length <64, total <2000 chars), unknown keys ignored by old builds (downgrade safe). Skipped for
  `hiscore_dummy_loading`, so leaderboard previews don't touch the live run.
- Statics in the diff and reset coverage: wrQuests (questsReset in WR::reset), wrDialogue (data, reload-safe), wrDialogueLoaded (once),
  wrFlags + wrSessions (flagsReset in reset), wrRest/wrShortRestsUsed/wrLongRestsUsed/wrRestFloorKey (restNewGame in reset, wrRest also
  by restLevelReset each level), wrServices + wrServicesLevel (keyed by wrLevelGeneration, cleared lazily), wrRepHits/wrRepKilled/
  wrRepLastFloor/wrRepTurnedGeneration (repNewGame), wrRepDirty/wrFeatDirty (transient, rewritten every tick; seenGeneration logic
  re-marks all dirty on level build/joins), wrFeatOffers (featsNewGame), wrLevelGeneration (monotonic by design), wrDirectSave
  and WR::saveRolledThisCall/restSleeping (set/cleared around calls), wrDodgeDC (local variable). Gaps are only F6.
- WR::reset is called from new game (menu.cpp:8703), return-to-menu (menu.cpp:10200) and loadGame (scores.cpp:6426).

### Network
- New IDs: WRFO (server->client), WRFT (server->client), WRRP (server->client), WRFC (client->server). Existing WRKO/WRKC are vanilla
  workbench packets; no collision with the four new IDs (grep of all 'WR??' literals in src/).
- Dispatch is by `SDLNet_Read32(data)` into std::unordered_map; unknown IDs hit the "mystery packet" printlog and return (net.cpp:6853,
  9533). A vanilla host receiving WRFC and vanilla clients receiving WRFO/WRFT/WRRP just log and ignore; they never crash.
- Endianness: SDLNet_Write32/Read32 (network order) used for the 32-bit masks; single bytes otherwise. `strcpy` of the 4-char tag also
  writes a NUL to data[4], immediately overwritten by the player byte. Lengths set after payload (8/9/6).
- WRFC (client->server) validation: `player > 0 && player < MAXPLAYERS && !client_disconnected[player]` and the source
  address+port must equal net_clients[player-1]; the feat id is checked against the host's current offer (chooseFeatId), anything else
  re-sends the offer. WRFO checks `player == clientnum` and range-checks the three ids (0..FEAT_COUNT-1 else -1).
- Sent via sendPacketSafe (reliable), rate: renown every 15 s per (player x client) plus on change; feats on change; fine.

### Portability (reading only)
- No VLAs (all `[x]` array sizes are constants/MAXPLAYERS/FEAT_COUNT), no `__attribute__`, `ssize_t`, `strcasecmp`, POSIX headers
  (`<dlfcn.h>` is old and `#ifdef __linux__`), no designated initializers, no `and`/`or` keywords, no `%zu`, no C++20 features.
- std::min/max calls are all int/int (Sint32 == int); the only floating call is `std::lround`/`std::floor` on doubles with explicit casts.
  `<math.h>` is included via main.hpp; `<set>` was added for wicked.cpp.
- No variables named min/max/small/interface/GetObject/ERROR/DELETE/IN/OUT; the only macro clash is `near` (F1). rapidjson comes in via
  main.hpp. `std::abs(int)` and `snprintf` are fine on MSVC 2019+.

### Shipping
- Existing converter flow is fine for other files: patches/files/** is copytree'd into wr-data by tools/convert.py, the Windows installer
  stages the whole tools\ and patches\ folders, and the CI selftest checks them. The only new data file referenced by code is
  data/wr_dialogue.json (F2). No other new files, images, sounds or models are referenced in the diff.
- wr_dialogue.json itself parses as JSON with npcs {elder, guard, commoner}.
