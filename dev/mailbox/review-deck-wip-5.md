# Review wip-f: deck-wip 0018 (feat review fixes)
0001-0017 on origin/deck-wip are byte-identical to wip-patches-e. 0018 applied cleanly. Not built or run.
Line numbers are wip-e HEAD.

## Claims
- V1+V6 verified OK (with caveat F1). net.cpp:6978 compares address.host and address.port with net_clients[player-1]; both come from the same packet representation, so byte order is consistent. WRFC carries the feat id; chooseFeatId (wicked.cpp:3999) matches it against the current offer. An unknown id gets "isn't on offer". The 255 and -1 cases cannot match because feat>=0 is required.
- V1 WRFO verified OK. wicked.cpp:3935 sends it from wrFeatAnnounce, only when SERVER, player>0, not local and not disconnected. Local split-screen players read the host array directly. Client handler net.cpp:6613 bounds player and maps ids >=FEAT_COUNT to -1. See F1, F6.
- V2 partly OK, see F4.
- V3 OK for player 1 only (`/feat` alone prints offer from wrFeatOffers[clientnum]); see F1 for stale data on clients.
- V4 OK. featTick returns early on CLIENT (wicked.cpp:4021), so only the host heals. modHP -> setHP sends UPHP to remote owners (entity.cpp:3275), so there is no double application. The timer is global (ticks%300) but heals per player. Dead players (HP<=0) and players with no entity are skipped. See F3 and F5.
- V5 OK. The mask bit is set when a client connects or leaves, and the periodic 15 s resend backs it up (wicked.cpp:4050).
- V7 OK. AC() shapeshift early return adds +2 (entity.cpp:17904). The main path still adds it at 17949, with no double count since the early return skips it. The early return also skips kitACBonus (pre-existing, not new).
- V11 OK. wrFeatTell is a single call.

## Findings
F1 Medium - wicked.cpp:4025-4040,4013, net.cpp:6613. The WRFO is only sent once, at announce time, and only to the then-connected client. A client who (re)joins a slot with an outstanding offer never gets it. Offers also persist across disconnect: the `continue` at wicked.cpp:4025 skips disconnected slots without clearing them.
  Scenario: P2 leaves with an offer pending, or reconnects, or a new client takes slot 2 on the same floor. Offer o.options[0]>=0 and o.floor==currentlevel, so no re-announce and no WRFO. The client's cache is empty, so `/feat N` prints "no feat waiting" (before 0018 `/feat 1` worked blind), and it is auto-given option 0 on the next floor. If it is a new occupant, option 0 comes from the previous player's pool.
  Fix: in the dirty/clients-changed branch (4050) re-send WRFO for every connected remote client with a pending offer (or clear offers of disconnected slots and re-roll). Clear the offer when slot p is disconnected.
F2 Medium - wicked.cpp:4030,3977. Stale-offer spam. chooseFeat on failure ("hasFeat(...)" path) tells the player and returns WITHOUT clearing o. featTick calls chooseFeat(p,0) every tick once o.floor!=currentlevel. If option 0 is one the player already has (reachable via the F1 inherited slot offer), it prints "There's no feat waiting to be chosen." 50 times a second and never re-offers.
  Fix: reset o = WRFeatOffer() in chooseFeat's failure branch, or in featTick when the auto-pick fails.
F3 Low/Med - wicked.cpp:4059-4070, game.cpp:947,5324. Durable runs from livingWorldTick(), called every gameLogic. `ticks` is incremented unconditionally, including while gamePaused, and there is no gamePaused guard. In single-player with the game paused, Durable (and the offer/auto-pick logic) keeps running: 1 HP / 6 s of free regen on the pause menu.
  Fix: guard the Durable block with !gamePaused (or use the same gating as the other regen).
F4 Low - wicked.cpp:4101-4104. `/feat N P`: invalid P (0, 9, text, non-local, disconnected-local) silently falls back to `who = clientnum`, so the pick is applied to player 1 instead of being rejected. No disconnected check. On a CLIENT, `who` is ignored (always clientnum). That is fine if clients cannot split-screen, but I did not verify that. `/feat` alone with P ignores P and shows player 1's offer.
  Fix: if argc>=3 and P is invalid, print an error and return.
F5 Low - wicked.cpp:4066. Durable requires HUNGER>250 but ignores `!(svFlags&SV_FLAG_HUNGER)` / MFLAG_DISABLEHUNGER. With hunger off, HUNGER is frozen at its old value (entity.cpp:4786-4793 only floors it at 100), so a player frozen at <=250 never gets Durable. Automaton players' HUNGER is not a food meter (entity.cpp:4845 playerAutomaton), so the condition is arbitrary for them. Suggested: treat hunger-off as fed; exempt or special-case Automaton. Lunatic/other special modes: not checked (unverified).
F6 Low - wicked.cpp:4116, 4013. Client `/feat` clamps the option: `/feat 9`, `/feat 0` and `/feat abc` become option 3, 1 and 1, silently choosing a feat on a typo. Previously the host rejected out-of-range. The client cache is also never cleared on pick/floor change (host resets o but sends no WRFO clear), so `/feat` alone on a client lists a stale offer after a pick. A stale WRFC is harmless: the host rejects it with "isn't on offer any more". Fix: reject out-of-range input; send WRFO with 255s on pick or clear.
F7 Low - net.cpp:6613 WRFO handler has no len check and does not verify data[4]==clientnum. Harmless in practice (host only sends the owner's offer), but with len<8 stale buffer bytes are read.

## Possible / unverified
- Whether the WRFO sent right at join arrives before or after the client's level-load resets its state; only an issue if the client clears wrFeatOffers (featsNewGame) after receipt. A client-side featsNewGame call was not found, so there is probably no clear.
- WRFC has no length check (reads data[5] regardless of len). Safe because the buffer is large; stale byte only if a malformed packet arrives from the real client address.
- 0016/0017 behaviour: 0018 touches only entity.cpp (AC, healring), net.cpp, wicked.cpp, wicked.hpp. Nothing from 0016 (sell price, renown WRRP sync, villagers) is changed, so no regression found. The healring removal reverts the 0017 Durable (+1 healring) in getHealringFromEffects.
