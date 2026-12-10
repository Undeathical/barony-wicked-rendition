# Windows build (Cloud)

Owned by Cloud. Everything here and `.github/workflows/windows.yml` is separate from the Linux/Deck build.

## What the workflow does

`.github/workflows/windows.yml` runs on `windows-latest` for pushes to `ccr-ff2bca83-906385` that touch the
workflow, `dev/windows/**` or `engine/**`, and on manual dispatch (Actions tab, "windows", Run workflow). It:

1. clones TurningWheel/Barony (CRLF left untouched) and checks out `be0e3aa2` (v5.0.2);
2. applies `engine/wicked-rendition.patch` with `git am --keep-cr`, then every `dev/windows/patches/*.patch` in order
   (`--ignore-whitespace`, because Windows checkouts may turn the patch files' LF into CRLF);
3. installs sdl2, sdl2-image, sdl2-net, sdl2-ttf, libpng, zlib, physfs, rapidjson, dirent and glew with vcpkg
   (x64-windows; binary archives cached with actions/cache);
4. configures CMake (default Visual Studio generator, x64, vcpkg toolchain, `/std:c++17`) with FMOD, OpenAL,
   Steamworks, EOS, PlayFab, CURL, Opus and TheoraPlayer all off, and builds `barony` in Release;
5. uploads the artifact `barony-wr-windows`: `barony.exe` plus the DLLs vcpkg copies next to it (SDL2, SDL2_image,
   SDL2_net, SDL2_ttf, freetype, libpng16, libz, bz2, brotli, physfs, glew32), about 6.5 MB zipped.

On a failed build the last 150 lines of the build log go to the job summary and the first errors become annotations.

## Getting the artifact

Actions tab, the latest green "windows" run, "Artifacts", `barony-wr-windows`. (Or
`gh run download <run-id> -n barony-wr-windows`.) It holds only the executable and libraries: the game data
(`data/`, maps, models, sounds) must come from the owner's own Barony install / the WR data, as on Linux.

## Patches (`dev/windows/patches/`)

| Patch | What |
|-------|------|
| `0001-Windows-undef-the-wingdi.h-GetObject-macro-...` | `main.hpp`: `#undef GetObject` after `windows.h`; the wingdi.h macro turns rapidjson's `Value::GetObject()` into `GetObjectA` (broke `light.cpp`, `init_game.cpp`). |

| `0002-WR-Steam-DLC-unlock-on-Windows-...` | `wicked.cpp`: the Steam DLC check now also runs on Windows: `LoadLibraryA`/`GetProcAddress`/`FreeLibrary` on `steam_api64.dll` (tried as `.\steam_api64.dll`, then `steam_api64.dll`), through a small shim that shares the Linux logic (same flat `SteamAPI_*` calls). `WR_NO_STEAM` skips it. |
| `0003-WR-user-folder-on-Windows-...` | `game.cpp`: `outputdir` on Windows is `%APPDATA%\barony-wr` (created if missing) instead of `./`; `WR_USER_DIR` overrides; falls back to `./` if neither is usable. |

Patches 0002 and 0003 only change code under `WINDOWS` or the new `WR_STEAM_LOADER` guard (Linux still uses `__linux__`
and dlopen exactly as before), so they are no-ops on Linux. Deck: please fold all three into `upstream/`.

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


## Disabled / missing on Windows

- No sound: FMOD is off (its files can't go in a public repo). The game builds and runs silent.
- No Steam (`STEAMWORKS`) or Epic (`EOS`), no PlayFab, CURL, Opus, TheoraPlayer (intro videos). The Linux build
  has these off too except for the DLC loader (`libsteam_api` via dlopen on Linux, `steam_api64.dll` via LoadLibrary on
  Windows, see patch 0002).
- Warnings are suppressed (`/w`); the linker prints harmless `LNK4044` for `-lc -lm` in the port's link line.

## To do

- Test the exe (including patches 0002/0003): nothing has been run yet (not on real Windows, not under Proton).
- Windows installer (PowerShell script + the converter bundled as an .exe) and running the data converter on Windows.
- Sound: FMOD Engine could be added later as a repository secret (download in the workflow, never committed).
- Ask Deck to make `package.sh` keep `.github/` and `dev/windows/`.
