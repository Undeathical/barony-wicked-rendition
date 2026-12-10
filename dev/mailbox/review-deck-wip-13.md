# Review of deck-wip 0030 (model range cache, Conjurer any race)

Setup: origin/deck-wip dev/wip/README.md names base v0.3.1 (Barony be0e3aa2 + v0.3.1 engine patch), not v0.4.1, so
no byte-compare was needed. 0030 applied cleanly with `git am --keep-cr` on top of 0001-0029 in wip-n (commit 986ccaad).
Not compiled. Line numbers are from wip-n after 0030.

## Findings (confirmed by reading code)

1. HIGH - The cache never runs on the mod-load path, so the 65 s freeze is not fixed.
   src/mod_tools.cpp:11858-11885 (Mods::loadMods):
     bool oldModelCache = useModelCache; useModelCache = false; ... generatePolyModels(1, nummodels, true); generateVBOs(...); useModelCache = oldModelCache;
   The new gate is `forceCacheRebuild && useModelCache && polymodels ...` (files.cpp:4235), and the save is under `if (useModelCache)` (files.cpp:5276).
   Mods::loadMods forces useModelCache=false around the only call that matches "generatePolyModels(1, 2800, true)", so the range cache is
   neither loaded nor saved there. WR_TEST_MODELCACHE passes only because wicked.cpp:970 runs with the default useModelCache=true.
   Side effect: Deck's claim that forced rebuilds used to overwrite models.cache is true only for /reloadmodels (files.cpp reloadModels) and
   the unused Mods::loadModels (mod_tools.cpp:11559, no callers); loadMods never saved because useModelCache was false.
   Fix: stop toggling useModelCache in loadMods (the range key already routes the save away from saveModelCache), or use a separate flag
   (e.g. `wrRangeCache`) for the range cache and leave useModelCache alone. Re-test with a real mod load, not only the env test.

2. MEDIUM - Cache key/header has no format or generator version.
   files.cpp:4137 (hash), 4219 (header = key,start,end). The base cache embeds "BARONY"+VERSION and rejects mismatches; the range cache
   does not. Faces are raw polytriangle_t bytes (vertex_t = 3x real_t, 104 bytes with tail padding, main.hpp:597-617). Scenario: a later patch changes
   quad merging, normals, winding or real_t (float/double) while the voxel data is unchanged; the old file's key still matches and stale faces load.
   Fix: mix a constant WR_MODEL_CACHE_FORMAT, sizeof(polytriangle_t), sizeof(real_t) and VERSION into the hash seed, and put them in the header.
   Hash coverage is otherwise complete: generation (files.cpp:4330-5262) reads only models[c] (sizex/y/z, data, palette), no flags, offsets,
   holiday or settings (grep confirmed), so a game setting cannot make it stale.

3. MEDIUM - Loaded range cache is never "touched", so the eviction can delete the cache in active use.
   files.cpp:4203-4216 orders by last_write_time; a hit does not update it. Scenario: A (used every session, old), B (newer, used once). Loading
   a new mod set C deletes everything but the newest (B) before writing C, so A is lost. Fix: on a successful load call
   std::filesystem::last_write_time(path, file_clock::now(), ec).
   Also the cleanup runs before the write, so a failed write (see 6) leaves one file instead of two; write first, then prune.

4. MEDIUM - Whole-struct copy in the swap zeroes the GL handles.
   files.cpp:4194 `polymodels[c] = loaded[c - start];` copies vao/positions/colors/normals (value-initialised to 0) over the live ones. The
   generation path leaves them alone. In the real callers (Mods::loadModels, reloadModels, loadMods) the buffers were already deleted
   (mod_tools.cpp:11580-11594, files.cpp:5320-5337, mod_tools.cpp:11866-11879) and generateVBOs overwrites them, so production is OK.
   But in the WR_TEST_MODELCACHE path (wicked.cpp:949-975), which calls generatePolyModels without generateVBOs, pass 2 (cache hit) zeroes
   the VAO/VBO ids of models 1-599 and they stop rendering; pass 1 (miss) does not. Fix: copy only faces and numfaces:
   `free(polymodels[c].faces); polymodels[c].faces = loaded[..].faces; polymodels[c].numfaces = loaded[..].numfaces;`.
   Face memory itself is correct: old faces freed once, new ones owned by polymodels, the failure path frees the temp ones, no double free
   (polymodel_t has no destructor, so the vector does not free).

