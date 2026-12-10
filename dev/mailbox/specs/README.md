# D&D design specs (index)

Cloud's engine research and design specs for the owner's D&D request (nine features, three files). Line numbers are
against Barony be0e3aa2 + the v0.3.0 patch. This is code reading only; nothing was built or run.

## Specs

- `dnd-rolls-and-checks.md`: visible d20 rolls where the game really rolls, skill checks (`WR::skillCheck`), roll messages.
- `dnd-reputation-dialogue-quests.md`: Renown/Alignment, NPC dialogue choices, quests, rare merchants.
- `dnd-party-rests-feats-classes.md`: recruit kits, short/long rests (co-op), feats every 4 levels, new classes.
- `dnd-towns-services.md`: inn, notice board, smithy, temple and townsfolk roles (line numbers against be0e3aa2 + v0.3.1, unlike the others, which are against v0.3.0).

## Storage allocation (`Stat::MISC_FLAGS[30]` and `[31]`, the only free slots; 0-29 are used)

| Slot | Player Stats | Follower (non-player) Stats |
|---|---|---|
| `[30]` `STAT_FLAG_WR_FEATS` | feat bitmask | auto-picked feat bitmask |
| `[31]` `STAT_FLAG_WR_REPUTATION` / `STAT_FLAG_WR_KIT` | reputation: low 16 bits = Renown, high 16 bits = Alignment (signed int16, clamped; `WR::renown/alignment` + setters) | bits 0-3 = recruit kit (1 fighter, 2 cleric, 3 rogue, 4 wizard); no reputation |

- Pending feat picks are not stored: computed as `LVL/4 - popcount(featmask)`.
- Old saves load both slots as 0. `clearStats` (stat.cpp ~455) zeroes both for new characters.
- Reserved packet names: `WRRP` (reputation, sends packed `[31]`), `WRFT` (feats, sends `[30]`; neither writes the
  other's slot), `WRDL` (dialogue to client), `WRDA` (dialogue answer to server). The feats spec also uses `WRFO`/`WRFC`.

## Decisions for the owner

1. d20 display: Barony has no to-hit roll (hits always land unless a dodge fires; armour reduces damage). The rolls
   spec shows truthful d20 rolls only where the game really rolls, with no balance change. A real d20-vs-AC combat
   system would be a full rebalance. Awaiting the owner.
2. Paladin and Bard already exist in Barony 5 as DLC classes (ids 25 and 21, DLC pack 3 plus a race unlock). Ungating
   them like the mod's own classes would give DLC classes to players who don't own them. Awaiting the owner. Only
   Druid and Warlock are truly new.
