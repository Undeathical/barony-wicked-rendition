# Review wip-o: deck-wip 0028 (WR join tag, class clamps, misc fixes)

Setup results
- 0001-0027 on origin/deck-wip:dev/wip/ are byte-identical to wip-patches-n/ (none changed).
- 0028 (dev/wip/0028-Fixes-from-Cloud-s-review-of-0026-0027-WR-join-tag-W.patch) extracted to /tmp/claude-0/s/583682803258/scratchpad/p28/0028.patch and applied to wip-n with `am --keep-cr`: clean, HEAD 57e146fd.
- dev/wip/project/villages-notice-board.diff: `git apply --check` against origin/main tools/villages.py: OK.
- Not built or run (no toolchain/game here). Everything below is from reading code.

## Claim verdicts
- C1 JOIN WR tag: VERIFIED for the write/parse/refusal mechanics (details below); two design caveats (F1, F2), one unrelated hardening finding (F3).
- C2 loadGame clamp: VERIFIED as written, but clamp target is wrong semantically (F4).
- C4 kit block early return: VERIFIED. `!isLocalPlayer && multiplayer==CLIENT && intro==false` is the exact negation of the old condition and the same test every vanilla class block uses (charclass.cpp:870, 964, ...). The bare `{ }` block that follows is legal. The return skips only the common tail (BFG challenge item, isLocalPlayer-gated addSpell/alchemy), which vanilla classes skip identically on remote players.
- C5 pact for own MP only: VERIFIED. wicked.cpp wrRestSlice: followers use mpPart (no Warlock bonus), player uses mpSelf. `client_classes[i]` is the resting player's own class.
- B2 "Read sign" for 1211: VERIFIED at the two sites (player.cpp:3533 tooltipInRange, :4272 setTooltipActive). Incomplete in sibling sites (F5, low). Host-side createDialogueTooltip for remote players is correct and does NOT create a local tooltip (details below); one packet-size hazard (F6).
- B3 board read reset per generation: VERIFIED. wrLevelGeneration is declared at wicked.cpp:1883 (earlier in the same TU, bumped in livingWorldReset :2586), static readGeneration resets all readUid.
- B4 "The village's reward": VERIFIED; no other occurrence of "elder's reward" in the engine tree (only in old mailbox review files).
- v<25 loader: VERIFIED. files.cpp case 13 sets -1 for editorVersion < 25; the existing >=25 / <32 branch already sets -1 (files.cpp:2894), so all versions now yield -1 unless v>=32 reads it. Default skill[6]==0 would otherwise mean "destroyed unless wall to the east" (actgeneral.cpp:2441). No regression seen for vanilla maps (the old path left 0 for them, which was the bug).

