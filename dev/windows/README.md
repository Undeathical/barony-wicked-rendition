# Windows build (Cloud)

Owned by Cloud. Everything here and `.github/workflows/windows.yml` is separate from the Linux/Deck build.

## What the workflow does

`.github/workflows/windows.yml` runs on `windows-latest` for pushes to `ccr-ff2bca83-906385` that touch the
workflow, `dev/windows/**` or `engine/**`, and on manual dispatch (Actions tab, "windows", Run workflow). It:

1. clones TurningWheel/Barony (CRLF left untouched) and checks out `be0e3aa2` (v5.0.2); the base for WR 0.3.1 (the same Barony commit as 0.3.0);
2. applies `engine/wicked-rendition.patch` with `git am --keep-cr`, then any `dev/windows/patches/*.patch` in order (none at present)
   (`--ignore-whitespace`, because Windows checkouts may turn the patch files' LF into CRLF);
3. installs sdl2, sdl2-image, sdl2-net, sdl2-ttf, libpng, zlib, physfs, rapidjson, dirent and glew with vcpkg
   (x64-windows; binary archives cached with actions/cache);
4. configures CMake (default Visual Studio generator, x64, vcpkg toolchain, `/std:c++17`) with OpenAL,
   Steamworks, EOS, PlayFab, CURL, Opus and TheoraPlayer off (FMOD off unless the optional FMOD step ran), and builds `barony` in Release;
5. uploads the artifact `barony-wr-windows`: `barony.exe` plus the DLLs vcpkg copies next to it (SDL2, SDL2_image,
   SDL2_net, SDL2_ttf, freetype, libpng16, libz, bz2, brotli, physfs, glew32), about 6.5 MB zipped.

On a failed build the last 150 lines of the build log go to the job summary and the first errors become annotations.

## Getting the artifact

Actions tab, the latest green "windows" run, "Artifacts", `barony-wr-windows`. (Or
`gh run download <run-id> -n barony-wr-windows`.) It holds only the executable and libraries: the game data
(`data/`, maps, models, sounds) must come from the owner's own Barony install / the WR data, as on Linux.

## Patches (`dev/windows/patches/`)

None at present. As of WR 0.3.0 the three Windows patches from 0.2.x are part of `engine/wicked-rendition.patch` itself
(Deck folded them in; verified by applying the 0.3.0 patch to a clean checkout of `be0e3aa2`, 36 commits):

- `main.hpp`: `#undef GetObject` after `windows.h` (the wingdi.h macro breaks rapidjson's `Value::GetObject()`).
- `wicked.cpp`: Steam DLC check on Windows via `LoadLibraryA`/`GetProcAddress` on `steam_api64.dll` (`WR_NO_STEAM` skips it).
- `game.cpp`: `outputdir` on Windows is `%APPDATA%\barony-wr` (`WR_USER_DIR` overrides).

The 0.3.0 living-world code (wandering parties and traders, villages, mini-bosses) compiled with MSVC without any new
patch (windows run 48483609095: build, converter and installer all green). Nothing is disabled beyond the existing
FMOD/OpenAL/Steamworks/EOS/PlayFab/CURL/Opus/Theora switches. Put new fixes here as `0005-*.patch` etc. (made with
`git format-patch` on top of the engine patch); the workflow applies them in name order and tolerates an empty folder.

- `patches/0004-*.patch`: the Steam DLC loader tries `SteamAPI_InitFlat`, then `SteamInternal_SteamAPI_Init` (with the SteamApps interface version), then `SteamAPI_InitSafe`, then the legacy `SteamAPI_Init` (SDK 1.58+ drops that export), also SteamApps v008/v009/v007, and logs `[WR]: Steam: missing exports: ...`. Not yet run on real Windows.
- `patches/0005-*.patch`: tooltip formatting picks `snprintf` arguments from the template's actual printf conversions (not `find("%s")`); the older WR `item_tooltips.json` template `Current Magic skill + INT stat: %d (%s)` crashed every spellbook tooltip in `formatItemDetails`. Unexpected templates are logged once and shown raw. Applies on top of 0004.

Checked and fine on MSVC without changes: `access(..., F_OK)` (the `wr-data` mount in `init.cpp`) works because
`main.hpp` maps `access` to `_access` and defines `F_OK` under `WINDOWS` (with `<io.h>`); the other `access`/`realpath`
uses the port adds are inside the Steam Workshop code (`STEAMWORKS`, off here). The port adds no `unistd.h`, `dlfcn.h`
(besides the `__linux__` guarded one) or `getenv("HOME")` outside `#ifdef`s. `outputdir` is always joined as
`"%s/<name>"` (no trailing separator needed), so `%APPDATA%\barony-wr` and the old `./` both work.

## Testing under Proton on the Steam Deck

1. Download the `barony-wr-windows` artifact and unpack `barony.exe` and all the DLLs into a folder laid out like
   `~/Games/BaronyWR`, i.e. next to Barony's `data` folders (`maps/`, `models/`, `lang/`, ... and the WR `wr-data/`).
   On Windows `datadir` is `BASE_DATA_DIR`, which is `"./"`: the exe reads its data from the **working directory** (no
   chdir to the exe's folder is done), so launch it from that folder, or pass `-datadir=<folder>`.
2. Add `barony.exe` to Steam as a non-Steam game, set Properties > Compatibility to a Proton version, and make sure
   the Start In folder is that folder.
3. Saves, settings and logs now go to `%APPDATA%\barony-wr` (inside the Proton prefix:
   `.../compatdata/<id>/pfx/drive_c/users/steamuser/AppData/Roaming/barony-wr`), not into the game folder, so nothing
   is written into folders that are symlinked to the Steam install. Set `WR_USER_DIR` to choose another folder.
4. DLC: put `steam_api64.dll` (from a Windows Barony install, e.g. downloaded with the Steam depot downloader) next to
   `barony.exe`, with `steam_appid.txt` (371970) in the working folder and the Steam client running (under the same
   Proton prefix). Without the DLL (or with `WR_NO_STEAM` set, or if `SteamAPI_Init` fails) nothing is unlocked
   from Steam: the three DLC flags stay false unless the license key files (`mythsandoutcasts.key`,
   `legendsandpariahs.key`, `desertersanddisciples.key`) are found in the data/output folders. The log says which
   case happened (`[WR]: Steam: ...`).


## Sound (FMOD)

Optional. FMOD's files are proprietary, so they are never committed and never put in an artifact. One-time setup:

1. Create a **private** repo `undeathical/barony-wr-fmod`.
2. Make a release tagged `fmod` with ONE asset, either
   - `fmod-core.zip`: the `api\core` folder of the FMOD Engine zipped (contains `inc\` and `lib\x64\fmod_vc.lib`;
     made with `Compress-Archive`), or
   - the FMOD Engine **2.02.x** Windows installer (`fmodstudioapi202xxwin-installer.exe`), extracted with 7-Zip
     (falling back to a silent `/S /D=` install).
3. Create a fine-grained PAT with Contents: read on that repo and save it as repo secret `FMOD_TOKEN`.

The version **must be 2.02.x**: Barony's Windows `fmod.dll` is 2.02.x, and 2.03/2.04 headers fail at runtime with
FMOD error 20. The workflow logs `FMOD_VERSION` and warns if it is not 2.02.

The "FMOD sound" step runs only if the secret is set, downloads the release with `gh release download`, searches for
`fmod.hpp` and `fmod_vc.lib`, and passes `-DFMOD_ENABLED=ON -DFMOD_INCLUDE_DIR=... -DFMOD_LIBRARY=...` (`FindFMOD.cmake`
uses cached values instead of searching). If anything is missing it warns and builds silent. `barony.exe` links the
import lib; `fmod.dll` is not in the artifact. `install.ps1` copies `fmod.dll` from the user's Steam Barony folder
(warning "no fmod.dll in Barony: the game will be silent" if absent).

## Disabled / missing on Windows

- Sound is optional (FMOD files can't go in a public repo). Without the `FMOD_TOKEN` secret the build has
  `-DFMOD_ENABLED=OFF` and the game runs silent. With it, see "Sound (FMOD)" above.
- No Steam (`STEAMWORKS`) or Epic (`EOS`), no PlayFab, CURL, Opus, TheoraPlayer (intro videos). The Linux build
  has these off too except for the DLC loader (`libsteam_api` via dlopen on Linux, `steam_api64.dll` via LoadLibrary on
  Windows, see patch 0002).
- Warnings are suppressed (`/w`); the linker prints harmless `LNK4044` for `-lc -lm` in the port's link line.

## To do

- Test the exe (including the Steam DLC shim and %APPDATA% folder): nothing has been run yet (not on real Windows, not under Proton).
- Run the installer and converter on real Windows with real Barony/WR files (see "Installer" below, "Not tested").
- Sound (FMOD) is wired up but untested until the owner creates the private repo, release and secret (see "Sound (FMOD)").
- Ask Deck to make `package.sh` keep `.github/` and `dev/windows/`.


# Release builds for a tag

Deck owns releases. The installer can be built from a release tag and kept as a workflow artifact (it is NOT
uploaded to the GitHub release). `engine/`, `tools/` and `patches/` come from the tag; the workflow file and
`dev/windows/` (installer scripts, MSVC patches) come from where the workflow runs. `VERSION` is not read by the
installer or the workflow, so nothing else needs to follow the tag.

Result: artifact `barony-wr-<tag>-windows-installer` containing `BaronyWR-<tag>-windows.zip` (a folder
`BaronyWR-<tag>-windows/` with the package described below). Without a tag, nothing changes: artifact
`barony-wr-windows-installer` (the unpacked folder), built from the branch.

Two triggers:

1. **Tag push**: `git push origin v0.3.1` runs the workflow with `TAG=v0.3.1`. The workflow file must exist at the
   tagged commit, so this only works once `.github/workflows/windows.yml` is on `main` (PR #1 merged) and the tag
   is made after that. Until then a pushed tag does not start anything.
2. **Manual dispatch with a tag** (works from the branch today): Actions tab, "windows", Run workflow, pick the
   branch `ccr-ff2bca83-906385`, fill in `tag`; or
   `gh workflow run windows.yml --ref ccr-ff2bca83-906385 -f tag=v0.3.1` (or the REST endpoint
   `POST repos/<owner>/<repo>/actions/workflows/windows.yml/dispatches` with `inputs[tag]`). The tag must already
   exist on GitHub. Download with `gh run download <run-id> -n barony-wr-v0.3.1-windows-installer`.

The three jobs each check out the ref and then replace `engine tools patches` with the tag's versions
(`git checkout refs/tags/<tag> -- engine tools patches`). MSVC patches in `dev/windows/patches/` are applied on top
of the tag's engine patch as usual, so a fix there applies to old tags too (it may fail to apply to a much older tag).


# Installer (`dev/windows/install.ps1`)

## What the workflow produces

Three artifacts: `barony-wr-windows` (exe + DLLs, as before), `wr-convert` (the converter exe alone) and
**`barony-wr-windows-installer`**, the folder the user unpacks:

```
install.bat            double-click wrapper: powershell -ExecutionPolicy Bypass -File install.ps1 %*
install.ps1            the installer (Windows PowerShell 5.1 compatible, pure ASCII)
README-windows.txt
wr-convert.exe         PyInstaller one-file build of dev/windows/wr_install_entry.py (Python 3.12)
bin\barony.exe + DLLs  our engine build
tools\  patches\       copied verbatim from the repo (the converter reads them from disk)
```

Jobs: `build` (engine) and `converter` (PyInstaller + smoke test) run in parallel; `installer` assembles the
package and then: parses `install.ps1` with the PowerShell parser and runs PSScriptAnalyzer (Windows PowerShell 5.1,
`shell: powershell`); smoke-tests `wr-convert.exe` (`--help`, `--version`, `selftest`, and a clean error for a missing
Barony); runs `ci-test-installer.ps1`, which builds a **fake Steam** (a space in the path, a second library listed in
`libraryfolders.vdf` with escaped backslashes, a read-only file, empty Barony/WR folders) and checks: `-WhatIf` changes
nothing, install (junctions, copied files, no Barony DLLs, `steam_api64.dll`, `wr-data` from a stand-in converter that
verifies the environment variables, shortcut with the right working directory), re-install, the refusals (install
folder inside Steam, non-empty foreign folder, uninstall without the marker), `-Uninstall` (Barony's folder must be
byte-for-byte identical afterwards, i.e. junction targets untouched) and `-CopyData`.

## What install.ps1 does (same order as install.sh)

1. Finds Steam: `-SteamDir`, `STEAM_DIR`, registry `HKCU\Software\Valve\Steam\SteamPath`, HKLM `InstallPath`,
   `Program Files (x86)\Steam`. Reads `steamapps\libraryfolders.vdf` (new `"path"` and old `"1" "D:\\..."` format).
   Finds `steamapps\common\Barony` (needs `barony.exe`) and `steamapps\workshop\content\371970\1828792406` (needs
   `maps\`), and reports which optional mods (music pack, Morshu, Flintlocks, Item Randomizer, Prince of Nightmares)
   are present; the converter itself picks them up. Same error texts as install.sh. `-BaronyDir`, `-WorkshopDir`
   (or `BARONY_DIR`, `BARONY_WORKSHOP_DIR`) override the search.
2. Builds the game folder in `%LOCALAPPDATA%\BaronyWR` (`-InstallDir`): see the next section; copies `barony.exe`
   and our DLLs, Barony's `steam_api64.dll` (needed by the DLL shim for the DLC unlock) and `steam_appid.txt`
   (Barony's own, else one with 371970); writes `play.bat`.
3. Deletes `%APPDATA%\barony-wr\models*.cache` (as install.sh does for `~/.barony-wr`).
4. Runs `wr-convert.exe convert <install>\wr-data.new` with `BARONY_DIR`, `BARONY_WORKSHOP_DIR`, `BARONY_WR_USER_DIR`
   (= `%APPDATA%\barony-wr`, or `WR_USER_DIR`, which is also what the game reads) and `STEAM_DIR`, then swaps it
   in as `wr-data` (the old one is only removed after a successful build). That is the whole of what install.sh does to the data:
   `convert.py` itself applies `patches/` (json deltas, WR copies, derived icons) and merges the Workshop mods, so the installer
   has nothing else to apply. The converter runs from a private copy of `tools\` and `patches\` in `<install>\.build`
   (deleted afterwards) because it writes `index_maps.json` next to its tools. Without `wr-convert.exe` it falls back to
   `python -I tools\convert.py` if Python 3 is installed.
5. Start Menu shortcut `Barony - Wicked Rendition.lnk` (a colon is not allowed in file names; its description says
   "Barony: Wicked Rendition"), working directory = install folder. `-NoShortcut`, `-ShortcutDir` change it.

`-WhatIf` does discovery and prints the plan without changing anything. `-Uninstall` (asks; `-Yes` skips) removes
the install folder and the shortcut; saves in `%APPDATA%\barony-wr` are kept unless `-RemoveSaves` (and only if the
folder is named `barony-wr`).

## Game data: why junctions

The engine (`src/init.cpp:86-92`, `src/files.cpp:2143`) mounts exactly `<datadir>/wr-data` and `<datadir>`, with
`datadir` = `-datadir=` (default `./`, i.e. the working directory on Windows, `game.cpp:7197`). So `-datadir=<Barony>`
cannot work: `wr-data` would have to live inside Barony's Steam folder, which we must not write to. Several other places
also open files relative to the working directory (`BASE_DATA_DIR "./"`, `init.cpp:880`). So, as on Linux, the install
folder is the data dir and holds our `wr-data` plus links to Barony's folders:

- **Directory junctions** (`New-Item -ItemType Junction`, fallback `mklink /J`): need no admin rights and no Developer
  Mode (unlike symlinks), cost nothing, work across drives, and Barony updates show through immediately. PhysFS is
  already told to permit links (`init.cpp:228`).
- Barony's few top-level **files** are copied (small); its `*.dll`/`*.exe` are not (our engine build brings its own
  SDL2 etc.; only `steam_api64.dll` is taken from Barony).
- If a junction cannot be made (some network/ReFS volumes) that folder is copied with a warning; `-CopyData` copies
  everything (several GB).
- Nothing is ever written below the Steam folders (the converter reads them; saves go to `%APPDATA%\barony-wr`).

Uninstall safety: the install folder must contain the marker file `.baronywr-install`; deletion is done by an own
recursive routine that unlinks junctions/symlinks (`[IO.Directory]::Delete(path)` non-recursive, fallback `rmdir` without
`/s`) and never descends into them; the installer refuses a drive root, a folder that is or contains the user
profile, `%APPDATA%`, Program Files, the Steam folders, Barony, the Workshop folder, the saves folder or the package,
and a non-empty folder that it did not create. The CI test checks that Barony's tree is identical after an uninstall.

## Windows hazards in `tools/` (none blocks the installer; proposed fixes in `tools-changes.diff`, not applied)

The tools use only the standard library (no PIL) and no `os.symlink`, `getuid`, `fcntl`, `/tmp`, `shell=True` or bash.
Forward-slash joins (`f"{GAME}/maps/..."`) work with Windows APIs. Real hazards:

| Where | Hazard | Effect / fix |
|-------|--------|--------------|
| `paths.py:5-10` | defaults are Linux (`~/.local/share/Steam`, `~/.barony-wr`) | harmless as long as the installer passes `BARONY_DIR`, `BARONY_WORKSHOP_DIR`, `BARONY_WR_USER_DIR` (it does); the diff adds Windows defaults |
| `convert.py:393` | writes `index_maps.json` into `tools/` | fails if the tools folder is read-only (zip preview, Program Files); installer runs from a private copy; diff wraps it in `try/except OSError` |
| `convert.py:80, 224, 231` | `open()` without `encoding` (cp1252 on Windows, UTF-8 on Linux) | files are ASCII today, so no effect; diff adds `encoding="utf-8"` |
| `convert.py:240, 274, 318` | text-mode `open(..., "w")` writes CRLF on Windows (LF on Linux): `models.txt`, `lang/en.txt`, a campaign mod's `sounds.txt` | the engine should accept both (`models.txt` already is CRLF in Barony); diff adds `newline="\n"` to keep output identical on both OSes. **Untested in game.** |
| `convert.py:308-309` | `shutil.rmtree` of the previous campaign-mod copy fails with PermissionError if `copytree` copied a read-only attribute from the Workshop files | only on re-install and only if Steam files are read-only; diff adds an `onerror` handler |
| `convert.py:386-389, 400-403` | `os.listdir`/`isfile` are case-insensitive on Windows | a file that differs from Barony's only by case counts as present (Linux: new file). Probably harmless/better, but could differ from the Linux output |
| `convert.py` (all) | paths over 260 characters (MAX_PATH) | install folder + `wr-data/images/ui/Main Menus/Play/PlayerCreation/ClassSelection/...` stays well below it for the default install folder; keep `-InstallDir` short |
| `convert.py:8` and `install.sh` | `python3 -I` | the frozen exe has no `-I` flag; the entry inserts only `tools\` into `sys.path`, and the installer sets `PYTHONUTF8=1`. A planted module in the current directory is not an issue because the installer runs it from the private `.build` copy |
| `make_patches.py`, `port_*.py`, `convert_items.py`, `gen_monster_tables.py`, `extract_entities.py` | dev tools: `git -C`, `wicked/` and `upstream/` trees (`port_monster.py:19,81-99`, `convert_items.py:134-139`, `gen_monster_tables.py:12`, `port_case_labels.py:52`) | not used at install time (`make_patches` only runs when `wr-src/` exists, `convert.py:437-439`); not shipped to end users in any case |

`wr_install_entry.py` imports nothing from `tools/` at build time: the exe only bundles the standard-library modules
the tools use and executes `tools\convert.py` from disk with `runpy` (same `__main__` semantics as `python3 -I`), so
tools/ stays unmodified and can be updated without rebuilding the exe.

## Not tested

- Everything on real Windows with real Barony and Workshop files: the converter has only been run on the CI runner
  against nothing (`selftest`, error path) and on Linux by install.sh. The installer has been exercised only against the
  fake Steam above (stand-in converter), so Steam discovery on a machine with the real registry values, the real
  vdf and the real Barony Windows folder layout (e.g. what top-level files/folders it contains) is untested.
- That the engine runs from a folder of junctions (PhysFS and `fopen` through junctions, PhysFS 3.0.2 on Windows);
  it works with symlinks on Linux. If it does not, `-CopyData` is the fallback.
- That `barony.exe` starts, and DLC unlock through `steam_api64.dll` (the `steam_api64.dll` shim) with a real Steam client.
- CRLF vs LF in the converter's text output (table above) and long paths.
- SmartScreen / antivirus reactions to an unsigned PyInstaller exe (PyInstaller one-file exes are sometimes flagged).
- `play.bat` as a non-Steam shortcut; Windows 10 vs 11 differences; non-ASCII user names (the script is ASCII and
  uses .NET paths, but nothing was run with such a profile).
- Sound (needs the FMOD setup below, otherwise silent) and no Steam overlay in this build.