5. MEDIUM - Load validation is partly size-unaware, and a zero-filled tail loads as valid.
   files.cpp:4177-4182. numfaces is capped at 131072 (same as the base loader), so the worst allocation is ~13.6 MB per model, then the read fails;
   no huge allocation. start/end/key are checked, truncation is detected (fread count short). Gaps:
   - nothing checks that the file is fully consumed or that numfaces*sizeof(polytriangle_t) <= remaining bytes (f->size() - f->tell(), available because
     FilePC buffers the whole file, src/engine/filepc.hpp) before the calloc.
   - the file is written non-atomically ("wb" straight to the final name, files.cpp:4218). If a power cut leaves a zero-filled tail (delayed
     allocation), the tail reads as numfaces=0 for every remaining model and the load SUCCEEDS with empty models (invisible mod models).
   - model with numfaces > 131072 is saved but then rejected on load every time (rebuild each load, rewriting the file).
   Fix: write models_range_<hash>.tmp then std::filesystem::rename; add a trailer magic and total count (or a checksum of the faces),
   verify f->eof() after the last model; reject when numfaces*sizeof > remaining.

6. MEDIUM/possible hang - 250 MB write goes through FilePC::close, which loops forever on a failed write.
   src/engine/filepc.hpp (close): `for (; c<end;) { result = fwrite(...); if (!result) { ...assert(result)... } c += result; }`. With NDEBUG
   the assert vanishes and a disk-full (ENOSPC) fwrite returning 0 repeats forever at 100% CPU on the loading thread, hanging the mod load.
   Pre-existing in File, but this patch adds a new ~250 MB write on a Deck-sized disk. Fix: check free space (std::filesystem::space with error_code)
   before writing, or make close() break on a repeated 0. FilePC also keeps the whole file in a std::vector (write: insert at pos; read: whole file),
   so peak memory on a hit is roughly file + loaded faces + old faces (~3x), and on a save file buffer + faces. Acceptable on 16 GB, note for lower-memory builds.

7. LOW - Cleanup uses std::filesystem correctly for exceptions but only partly.
   files.cpp:4203-4217: try/catch(...) around everything handles filesystem_error and bad_alloc (ok with /EHsc), but the range-cache listing uses the
   throwing overloads, so one bad entry aborts the whole prune. Use error_code overloads and `continue`. u8path(outputdir) is right for the UTF-8
   outputdir; however openDataFile -> FileIO::open uses plain fopen(path) (files.hpp:248), which cannot open a non-ASCII path on Windows.
   Pre-existing for every Barony file, so the cache simply fails to write/read there (and the prune still runs). `.u8string()` returns std::string in C++17
   but std::u8string in C++20, so a future -std=c++20 breaks the build (CI uses /std:c++17).

8. LOW - Conjurer race gating is still inconsistent in the challenge-run UI.
   src/ui/MainMenu.cpp:13946-13949 race_button_challenge_check_fn (used at 14035 and 16003) still returns
   `isAchievementUnlockedForClassUnlock(RACE_SKELETON)` for race != Skeleton when the fixed challenge class is Conjurer, and race_achievement_required_error (13878)
   still reports the Bony Baron achievement. With 0030 the normal picker accepts any race but a challenge/daily run fixed to Conjurer still blocks non-skeleton
   races without the achievement. Fix: drop the Conjurer branch (13946) like the WR classes.
   The CLASS_CONJURER case inside the later switch in menu.cpp (~line 638) and scores.cpp (~7142) is now dead code (harmless).

