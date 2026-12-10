# Review wip-h: deck-wip 0020 (feats offer resend, empty slot)

Setup: 0001-0019 on origin/deck-wip are byte-identical to wip-patches-e/ (cmp, all 19 same). 0020 extracted to
wip-patches-e/ and applied in wip-e with `am --keep-cr` (clean). Also present on the branch: dev/wip/README.md (not a patch).

## Claim verdicts
- N1: TRUE for every host-side path where an open offer is reset while the client is connected.
  Reset/assign sites of wrFeatOffers[p] (src/wicked.cpp):
  - 3992 stale pick: now sends (3993). 3999 successful pick: sends (4000). featTick pending<=0 (4050): sends.
  - featTick floor change goes through chooseFeat(p,0), so it is covered by the two sends above.
  - 4044 client_disconnected reset: no send, correct (slot is gone; the clientsNow change on rejoin triggers a send).
  - 4120 featsNewGame: no send. Healed by the wrLevelGeneration bump and the 15 s resend (4079). Fine.
  - 4168 is client-local (the client clears its own copy when it sends WRFC). 4023 and 4139 only read.
  - 15 s resend (4076-4079) now runs unconditionally for p=1..MAXPLAYERS-1, not only on clientsNow change.
- N2: TRUE. Condition `feat<0 && featsPending>0 && options[0]>=0`. options[0] is always filled when an offer exists
  (pool fill is sequential, featTick ~4065), so an empty slot is only slots 1/2 when fewer than 3 feats remain.
  "No offer at all" (options[0]<0) correctly falls through to the stale path: clears an already-empty offer, sends one
  harmless WRFO, tells "There's no feat waiting".

## Questions asked
- wrFeatSendOffer safe? Yes. Guarded by multiplayer==SERVER, player>0, !isLocalPlayer, !client_disconnected.
  Single player (SINGLE) and CLIENT: no-op. Host slot 0 and split-screen locals: skipped. players[] is a fixed
  array and player<MAXPLAYERS at all call sites. It reuses the shared net_packet, but sends are sequential. OK.
- featTick pending<=0 spam? No. It sends only when `o.options[0]>=0` and clears the offer, so once per clear.
- Regression? None found. Only Low items below.

## Findings
1. LOW, src/wicked.cpp:4079 (+ net.cpp:6614): resend can resurrect a just-cleared client copy.
   `for ( int p = 1; ... ) { wrFeatSendOffer(p); }` runs every 15 s. Scenario: a client types /feat N (client copy cleared
   at 4168, WRFC in flight, ~100 ms) and a 15 s WRFO with the still-valid offer arrives first. The client copy is repopulated
   and a second /feat sends a second WRFC. The host has already cleared, so chooseFeatId says "That feat isn't on offer
   any more" (4031). Harmless, and the host's follow-up empty WRFO (4000) cleans up. Optional fix: none needed.
2. LOW, src/wicked.cpp:4031 (chooseFeatId, host rejects a WRFC): no resend. A client whose WRFC is rejected (feat no
   longer offered) already cleared its copy at 4168 and stays empty until the next 15 s resend. Fix: call
   wrFeatSendOffer(player) before the "isn't on offer any more" tell.
3. LOW, src/wicked.cpp:4156-4161 (client /feat): empty slot on the client prints "There's no feat waiting to be chosen."
   even when another slot is valid, so the client sees different wording than the N2 host message. Fix: if
   options[0]>=0 and feat<0 print "That choice is empty; pick one of the feats listed."
4. LOW, ordering: chooseFeat sends an empty WRFO (4000) and, one second later, wrFeatAnnounce sends the next offer
   (3940). sendPacketSafe is not strictly ordered across retransmits, so a retransmitted empty WRFO could land after the new offer.
   Healed within 15 s by the resend. No fix needed.

No medium or high findings.
