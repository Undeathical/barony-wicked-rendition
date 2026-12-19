# Review: deck-wip 0025, 0026 and project villages.py patch (board)

Tree: wip-e (0001-0024 + 0025 + 0026 applied cleanly). No game data (maps, minetown.lmp, burg25 etc.) is available
in the cloud container, so nothing was built, run or checked against real maps.

## Confirmed findings

### M1 [medium, delivery] project patch is a whole-file "create" and does not apply to origin/main
dev/wip/project/0001-villages.py-a-notice-board-signpost-in-the-plaza.patch:15-16
    new file mode 100644 / --- /dev/null / @@ -0,0 +1,190 @@
origin/main already has tools/villages.py (commit 9b988ff). `git apply --check` on a checkout of origin/main:
"error: tools/villages.py: already exists in working directory". Diffing the patch's content against main shows the
real change is only 3 hunks (DECORATION/SIGNPOST_MODEL constant, str handling in _entity, the board entity line).
Scenario: the owner or Cloud runs `git am` on the project patch -> fails; a forced apply would overwrite the file.
Fix: regenerate against main's tools/villages.py (git format-patch from a branch based on origin/main) so it is a
3-hunk modification.

### M2 [low, correctness/UX] board tooltip says "Inspect"; remote clients never see the bubble
src/player.cpp:4270-4280 (interactText for actFloorDecoration: "Read sign" only when sprite == 991, else "Inspect")
src/wicked.cpp wrSay: `if ( players[player] && players[player]->isLocalPlayer() && who )`
Scenario: the board is sprite 1211, so the world tooltip reads "Inspect". On a dedicated/hosted game, a remote
client only gets the chat line from messagePlayer, no signpost bubble (createDialogueTooltip on the server sends BUBL
to clients when `player.playernum != clientnum`, but wrSay never calls it for non-local players). Pre-existing for
NPCs, but vanilla signposts (actgeneral.cpp:2605-2668) call createDialogueTooltip for any player i.
Fix: in wrSay drop the isLocalPlayer() guard for the board case (createDialogueTooltip already handles remote via
BUBL), and optionally use Language 4025 for sprite 1211 in player.cpp.

### M3 [low] static per-player state in onBoardUse is not reset on level change / new game
src/wicked.cpp (WR::onBoardUse) `static Uint32 readUid[MAXPLAYERS], readAt[MAXPLAYERS]`
Scenario: read board at ticks T, take stairs within 8 s, arrive on a level where an entity with the same uid is a
board (uids are per-level and restart): the first read there is treated as the second read and takes the quest
without showing the posting. Needs a village at the same uid within 8 s, so rare.
Fix: also store wrLevelGeneration with the read and compare, as the dialogue sessions do (ses.generation).

### M4 [low, cosmetic] quest completion text names the elder
src/wicked.cpp questOnKill: "The elder's reward: %d gold and a potion." Taken from the board it is still the elder
(village whose elder died). Fix: "The village's reward".

## Checked and found OK (no action)
- Text packing: maps.cpp injection writes "$wr_" / "boar" / "d\0\0\0" little-endian into skill[8..10]; actFloorDecoration
  reads `(skill[i] >> (c*8)) & 0xFF` for i=8..59 skipping 28 -> same order/endianness; buf = "$wr_board", key parse
  stops at ' ', '\n', '\r', '\0' only ('_' is not a separator) -> key == "wr_board". Test code compares skill[8] to the
  same constant correctly.
- "Untexted" = skill[8]==0; every vanilla text sign has nonzero skill[8] (text or "$key"), so only a sign whose text
  begins with NUL could be misread. Text limit (52 words minus index 28) is untouched: only skill[8..10] written, and
  only when skill[8]==0.
- Server/client determinism: injection is in assignActions, run on both sides (net.cpp:2447, game.cpp, menu.cpp), uses
  no uid, rng or ordering; entity rotation (map_rng when rot==-1) is above it and rot is 0 in v24 so no rng consumed.
- Click path to server: client's UNCLICKABLE is computed in the same assignActions after the injection, so the board
  is selectable on clients; actFloorDecoration returns early for CLIENT (actgeneral.cpp ~2435) and the server handles
  client_selected[i]/inrange[i], so a client click reaches onBoardUse(i) via the normal interact packet. The client sees
  the messagePlayer text (sent by the server).
- floorDecorationDestroyIfNoWall = -1 is inside the untexted-1211 branch only. No other decoration is touched.
- wrSay null safety: `who && who->getStats()` guards the name; createDialogueTooltip/updateWorldCoordinates use only
  parentEnt->x/y/z; dialogueDropOther uses npc->getUID(); wrElderQuest only uses villager for `c != villager` and
  passing to wrSay. No getStats() deref on the board.
- Quest farming: both paths use the same global per-player wrQuests slot; with q.type >= 0 both just show progress, so
  no two quests and no double take. Board second read is gated on q.type < 0. Board is repeatable after completion
  (as the elder already is); reward unchanged. Two players: statics are indexed by player, each has their own quest;
  split-screen uses the local index i of selectedEntity[i], so no cross talk.
- villages.py: board at (W//2+3, H-3), plaza villagers at (cx-2,cy),(cx+2,cy-1),(W-4,H-4),(cx,cy+2), table/chairs at
  y=H-4 x=2..4, fountain at (cx,H-5): no coordinate collides for any W>=11 (x differs by >=1 or y differs). Houses end
  at y=6 (torches y=7), so the board at y=H-3 clears them while H>=11. Deterministic (no random). The same function
  builds all three villages (burg25, tundra11, farm11), so every variant gets the board. For v24 templates the "s" and
  "destroy" fields are not in prop_layout and are silently skipped (engine injection covers it); for v25/26 text is
  packed and engine injection is skipped (text nonzero), destroy absent until v32 and the loader sets -1 for v25..31.
  Both work. The 0025 patch is test-only (env-gated).

## Possible / unverified
U1 [medium?] Other v24 floor decorations: src/files.cpp:2877-2899, case 13 only reads DestroyIfNoWall when
   editorVersion >= 32 and sets -1 only inside `if (editorVersion >= 25)`; for v<25 the field stays 0 = "needs a wall to
   the east" and actFloorDecoration deletes the decoration if that tile has no wall. 0026 fixes this just for the board.
   If any WR (v24) room contains another sprite-127 decoration, it vanishes. Deck's claim about 1211 is not verified by me
   (no map data here). Fix: add `else { entity->floorDecorationDestroyIfNoWall = -1; }` for editorVersion < 25 in files.cpp
   (then the maps.cpp line becomes redundant).
U2 [low] "Only village boards are untexted 1211" is unverifiable here. Custom/workshop maps with an untexted v32+ 1211
   (destroy field author-set) would also turn into a board and have destroy forced to -1. Safer test: also require
   editorVersion < 25 (not available in assignActions), or mark the board with a distinct model/rot in villages.py
   instead of untexted 1211. Low impact.
U3 [low] Editor: the editor does not call assignActions, so it shows the board as a plain untexted decoration and
   re-saves it with destroy=0 (v24 default) and no text; the game still recognises it, so the round trip is harmless.
U4 [low] villages.py small templates: if H < 11 the board row (H-3) could meet the house torches (y=7) and for W=11
   the two 5-wide houses (x 2..6 and 4..8) already overlap; pre-existing, depends on actual template sizes (not
   available here).