## JOIN path deep check
1. Client builders: exactly ONE place builds the JOIN packet, MainMenu.cpp sendJoinRequest() (:12830). It is shared by LAN/direct IP, Steam lobby and EOS lobby (they only differ in how sendPacket routes). The other "JOIN" in net.cpp:1639 is the host->client "new player" notice (different layout; its data[5] class is Uint8 and read at MainMenu.cpp:12171 with the new clamp). Bytes 69-72 are written and len=73. Prior layout: 0-3 "JOIN", 4-35 name, 36-39 class, 40-43 sex, 44-47 race/appearance, 48-55 VERSION (stringCopy with dest_size 8; VERSION is "v5.0.2", 7 bytes incl NUL), 56 index, 57-60 map seed, 61-64 save key, 65-68 lobby key. Nothing used 69-72. net_packet is SDLNet_AllocPacket(512) (NET_PACKET_SIZE 512), so 73 bytes fits.
2. Host parse: single site, lobbyPlayerJoinRequest (net.cpp:1526), called from handlePacketsAsServer (MainMenu.cpp:12062) for direct, Steam and EOS alike. Ordering: VERSION strcmp -> `net_packet->len < 73 ||` short-circuits before the memcmp/Read16 so data[69..72] is never read from a short packet. The refusal sets result = MAXPLAYERS+1, the same code as the existing version mismatch, and then runs the shared error block (HELO + code, sendPacketSafe for direct, P2P failure resend for Steam/EOS; createReadyStone is guarded by playerNum range). Client shows Language 1379 "Game version mismatch." (MainMenu.cpp:12518). Same handling as the stock mismatch. Steam/EOS/direct all set net_packet->len from the received length (MainMenu.cpp:11993; eos.cpp:1545; UDP_Recv).
3. Endianness: both sides use SDLNet_Write16 / SDLNet_Read16 (big-endian); "WR" is raw bytes. Consistent.
4. Bypass: no separate join path exists. Host's own local players never go through JOIN; their class comes from local menu code. There is no mid-game JOIN. The only network-supplied class/race writers are the ones listed in item 5-7. The clamp is therefore defence in depth, not the only gate for JOIN.
5. Clamp semantics: see F1.
6. Lobby class change: the host learns a client's later class change via 'PLYR' (MainMenu.cpp:11783), data[37]; it IS clamped (:11800). It forwards the raw packet to other clients before clamping, but each client clamps at :12210 (client PLYR) so nothing unclamped is consumed. SCRC (net.cpp:6278) is a host->client script class set; clamped (Uint8 so max(0) is redundant).
7. Other received indices missing a clamp: race and appearance (F3).

## Findings

### F1 LOW-MEDIUM (design): out-of-range class is clamped to NUMCLASSES-1 = Warlock instead of refused or defaulted
- net.cpp:1621, net.cpp:6281, MainMenu.cpp:11800/12171/12210/12565 (all `std::min<int>(NUMCLASSES - 1, ...)`).
- Scenario: a modded/newer WR client (same protocol 2 tag, e.g. class table extended to 34) joins. The host quietly makes it Warlock and runs the Warlock kit and MP pact. The client's own table says class 32 and the two sides disagree on kit, tooltips and rest rules. Negative values go to 0 (Barbarian) but too-high go to 31, an inconsistent rule.
- Fix: in lobbyPlayerJoinRequest reject (result = MAXPLAYERS+1) when the class is >= NUMCLASSES; in the other readers fall back to CLASS_BARBARIAN rather than clamp to the top. Same pattern for all seven sites via a tiny helper, e.g. `static int wrSafeClass(int c) { return (c >= 0 && c < NUMCLASSES) ? c : CLASS_BARBARIAN; }`.

### F2 LOW (asymmetry, info): the gate is one-way
- net.cpp:1535 checks only on the host. A v0.4.1 client joining a v0.4.0 host (which ignores bytes 69+ and never checks) is accepted, then class 30/31 hits the old host's unclamped class tables (this is review-deck-wip-11-classes F1). VERSION is still "v5.0.2" (game.hpp:28), so nothing stops it. Deck's claim only covers refusal of old *clients* by new hosts, which is true. If old hosts must refuse new clients, the VERSION string (<= 7 chars incl. check at net.cpp:1530) would have to change, which is out of scope for engine-only patches; note it in the release notes (do not host with 0.4.0 when clients have 0.4.1).
- Also the refusal text is the generic "Game version mismatch." (Language 1379) for vanilla/other-WR; acceptable, but players of vanilla Barony will see the WR lobby in Steam/EOS lists and get that message.

### F3 LOW (pre-existing, not a regression): network race/appearance are unvalidated, same read sites as the class clamps
- net.cpp:1624-1625, MainMenu.cpp:11803-11804, :12174, :12213-12214, :12568-12569: `stats->playerRace = raw & 0xFF; stat_appearance = (raw >> 8) & 0xFF`; NUMRACES is 18 / NUMPLAYABLERACES 14.
- Scenario: a peer sends race 200. Host stores it; consumers index by it, e.g. `Language::get(3161 + playerRace)` (menu.cpp:4716) and per-race tables (`limbs[...]` [NUMMONSTERS=MAX_MONSTER], actplayer.cpp:7303). Since the 0028 gate only checks a tag, a hostile client can still send any value. Not introduced by this patch; since the patch touches all five reads, adding a race check here is cheap.
- Fix: validate against the playable list (reject in lobbyPlayerJoinRequest, default RACE_HUMAN in the others) and clamp appearance per race.

