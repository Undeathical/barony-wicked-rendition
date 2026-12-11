#!/bin/bash
# Usage: tests/run-floor.sh <startfloor> <route mask> [seconds] — starts a quick run in nested gamescope,
# screenshots it to tests/shot-<floor>-<mask>.png and copies the log to tests/log-<floor>-<mask>.txt
set -u
FLOOR=$1; MASK=$2; SECS=${3:-45}
HERE=$(cd "$(dirname "$0")" && pwd)
RT=$HOME/.local/share/Steam/steamapps/common/SteamLinuxRuntime_sniper
if [ -n "${WR_TEST_LOADSAVE:-}" ]; then printf "%b" "${WR_EXTRA_CMDS:-}" > "$HERE/autoexec.cfg"; else printf "/startfloor %s\n/wr_route %s\n%b" "$FLOOR" "$MASK" "${WR_EXTRA_CMDS:-}" > "$HERE/autoexec.cfg"; fi
cat > "$HERE/launch.sh" <<EOS
#!/bin/bash
cd ${GAME_DIR:-$HOME/Games/BaronyWR} && WR_TEST_SUMMON=${WR_TEST_SUMMON:-} WR_TEST_ITEMS=${WR_TEST_ITEMS:-} WR_TEST_EQUIP=${WR_TEST_EQUIP:-} WR_TEST_WARP=${WR_TEST_WARP:-} WR_TEST_MOUNT=${WR_TEST_MOUNT:-} WR_TEST_HURT=${WR_TEST_HURT:-} WR_TEST_HEARTBEAT=${WR_TEST_HEARTBEAT:-} WR_TEST_SHOP=${WR_TEST_SHOP:-} WR_TEST_EFFECTS=${WR_TEST_EFFECTS:-} WR_TEST_KILL=${WR_TEST_KILL:-} WR_TEST_LIVING=${WR_TEST_LIVING:-} WR_TEST_TELEPORT=${WR_TEST_TELEPORT:-} WR_TEST_LOADSAVE=${WR_TEST_LOADSAVE:-} WR_TEST_ATTACK=${WR_TEST_ATTACK:-} WR_TEST_LOCKPICK=${WR_TEST_LOCKPICK:-} WR_TEST_PERSUADE=${WR_TEST_PERSUADE:-} WR_TEST_QUEST=${WR_TEST_QUEST:-} WR_TEST_REST=${WR_TEST_REST:-} WR_TEST_TOWN=${WR_TEST_TOWN:-} WR_TEST_RENOWN=${WR_TEST_RENOWN:-} WR_TEST_FEAT=${WR_TEST_FEAT:-} WR_TEST_DIALOGUE=${WR_TEST_DIALOGUE:-} WR_TEST_BOARD=${WR_TEST_BOARD:-} WR_TEST_KIT=${WR_TEST_KIT:-} WR_TEST_MODELCACHE=${WR_TEST_MODELCACHE:-} WR_TEST_LOADMOD=${WR_TEST_LOADMOD:-} WR_TEST_CONJURE=${WR_TEST_CONJURE:-} WR_AUTOEXEC=$HERE/autoexec.cfg exec $RT/run -- ./barony.x86_64 $( [ -n "${WR_TEST_LOADSAVE:-}" ] || echo -quickstart=${WR_TEST_CLASS:-Barbarian}) $( [ -n "${WR_TEST_SOUND:-}" ] || echo -nosound)
EOS
chmod +x "$HERE/launch.sh"
rm -f /tmp/gamescope.png
gamescope -W 1280 -H 800 -w 1280 -h 800 -- "$HERE/launch.sh" > "$HERE/gamescope.log" 2>&1 &
GS=$!
sleep "$SECS"
DISPLAY=:1 xprop -root -f GAMESCOPECTRL_REQUEST_SCREENSHOT 32c -set GAMESCOPECTRL_REQUEST_SCREENSHOT 1 2>/dev/null
sleep 3
cp /tmp/gamescope.png "$HERE/shot-$FLOOR-$MASK.png" 2>/dev/null
kill $GS 2>/dev/null; sleep 3; kill -9 $GS 2>/dev/null
cp "${WR_USER_DIR:-$HOME/.barony-wr}/log.txt" "$HERE/log-$FLOOR-$MASK.txt"
grep -E '\[WR\]|error|Error|could not|failed|LoadMap|SUBMAP GENERATOR\] Found map lv (lastmine|burg|tundra|catacombs)00|generating|level of set' "$HERE/log-$FLOOR-$MASK.txt" | grep -v 'libpng' | head -40
