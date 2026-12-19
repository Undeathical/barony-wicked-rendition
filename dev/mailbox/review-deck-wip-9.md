# Review of deck-wip 0023 (v0.4.0 sweep fixes)

Setup: 0001-0022 on origin/deck-wip:dev/wip/ are byte-identical to scratchpad/sweep-patches/ (cmp, all 22). 0023 applied
cleanly with `am --keep-cr` in wip-e (commit 05fa2b82). It touches only src/net.cpp and src/wicked.cpp.

## Data file location
origin/deck-wip has NO patches/files/data/wr_dialogue.json. The only copy is dev/wip/wr_dialogue.json (changed in
e981e72, "+ 0023"). 0023 itself contains no data change. Nothing in tools/ or dev/ references wr_dialogue, so the
converter does not ship it yet. There was no second copy to diff.

## Per-claim verdicts
- S1: FALSE at this snapshot (see Data file location). The log-once part is true: wrDialogueLoaded is set before the open,
  so the "missing" line prints once.
- D1/F3: TRUE. PHYSFS_openRead with a 4 MB cap, applied (wicked.cpp:3050) before the allocation. The handle is closed on
  every path (the early return is only when the open failed). std::string is NUL-terminated, so c_str() is safe. IsObject
  checks are on the root, npcs, each npc and each node; choices must be arrays of objects. Caveats in W3 and W4.
- D2: TRUE. wrSay (2910) and the step-through tooltip (3233) both pass "%s". No other raw-text tooltip callers in wicked.cpp.
- D4/D5: PARTLY. A session records generation, and dialogueTick and dialogueTalk both drop it on a level change. Talking to
  a different NPC with a role that has no conversation does drop it, because the drop now precedes the `conv == end` return.
  But NOT for the innkeeper (W1), and not for non-villager NPCs.
- D3/D6/D9: TRUE at load. Rep is clamped to +-50, gold and flag values to +-100000. Flag names must be g./p., size 3..47, with
  no ';' or '='. An unknown give is cleared. flagsFromString's ';' check is vacuous (W5). Runtime `add` is not clamped (W2).
- D7: TRUE. flagsToString caps at 4000 bytes, skips entries that don't fit, counts them and logs once. See W6 for the
  consistency question.
- D10/D11 (data): TRUE in dev/wip/wr_dialogue.json. The paying choices (commoner "beg", guard "again_tip") carry give
  bread / torch. entry = [wary, first, again_tip, again]; again_tip has flag p.guard_tips flag_max 0 and its paying choice
  adds p.guard_tips 1, so the tip is offered once and then plain `again`. Not shipped (S1).
- F4: TRUE. WRRP and WRFT are sent with len=9 (wicked.cpp:4232, 4490), WRFC with len=6 (4552), so the new minimums match the senders.
- F6: TRUE for the two statics (lastCast at 2056, lastTry at 2837), which clear lazily when wrLevelGeneration changes. These
  are the only static UID-keyed maps in wicked.cpp. The innkeeper offerUid/offerExpires statics are not cleared (10 s expiry only).

## Data validation (script run on dev/wip/wr_dialogue.json)
No problems found. All `entry` ids and `next` ids exist. Actions are only quest or rumour. Gives are only bread or torch.
No node has more than 4 choices. All set/add keys are g./p. prefixed and under 48 chars. Every choice has a next or an action.

## Findings
- W1 [Medium] src/wicked.cpp:3395-3431 (villagerTalk). The innkeeper branch still `return true`s before
  WR::dialogueTalk (3433), so the D4 drop never runs. Scenario: the player picks an answer from the elder
  ("Here, 10 gold" style choice, ses.shown>=0) and clicks the innkeeper within 2 tiles. Tick (3283) still fires the pending
  answer 3 s later: gold is paid and the item given while the player thinks they are talking to the innkeeper. Clicking
  shopkeepers or non-WR NPCs does the same. Fix: add `WR::dialogueDrop(player, villager)` (reset the session when
  ses.npc != uid) right after the role check in villagerTalk, before the innkeeper branch. Optionally call it from the
  actmonster.cpp:4795 path for any NPC.
- W2 [Low] wicked.cpp:3297 `wrFlags[key] += kv.second` is unbounded at runtime. Loader clamps each add to +-100000 but a
  repeatable choice (e.g. p.charity add, if flag_max were loosened) overflows int after ~21k uses (signed UB). The
  save reader clamps to 1e6 only on reload. Fix: `v = clamp(v + add, -1000000, 1000000)`, and clamp set likewise.
- W3 [Low] wicked.cpp:3051-3053 PHYSFS_readBytes return unchecked. A short or failed read leaves trailing NULs (c_str() stops
  there, so parse is truncated or fails). A file >= 4 MB gives an empty buffer and logs "didn't parse". It fails safe but the
  log is misleading. Fix: check `== text.size()` and log "too large"/"read failed".
- W4 [Low] wicked.cpp:3054 `d.Parse(text.c_str())` is recursive. A 4 MB file of nested '[' can overflow the stack. Only
  a modder-supplied file could cause it. Fix: `d.Parse<rapidjson::kParseIterativeFlag>(...)`.
- W5 [Info] wicked.cpp:3199 `rec.find_first_of(";")`: rec is already split on ';', so the check is always true and does
  nothing. Loaded keys are not validated against the g./p. rule (harmless; keys are only ever looked up). Fix: drop it or validate the prefix.
- W6 [Low] wicked.cpp:3180-3184. The 4000-byte save cap is self-imposed. The loader (json.cpp:201, flagsFromString) has no
  string-size limit, so the two are consistent. Entries are visited in key order, so "g.*" survives and p3.* flags are
  dropped first. At ~60 bytes per flag the cap is ~65 flags, far above the current data (3 per-player flags). Only a note.
- W7 [Info] Not shipped: see Data file location. Until wr_dialogue.json is in patches/files/data/ (and wr-src/data if make_patches regenerates
  patches/), the release has no dialogue and every villager falls back to rumours or quest. This is silent apart from one log line.