9. LOW - scores.cpp does not enforce DLC 1 for the Conjurer.
   SaveGameInfo::Player::isCharacterValidFromDLC (scores.cpp:7061-7064) has `case CLASS_CONJURER: break;` with no enabledDLCPack1 check, so Deck's
   "DLC still required" only holds for menu.cpp (menu.cpp:524). Pre-existing (the lobby/eos/loadgame callers lobbies.cpp:171, eos.cpp:2123,
   MainMenu.cpp:23961 were already lenient); the patch does not change it, but host and client now agree only because both skip the Skeleton check.

## Answers to Deck's questions

Q1 MSVC: fine. windows.yml builds with `/std:c++17 /Zc:__cplusplus /bigobj /EHsc /MP /w`: <filesystem> and u8path are OK in C++17 (the deprecation is C++20 only, and /w
silences warnings anyway), /EHsc makes try/catch(...) valid, std::min/max already used throughout files.cpp/wicked.cpp, `%016llx`/`%llu` with casts to unsigned long long
are fine. Caveats: .u8string() returns std::u8string in C++20; fopen is not wide-path capable (pre-existing); macOS libc++ builds with a deployment target < 10.15 lack std::filesystem
(CMakeLists.txt:280, unverified); <filesystem> is included at the very top of files.cpp (above the licence header, cosmetic) and is not behind #ifndef NINTENDO (unverified on the Switch toolchain).

Q2 Early return: nothing important is skipped. After generation only the `if (useModelCache) save...` block and a `greatest number of faces` printlog follow (files.cpp:5276-5290);
there is no flag, mutex, dirty bit, or loading-screen step in generatePolyModels itself. Every forced caller builds VBOs itself right after: Mods::loadModels (mod_tools.cpp:11636), Mods::loadMods (11884), reloadModels (files.cpp:5377, after an async wait). The one
caller that does not is Deck's own test aid (see finding 4). The early return also matches the base-cache early return (files.cpp:4258-4310) in what it leaves undone. BUT see finding 1: on the real mod-load path the new code is never reached.

## Other checks

- Threading: generatePolyModels(…, true) runs in std::async while the main thread only spins doLoadingScreen, then runs generateVBOs afterwards; no new race.
  Hash + file read happen on the loading thread (~ whole range voxel data hashed one byte at a time; cost unmeasured).
- Non-forced path / useModelCache off: unchanged. `wrRangeKey` stays 0, so saveModelCache() and the base models.cache loader run exactly as before; Mods::unloadMods'
  non-forced generatePolyModels(0, nummodels, false) (mod_tools.cpp:11724) still uses the base cache; menu.cpp:1079 (start=1, not forced) never uses any cache (as before).
  Behaviour change worth knowing: a forced rebuild with useModelCache true (e.g. /reloadmodels) no longer rewrites models.cache (intended).
- Unload path: Mods::unloadMods (mod_tools.cpp:11639) regenerates with generatePolyModels(0, nummodels, false) and polymodels freed, i.e. the base models.cache; that is correct and unaffected. So the range cache's second kept file is never a 'base set' file.

## Possible / unverified

- Not compiled or run; `wicked.cpp` new includes (init.hpp, menu.hpp) and the test aid's `players[0]->entity->ticks` were not compile-checked.
- Palette bytes after a short voxel file read in loadVoxel come from malloc (voxel_t not zeroed, files.cpp:~2292), so the hash may include indeterminate bytes for a truncated model: key would then
  differ per run (cache miss only, not wrong data).
- A bit flip inside faces is not detected (the key hashes inputs, not the cache contents); add a checksum if corruption matters.
- Disk-full or kill during write leaves a truncated models_range_*.cache that counts as "newest" and evicts a good file at the next prune.
- Whether the Conjurer's starting kit or art assumes human (charclass.cpp:330, 2297, 5247): no race branching found; Skeleton/other races use the same kit as other any-race WR classes.
- Remote players: lobby validation uses SaveGameInfo::Player::isCharacterValidFromDLC (patched), net join code has no separate class x race check I could find.
