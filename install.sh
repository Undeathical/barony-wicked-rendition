#!/bin/bash
# Barony: Wicked Rendition — installer (Linux / Steam Deck)
#
# Builds the game folder from YOUR copy of Barony and YOUR Workshop download of Wicked Rendition; nothing of
# Barony's or WR's is included in this package. Re-run it any time (after a game or mod update, or after
# subscribing to another supported mod) to rebuild.
#
#   ./install.sh                 install to ~/Games/BaronyWR
#   INSTALL_DIR=/path ./install.sh
#   ./install.sh --uninstall     remove the game folder, the desktop entry and the user folder (asks first)
set -euo pipefail

HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
INSTALL_DIR="${INSTALL_DIR:-$HOME/Games/BaronyWR}"
USER_DIR="${WR_USER_DIR:-$HOME/.barony-wr}"   # the game reads WR_USER_DIR too
DESKTOP_FILE="${DESKTOP_FILE:-$HOME/.local/share/applications/barony-wicked-rendition.desktop}"
WR_ID=1828792406

say() { printf '%s\n' "$*"; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

if [ "${1:-}" = "--uninstall" ]; then
    say "This removes $INSTALL_DIR and its desktop entry (you'll be asked separately about your saves)."
    read -r -p "Continue? [y/N] " ans
    [ "$ans" = "y" ] || [ "$ans" = "Y" ] || exit 0
    rm -rf -- "$INSTALL_DIR" "$DESKTOP_FILE"
    read -r -p "Also delete your saves and settings in $USER_DIR? [y/N] " ans
    if [ "$ans" = "y" ] || [ "$ans" = "Y" ]; then rm -rf -- "$USER_DIR"; fi
    say "Uninstalled. Barony itself was not touched."
    exit 0
fi

# ---- find Steam libraries -------------------------------------------------------------------------------
STEAM_DIR="${STEAM_DIR:-}"
if [ -z "$STEAM_DIR" ]; then
    for d in "$HOME/.local/share/Steam" "$HOME/.steam/steam" "$HOME/.var/app/com.valvesoftware.Steam/.local/share/Steam"; do
        if [ -f "$d/steamapps/libraryfolders.vdf" ]; then STEAM_DIR="$d"; break; fi
    done
fi
[ -n "$STEAM_DIR" ] || die "Steam not found. Set STEAM_DIR=/path/to/Steam and run again."

LIBS=("$STEAM_DIR")
while IFS= read -r p; do LIBS+=("$p"); done < <(sed -n 's/^[[:space:]]*"path"[[:space:]]*"\(.*\)"/\1/p' "$STEAM_DIR/steamapps/libraryfolders.vdf")

find_in_libs() { # $1 = path under the library; prints the first match
    local lib
    for lib in "${LIBS[@]}"; do
        if [ -e "$lib/$1" ]; then printf '%s\n' "$lib/$1"; return 0; fi
    done
    return 1
}

BARONY_DIR="${BARONY_DIR:-$(find_in_libs steamapps/common/Barony || true)}"
[ -n "$BARONY_DIR" ] && [ -f "$BARONY_DIR/barony.x86_64" ] || die "Barony (Linux version) not found in your Steam libraries.
Install Barony from Steam (with Proton turned OFF for it) and run this again."

WORKSHOP_DIR="${BARONY_WORKSHOP_DIR:-}"
if [ -z "$WORKSHOP_DIR" ]; then
    wr="$(find_in_libs "steamapps/workshop/content/371970/$WR_ID" || true)"
    [ -n "$wr" ] && WORKSHOP_DIR="$(dirname "$wr")"
fi
[ -n "$WORKSHOP_DIR" ] && [ -d "$WORKSHOP_DIR/$WR_ID/maps" ] || die "The Wicked Rendition Workshop mod isn't downloaded.
Subscribe to it on the Steam Workshop:
  https://steamcommunity.com/sharedfiles/filedetails/?id=$WR_ID
let Steam finish downloading it, then run this again.
(Keep it DISABLED in the official game's Mods menu: on Barony 5 it crashes there. This package only reads its files.)"

RUNTIME="$(find_in_libs steamapps/common/SteamLinuxRuntime_sniper/run || true)"
if [ -z "$RUNTIME" ]; then
    say "NOTE: Steam Linux Runtime 3.0 (sniper) isn't installed. The game needs it."
    say "      Install it from Steam (it's free): steam://install/1628350  — then run this again."
    exit 1
fi

command -v python3 >/dev/null || die "python3 is needed (it's preinstalled on SteamOS and most Linux systems)."

say "Barony:            $BARONY_DIR"
say "Workshop mods:     $WORKSHOP_DIR"
say "Steam runtime:     $(dirname "$RUNTIME")"
say "Installing to:     $INSTALL_DIR"

# ---- game folder: links to Barony's files + our program ---------------------------------------------------
mkdir -p "$INSTALL_DIR"
for f in "$BARONY_DIR"/*; do
    name="$(basename "$f")"
    case "$name" in
        barony.x86_64|editor.x86_64|*.so|*.so.*) continue ;;   # our program and its libraries are used instead
    esac
    ln -sfn "$f" "$INSTALL_DIR/$name"
done
# Steam's library (DLC ownership check) and app id: from Barony's own install
ln -sfn "$BARONY_DIR/libsteam_api.so" "$INSTALL_DIR/libsteam_api.so"
ln -sfn "$BARONY_DIR/steam_appid.txt" "$INSTALL_DIR/steam_appid.txt"
install -m 755 "$HERE/bin/barony.x86_64" "$INSTALL_DIR/barony.x86_64"
rm -rf "$INSTALL_DIR/wr-libs"
cp -a "$HERE/bin/wr-libs" "$INSTALL_DIR/wr-libs"
# sound: Barony's own FMOD library (2.02), which our program is built against
if [ -e "$BARONY_DIR/libfmod.so.13" ]; then
    ln -sfn "$BARONY_DIR/libfmod.so.13" "$INSTALL_DIR/wr-libs/libfmod.so.13"
else
    echo "warning: Barony's libfmod.so.13 not found; the game will run without sound"
fi

cat > "$INSTALL_DIR/play.sh" <<EOS
#!/bin/bash
# Barony: Wicked Rendition. Runs inside Steam's "sniper" runtime, like the official game.
cd "\$(dirname "\$(readlink -f "\$0")")"
exec "$RUNTIME" -- ./barony.x86_64 "\$@"
EOS
chmod +x "$INSTALL_DIR/play.sh"

# old model caches may not match the new data
rm -f "$USER_DIR"/models*.cache

# ---- build the Wicked Rendition data from the player's own files ------------------------------------------
say "Building Wicked Rendition data (about a minute)..."
rm -rf "$INSTALL_DIR/wr-data.new"
BARONY_DIR="$BARONY_DIR" BARONY_WORKSHOP_DIR="$WORKSHOP_DIR" BARONY_WR_USER_DIR="$USER_DIR" \
    python3 -I "$HERE/tools/convert.py" "$INSTALL_DIR/wr-data.new"
rm -rf "$INSTALL_DIR/wr-data"
mv "$INSTALL_DIR/wr-data.new" "$INSTALL_DIR/wr-data"

# ---- desktop entry ---------------------------------------------------------------------------------------
mkdir -p "$(dirname "$DESKTOP_FILE")"
cat > "$DESKTOP_FILE" <<EOS
[Desktop Entry]
Type=Application
Name=Barony: Wicked Rendition
Comment=Barony with the Wicked Rendition mod, ported to Barony 5
Exec=$INSTALL_DIR/play.sh
Path=$INSTALL_DIR
Icon=$INSTALL_DIR/Barony_Icon256x256.png
Terminal=false
Categories=Game;
EOS

say ""
say "Done. Start it from your app menu (\"Barony: Wicked Rendition\") or run:"
say "  $INSTALL_DIR/play.sh"
say "Steam Deck Gaming Mode: in Desktop Mode, Steam > Add a Game > Add a Non-Steam Game > Browse > $INSTALL_DIR/play.sh"
