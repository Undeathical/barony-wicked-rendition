# Review of deck-wip 0031 (range cache fixes) - applied on wip-n (HEAD f93790d7), not compiled

0030 unchanged: patch-id --stable of deck-wip 0030 == format-patch of wip-n HEAD~1 (e0f8b241...).
Line numbers are wip-n after 0031.

## Claim verdicts
- HIGH (gate no longer needs useModelCache; save by key else saveModelCache if useModelCache): VERIFIED. files.cpp:4265 gate, :5306-5311 save. Real callers that force: mod_tools.cpp:11883 (loadMods, useModelCache=false), mod_tools.cpp:11627 (reloadModels), wicked.cpp test.
- M1 (only faces/numfaces swapped): VERIFIED (files.cpp:4208-4212). Generation writes only faces/numfaces (4381, 5268-5270); vao/VBOs are the caller's (generateVBOs).
- M2 (key hashes format, sizeof polytriangle_t, sizeof real_t, start, end): VERIFIED (4150-4152). Voxel sizes, data and palette are hashed (4153-4163).
- M3 (hit refreshes mtime; prune after write keeps two): VERIFIED (4214 last_write_time with error_code; prune 4244-4260, i=2..). Portable C++17, error ignored.
- M4 (tmp + rename, 8-byte end marker, >131072 faces not cached): VERIFIED (4218-4243; marker checked at 4187-4188; skip at 4219-4221). See finding 2 for tmp leftovers.
- M5 (stdio, every fwrite and fclose checked, tmp removed + log): VERIFIED (4225-4240). Rename failure logs nothing.
- Low (error_code overloads; Conjurer any race): VERIFIED. Prune uses ec/ec2/ec3 only (no throwing overloads; directory_iterator ctor + increment use ec). MainMenu.cpp:13946 Conjurer always true; no remaining Skeleton gating at that function. I did not find the DLC check (owner said "DLC still required"); not in race_button_challenge_check_fn, presumably elsewhere - not verified.
- Real-path test numbers: not reproducible here; code path is plausible. Header/body formats are consistent between save and load.

## Answers to the review questions
1. Gate. Vanilla turns useModelCache off in loadMods because models.cache is keyed only by VERSION (files.cpp ~4296-4310): a mod's changed models would be served from the stale base cache and a save would overwrite the base cache with mod models. The range cache is content keyed, so neither applies. /reloadmodels and the editor reload: models[c] is reloaded (mod_tools 11626) before the key is computed and the key hashes sizes+data+palette, so an edited .vox changes the key and misses; unchanged files hit (same result as a rebuild). polymodels non-null but stale: nummodels is set once (init.cpp:733), polymodels is malloc+memset(0) at full size, so indexes < nummodels are always valid; a hit frees the old faces first. The "polymodels null" case is excluded by the gate. OK.
2. Windows rename: no remove first and no remove/rename race. std::filesystem::rename replaces an existing file on MSVC STL and MinGW libstdc++ (MoveFileEx REPLACE_EXISTING), unlike std::rename, so OK, except it fails if the destination is open/locked (see finding 4).
3. mtime: std::filesystem::last_write_time(path, now(), ec). Portable; FAT/exFAT 2 s granularity only makes ties.
4. stdio: "rb"/"wb" are binary (good). One fwrite/fread per model (up to ~13 MB) in a loop; counts checked. No fseek/ftell at all; the end marker is read sequentially after the last model, trailing bytes after it are ignored. No 2 GB issue.
5. Load bounds: n <= 131072 is checked before calloc, so calloc(sizeof, n) cannot overflow. numfaces is uint64_t in polymodel_t (main.hpp:623) but the file stores Uint32; save guards <= 131072 first, so no truncation. Truncated files fail on fread or end marker. Partially-read faces are freed on failure (4190-4194).
6. Disk: see finding 2/3.
7. Base models.cache path: see finding 5.

## Findings
1. MEDIUM (Windows only) - src/files.cpp:4175, 4224, 4246: `fopen(path.string().c_str(), ...)` after `u8path(outputdir)`.
   On MSVC path::string() is the ANSI code page conversion, so an outputdir with non-ANSI characters (a Windows user name) is converted lossily/fails: fopen returns null (write silently skipped, load silently misses) or opens a wrong name. Old code went through openDataFile. Scenario: cache never works, loadMods stays 80 s, with no log line. Fix: on _WIN32 use `_wfopen(path.c_str(), L"wb")`; keep fopen elsewhere. Linux/Deck unaffected.
2. LOW-MEDIUM - src/files.cpp:4223 and prune 4246-4258: stale `.tmp` is never cleaned.
   `tmp = path + ".tmp"`; prune only matches names ending ".cache". If the game is killed or powered off during the write (likely on a Deck, 6-80 s window, up to 262 MB) the tmp stays forever unless the same key is rebuilt. Fix: in the prune loop (and before writing) also remove files named `models_range_*.cache.tmp` other than the current tmp.
3. LOW - src/files.cpp:4244 prune after the write: peak disk is two existing files + tmp (~790 MB at 262 MB each), and a nearly full disk fails the write (handled: no cache, logged) when pruning first would have made room. Fix: before writing, remove all but the newest file (`i >= 1`), then after rename keep two. Also /reloadmodels or editing a .vox (each new key) writes a fresh file and can evict the file for the base/mod set the player actually uses (2-file budget).
4. LOW - src/files.cpp:4242-4243: when rename fails (e.g. dest locked on Windows by antivirus, or a corrupt same-key dest that is re-written every load) it removes tmp and returns without a log line, and the unreadable same-key file stays. Fix: log the error and, if the destination was unreadable, remove it first.
5. LOW - files.cpp:5306-5311 vs vanilla: a forced range rebuild no longer calls saveModelCache() even when useModelCache is true (e.g. console /reloadmodels with the default useModelCache=true). Before 0030 that persisted the reloaded models into models.cache (full array). Now models.cache keeps the pre-edit geometry for the next start (it is version-keyed only). Same as 0030 behaviour, not a new regression in 0031. Fix if wanted: `if (wrRangeKey) wrSave(...); if (useModelCache) saveModelCache();` but that would also re-introduce saving after loadMods (useModelCache false there, so it is fine).
6. LOW - files.cpp:4181-4212 load: all ranges are loaded into a temp vector before swapping, so peak extra RAM is ~one copy of the range (~262 MB) alongside the old faces. Fine on a 16 GB Deck; note only. Also there is no integrity checksum, only the 64-bit FNV key plus end marker, so bit-rot inside the file would load as garbage geometry. Optional: store a checksum of the body.
7. INFO - Pre-0031 range files from 0030 (numfaces 8 bytes, different key) are not read (the key includes FORMAT) and are eventually pruned; they count against the 2-file budget for one cycle.

No high-severity new bugs found. wicked.cpp WR_TEST_LOADMOD is env-gated test code only.