### F4 LOW: loadGame clamp turns an unknown class in a save into Warlock
- scores.cpp:6490: `client_classes[statsPlayer] = std::min<int>(NUMCLASSES - 1, std::max<int>(0, info.players[player].char_class))`.
- Scenario: a save from a newer build with class 33 loads as Warlock but the stats/items come from the save, so the Warlock pact (wrRestSlice) and Warlock-only checks apply to a character that is not a Warlock. char_class is Uint32 (scores.hpp:491), so values > INT_MAX go to 0 and others to 31: inconsistent.
- Fix: same helper as F1 (fall back to CLASS_BARBARIAN), or refuse the load with a message.

### F5 LOW: signpost interaction only partly wired for sprite 1211
- Wired: player.cpp:3533 and :4272. Not wired: interface.cpp:28897 (callout object name), :29441 (callout type), :32037 (hover interact text), mod_tools.cpp:8052, clickdescription.cpp:326, all `sprite == 991` only.
- Scenario: the board shows "Read sign" but the gamepad/callout/click-description paths treat it as plain decoration (no name, no callout), unlike a vanilla sign.
- Fix: share one helper `isSignSprite(s)` (991 or 1211) in those sites, or accept as cosmetic.

### F6 MEDIUM-LOW (latent, newly reachable): BUBL packet length is unbounded relative to net_packet (512 bytes)
- GameUI.cpp:41818-41835 createDialogueTooltip (SERVER, remote player): `char buf[1024]` filled via vsnprintf (up to 1023), then `strcpy(&net_packet->data[9], buf); net_packet->len = 9 + strlen(buf) + 1;` into a 512-byte net_packet->data (net_packet is SDLNet_AllocPacket(512)). Anything over ~502 bytes overflows the heap on the host. Vanilla texts are short so it was latent.
- Newly reachable by 0028: wicked.cpp:2995 (wrSay) and :3330 (dialogue choice) now call it for remote players with text taken from data/wr_dialogue.json (node.text, choice text; no length cap in the loader, wicked.cpp:3180-3190). Shipped file max is 87 bytes, so no problem today, but a user-edited/modded JSON (the feature's selling point) with a >502 byte line crashes or corrupts the host the first time a remote client talks to that NPC. Local-only before.
- Fix: in createDialogueTooltip cap `buf` to NET_PACKET_SIZE - 10 before the strcpy (`strncpy(..., 400)` plus NUL) or clamp in the WR JSON loader (truncate node.text/choice.text to ~300 bytes with a printlog).

### F7 INFO: B2 host-side tooltip is correct, one note
- createDialogueTooltip returns right after sending BUBL when `multiplayer == SERVER && player.playernum != clientnum`, so there is no stray host-screen tooltip for remote players; the host's own player (playernum == clientnum) falls through to the local path. The BUBL client handler (net.cpp:6341) calls createDialogueTooltip on players[clientnum] with the board uid / the player's own entity uid; both entities exist client-side (same as sign 991). % signs are doubled by messageSanitizePercentSign on the host before sending, and the receiver passes the text as `msg` with no further args, so no format-string issue.
- Note: gate `isLocalPlayer() || multiplayer == SERVER`. If Barony hybrid host splitscreen is used (a local non-clientnum player on a SERVER), vanilla createDialogueTooltip would send BUBL to net_clients[playernum-1] for a local player, which is wrong, but that is the vanilla function's behaviour for all callers (actgeneral.cpp:2606 etc.) and not specific to this patch.

## Not verified
- Compilation (game.hpp defines WR_NET_PROTOCOL before NUMCLASSES; MainMenu.hpp and net.cpp include game.hpp, so it should link) and live behaviour of any of the above.
