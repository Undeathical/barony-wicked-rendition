# Barony: Wicked Rendition for v5 (personal port)

Goal: port the Wicked Rendition mod (luscnir/Barony, based on Barony v3.3.3) onto official Barony v5.0.2,
then fix its bugs, rebalance it, and add new content.

## Layout
- `upstream/`: official TurningWheel/Barony; our work lives on branch `wicked-rendition` (based on tag v5.0.2)
- `wicked/`: the mod's source (reference only)
- `deps-src/`, `deps/`: PhysFS 3.0.2 and RapidJSON, built for the Steam Runtime
- `build.sh`: builds inside the Steam Runtime "sniper" SDK podman image → `out/upstream/`
- `~/Games/BaronyWR/`: playable folder (our binary + `wr-libs/` + symlinks to the Steam install's assets)
- Saves/settings for this build: `~/.barony-wr` (the official game's `~/.barony` is never touched)

## Sound
Needs the FMOD Engine 2.02.x headers (free fmod.com account). Put the `inc/` folder from the
Linux download at `deps/fmod/inc/` and rerun `./build.sh`; it links against the game's own libfmod.so.13
(Barony ships 2.02.12; 2.02.35 headers work, 2.04 ones are refused with FMOD error 20 = header mismatch).
WR area music: WR::areaMusic / WR::bossMusic (table from WR's sound_game.cpp), hooked into
engine/audio/music.cpp handleLevelMusic. Tests: tests/listen.sh floor mask secs (silent virtual sink + recording;
FMOD ignores PULSE_SINK so the stream is moved), tests/musicmatch.py, tests/listen-all.sh.
Without them the build is silent. (OpenAL is broken in v5 upstream; not worth reviving.)

## Run (outside Steam)
`cd ~/Games/BaronyWR && ~/.local/share/Steam/steamapps/common/SteamLinuxRuntime_sniper/run -- ./barony.x86_64`
After a rebuild: `cp out/upstream/barony.x86_64 ~/Games/BaronyWR/ && cp -r out/upstream/wr-libs ~/Games/BaronyWR/`

## Rebuild everything
```
python3 -I tools/convert.py wr-data      # WR maps/tiles/models -> wr-data/ (+ copies wr-src/)
./build.sh && cp out/upstream/barony.x86_64 ~/Games/BaronyWR/
```
`~/Games/BaronyWR/wr-data` is a symlink to `./wr-data`. Play with `~/Games/BaronyWR/play.sh`.
Test a floor: `tests/run-floor.sh <depth> <route mask> [seconds]` (nested gamescope; screenshot + log in tests/).

## How the areas work (stage 1)
WR's own level list jumped around one long levels.txt, which broke every v5 system keyed to depth.
Here depth stays v5's, and a per-run route (src/wicked.cpp) swaps lines in physfsLoadMapFile():

| depth | default   | WR area    | chosen by |
|-------|-----------|------------|-----------|
| 4     | mine      | lastmine (always) | - |
| 5-9   | swamp     | The Burg   | portal in the last-mine start room (editor id 223) |
| 10-14 | labyrinth | Tundra     | portal in hidden room `tundrapath` on depth 9 (id 222) |
| 15-19 | ruins     | Catacombs  | portal in hidden room `catacombspath` on depth 14 (id 222) |

Transitions at 5/10/15 are `<from>to<to>` maps (v5's own when both are default). Route mask bits:
1 burg, 2 tundra, 4 catacombs; saved in the savegame (`additional_data["wr_route"]`).
Monster spawns for the WR areas: `wr-src/data/monstercurve.json` (v5's custom curve format).

tools/convert.py rewrites WR maps into v5 numbering: entity ids (table in the script), tile numbers
(including ceiling/skybox header fields), decoration models; WR tiles/models are appended to the
game's lists in wr-data so nothing of the base game moves. tools/lmp.py parses every map version.

## Monsters (stage 2)
20 WR monsters live in upstream/src/monster_wr_*.cpp (editor ids 134-153; enum after MONSTER_UNUSED_8).
Made with tools/port_monster.py (3-way merge: official 3.3.3 template -> WR file, applied to v5's
template) plus hand resolution; shared tables via tools/gen_monster_tables.py, shared case labels via
tools/port_case_labels.py (+ tools/fix_dup_cases.py after a build). `grep -n WR-TODO src/monster_wr_*`
lists what waits on WR items (stage 3). Test: `WR_TEST_SUMMON=yeti,eyeball tests/run-floor.sh 1 0 55`.

## More areas (stage 1b)
| depth | route | level |
|---|---|---|
| 16-18 / 19 / 20 | catacombs | catacombs / portal mural (portal -> Necropolis) / Boss2 |
| 29 | any | hidden room `factorypath` (portal picks the Factory, mask bit 8) |
| 30 / 31-33 / 34 | factory | cavestofactory / factory / factorytreasure (exit -> Necropolis) |
| 36-44 | Abyss (WR's alternate ending) | necropolis, abyss early x2, mid x2, late x2, abyssbosspre, abyssboss |
WR's own secret entrance rooms replace v5's on the Burg/Tundra/Catacombs routes (they lead into v5's secret levels).

## Items, spells, classes (stage 3)
110 WR items (ids 524-633, data via tools/convert_items.py -> wr-src/items/items.json), spells
DEATHCOIL/ULTRAHEALING (tools/wr_spells.json, merged by convert_items.py), classes Sharpshooter,
Prophet, Tourist, Lunatic (ids 26-29; data in wr-src/data/class_*.json). Test a class:
edit `-quickstart=` in tests/run-floor.sh. Equip test: `WR_TEST_EQUIP=abyssal_sword,... tests/run-floor.sh 1 0 55`.

## WR secret levels (on WR routes)
Burg route: Matilda's forest (secret depth 7). Tundra: snow town 12, cathedral 13, freezing dungeon 14.
Catacombs: lone shop 18, stone puzzle 19. Other secret depths keep v5's. Test: WR_EXTRA_CMDS='/wr_secretstart 1\n'.

## Rebalance / fixes so far
- WR areas use v5's breakable containers (wr-src/data/entity_data.json): gold 22-38/floor instead of 0-3
- WR bugs fixed during the port: no monster ever retreated (always-true check), lost bow +53 on boss maps,
  scroll of legend could never give the lost mask, Tourist bronze weapon lost / tin opener overwrote food,
  fleshling bent arm used a leg model, death coil never fired, anglerfish regen did nothing,
  iron shield fall-through, metallic beast / some boss items created but never given (kept as WR had them)
- Multiplayer: the route is sent to clients with every level change

## Side areas (stage 1b, second half)
- WR's start map: its secret ladder leads to the **Ant Nest** (secret depth 1), whose ladder hole leads to the
  **Key Temple** (secret depth 2, holds a golden key added by the converter)
- Depth 4 (last mine) always has the **Vault** room: the Vault (secret depth 5) exits to the swamp (ladder),
  The Burg (wr:burg) or, once a golden key sits on any of its pedestals, **The Farm** (wr:farm)
- **The Farm** is a third early route (route[BAND_EARLY] == 2, mask bit 4): 6 minetofarm, 7-9 farm,
  10 farmtolabyrinthortundra (exits wr:labyrinth / wr:tundra). Its secret room leads to the **Wheat Fields**
- **The Gap** (WR's oasis): 20% on depth 12, a secret level at 13 that exits to the labyrinth or the tundra at 14
- **Chamber of Worms**: 25% on depth 17 (WR needed a fast run; a chance keeps clients in step), worms floor at
  secret 18, exit map at 19, then main depth 19 (mask bit 5 = on the detour)
- **Time fragments** 1-5: a portal beside the exit of v5's great castle, minotaur maze, mystic library,
  cockatrice lair and Bram's castle (the converter writes patched copies of those v5 maps)
- **The Flesh**: catacombs route, secret depth 19; lone shop or stone puzzle at 17 (by map seed)
- Custom exits named `wr:<cmd>` are resolved by WR::customPortal (tools/convert.py CUSTOM_EXITS)
- Testing: `WR_TEST_WARP=<cmd>` (or `map=<name>`) takes that exit 3 s into the run; `/wr_warp <cmd>` in game

## Other mods, DLC, packaging (2026-12-09)
- DLC: WR::steamDlcUnlock dlopens Barony's libsteam_api.so (flat API) and unlocks each owned DLC separately
- Workshop mods merged by tools/convert.py MODS (as differences from base files): music pack, Morshu shopkeepers,
  Flintlocks (firearm text only), Item Randomizer V501. Prince of Nightmares (CAMPAIGN_MODS) is written to
  ~/.barony-wr/mods as a local mod; WR routes stand down while a mod's levels.txt is active.
  More Classes can't be merged (it is a compiled program; no public source).
- Mods menu: clearAllMountedPaths keeps wr-data mounted (it used to drop all 381 WR models)
- Packaging: ./package.sh -> dist/repo (public tree) + dist/barony-wr-linux-x86_64-<v>.tar.gz. Nothing from Barony
  or WR is shipped: patches/ holds JSON differences, a list of files copied from the player's WR download, and
  wr-derived.json (class icons recoloured at install by tools/pngtint.py). install.sh searches all Steam libraries.
  engine/wicked-rendition.patch = git format-patch from v5.0.2 (be0e3aa2); apply with `git am --keep-cr`.
- Tests: tests/run-floor.sh (GAME_DIR, WR_TEST_CLASS, WR_TEST_WARP, WR_TEST_MOUNT), tests/menu.sh + xdotool for
  menus (focus the window; press/release with a pause, plain `click` is dropped)

## Second pass (2026-12-09, later)
- BUG FIXED: tools/entities_upstream.json lacked the WR monster editor ids 134-153 (type 1, monster stats), so every
  converted map with a hand-placed WR monster loaded misaligned (abyss arena columns/chloroshes gone, lich with
  garbage stats). tests/check_types.py now compares the table with checkSpriteType() (run by package.sh).
- Fallen lich verified with WR_TEST_HURT: clones every 20 s, columns break at half, pedestals open on death.
- Holiday model cache: saved to ~/.barony-wr/models_holiday<N>.cache (v5 used the game's shipped holiday cache,
  which never matches WR's model list, so every December launch rebuilt for ~35 s). install.sh clears caches.
- WR looks: editor ids 228-233 (marble gates, bloody spear trap, blue bed/chair, stool) = v5 base entity + WR model
  (WR::preAssignLook / applyLooks).
- New content: SEWER_WADERS (item 634; models 2792-2796 appended by wr-derived.json, recoloured leather boots;
  immune to poison moss) and the Rat King (data/custom-monsters/rat_king*.json; Burg curve: rat variants 2:1).
- Mods menu keeps wr-data mounted; install.sh tested fresh (also from the GitHub release).
- Tests: tests/sweep.sh (every floor/route/secret level/exit), tests/mp.sh (two copies, LAN, WR_TEST_NET driver,
  WR_USER_DIR), WR_TEST_HURT census, WR_TEST_HEARTBEAT.
- Not done: Windows (official builds use Visual Studio; MinGW unsupported upstream), haunted house (see Known
  gaps), More Classes (closed program).
- Cryptic spiral and lastmine05 each carry one junk entity (id 288 / id 0 with a garbage position); wrmaps.open_wr
  drops such junk as a last resort. lastmine05 had been skipped, and the generator stops at the first missing
  room number, so the last mine used only rooms 00-04 until 0.2.1. convert.py now warns about room-set gaps.
- OpenAL audio path in v5 is out of date (WR_AUDIO=openal does not build); sound needs the FMOD headers.

## Known gaps
- Haunted house: unreadable in WR itself (saved by an older editor, before sprite 167 gained its direction
  field; WR's loader misreads it the same way), so it is left out
- WR's minetown/greatcastle/... copies are not used: v5's own versions are (with fragment portals added)
- Barony 5's own monster_data.json lists duck_small "white" twice (harmless log error, not ours)

## Stages
0. Build official v5 from source: done (silent until FMOD headers are added)
1. Areas: Burg, Tundra, Catacombs + last mine: done (see above)
1b. Remaining WR areas: farm, factory, worms, oasis, abyss/necropolis, secret levels
2. Monsters: 19 new monsters + mini-bosses
3. Items (50+) and classes (Sharpshooter, Prophet, Tourist, Lunatic)
4. Bug fixes, rebalance, new content

Note: Barony's tile/sprite/model/sound tables are sized from the base index files; new content must be
appended to the base lists AND allocated by the engine (that overflow is what crashed the workshop mod).
Do not write into ~/Games/BaronyWR's symlinked folders: they point into the Steam install.
