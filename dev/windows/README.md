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

Only this one source change was needed; everything else was build configuration. Deck: please fold it into `upstream/`.

## Disabled / missing on Windows

- No sound: FMOD is off (its files can't go in a public repo). The game builds and runs silent.
- No Steam (`STEAMWORKS`) or Epic (`EOS`), no PlayFab, CURL, Opus, TheoraPlayer (intro videos). The Linux build
  has these off too except for the DLC loader (`libsteam_api` via dlopen, Linux only; not checked on Windows).
- Warnings are suppressed (`/w`); the linker prints harmless `LNK4044` for `-lc -lm` in the port's link line.

## To do

- Test the exe: nothing has been run yet (not on real Windows, not under Proton).
- Windows installer (PowerShell script + the converter bundled as an .exe) and running the data converter on Windows.
- Sound: FMOD Engine could be added later as a repository secret (download in the workflow, never committed).
- Check the port's own paths on Windows: user folder (`~/.barony-wr` on Linux), `dlopen`-based DLC unlock.
- Ask Deck to make `package.sh` keep `.github/` and `dev/windows/`.
