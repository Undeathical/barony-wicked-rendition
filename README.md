# Barony: Wicked Rendition (for Barony 5)

An unofficial port of the **Wicked Rendition** total-conversion mod to **Barony 5**, with bug fixes and some
rebalancing. The original mod was made for Barony 3.3 and crashes on today's game; this rebuilds it on top of
Barony 5's own source code, so you keep everything Barony 5 added (and your DLC) and get Wicked Rendition's
content on top.

**You need:** Barony on Steam (Linux version, Proton off), and a subscription to the
[Wicked Rendition Workshop mod](https://steamcommunity.com/sharedfiles/filedetails/?id=1828792406).
This package contains **no game files**: the installer builds everything from your own copies.

Linux and Steam Deck only for now.

## What's in it

- **Branching routes:** the Burg, the Farm, the Tundra, the Catacombs and the Factory as alternatives to the
  normal areas, chosen through hidden portals as you go
- **Side areas:** the Ant Nest, the Key Temple, the Vault, the Wheat Fields, the Gap, the Chamber of Worms, five
  Time Fragments, the Flesh, and WR's secret levels
- **The Abyss:** WR's alternate ending through the Necropolis to the Fallen Lich
- **20 monsters**, about **110 items**, **2 spells** and **4 classes** (Sharpshooter, Prophet, Tourist, Lunatic)
- Golden keys and symbols for pedestals, poisonous Burg sewage, WR's lore books
- Fixes to bugs in the original mod (monsters never fled, Death Coil never fired, and others)
- **New in this port:**
  - Four mini-bosses with followers and unique gear:
    - the Rat King (Burg), with the Sewer Waders: immune to sewage poison;
    - the Yeti Chieftain (Tundra), with the yeti-fur mantle: can't be slowed;
    - the Blood Countess (Catacombs), with the bloodstone amulet: can't bleed;
    - the Foreman (Factory), with foreman's goggles: can't be paralysed.
  - **A living world:** wandering adventurer parties you can recruit, travelling traders, villages to stumble on
    in the Burg, Tundra and Farm, and busier towns.
  - **Tabletop touches (new in 0.4):** d20 hit rolls with fumbles and crits, saving throws, skill checks for
    lockpicking and persuasion, elder quests, short and long rests at beds, recruit classes (fighter, cleric,
    rogue, wizard), village smiths, priests, sages and innkeepers, renown, feats every 4 levels and dialogue
    choices, plus village notice boards (0.4.1). See [GUIDE.md](GUIDE.md#tabletop-rules-new-in-04).
  - **Two new classes (0.4.1):** the Druid and the Warlock.
  - **0.4.2:** random starting gear, a stronger Conjurer (more and named skeletons with random gear), achievements
    stay on, and campaign mods like Prince of Nightmares load in seconds after the first time.
  - **Sound and WR's area music.**
- **Player guide:** routes, side areas, bosses, monsters and items are all in [GUIDE.md](GUIDE.md).
- WR's own looks for its marble gates, bloody spear traps and blue furniture; WR's class icons recoloured from
  Barony's own
- **Your DLC works:** owned DLC is unlocked through Steam, each one separately (you don't need all of them)
- Co-op: every player needs this installed; the host's route choices are sent to everyone

## Install

1. Subscribe to [Wicked Rendition](https://steamcommunity.com/sharedfiles/filedetails/?id=1828792406) on the
   Workshop and let Steam download it. **Keep it disabled in the normal game's Mods menu**: it crashes Barony 5
   there. The installer only reads its files.
2. If Steam doesn't have it yet, install **Steam Linux Runtime 3.0 (sniper)** (free, in the Steam library under
   Tools, or open `steam://install/1628350`).
3. Download the latest release, unpack it, and run:
   ```
   ./install.sh
   ```
   It finds Barony in any of your Steam libraries (including SD cards) and installs to `~/Games/BaronyWR`.
4. Start **Barony: Wicked Rendition** from your app menu. On Steam Deck Gaming Mode, add
   `~/Games/BaronyWR/play.sh` with *Add a Non-Steam Game* while in Desktop Mode.

Saves and settings go to `~/.barony-wr`, separate from normal Barony. Re-run `./install.sh` after Barony or a mod
updates. `./install.sh --uninstall` removes it.

## Other Workshop mods

If you're subscribed to any of these, the installer merges them in automatically:

| Mod | How it's used |
|---|---|
| Barony Music Pack (1649360178) | merged |
| Morshu shopkeepers (2665193278) | merged |
| Flintlocks (3421925871) | merged (its firearm wording only; the rest of its text is from an older Barony) |
| Item Randomizer V501 (3664363246) | merged |
| Prince of Nightmares (3555910208) | its own campaign: switch it on in the in-game **Mods** menu; WR's routes step aside while it's on |

Mods that ship their own game program (e.g. More Classes) can't be combined with this one.

## Known limits

- Sound and music use the FMOD library that comes with your copy of Barony (`libfmod.so.13`); none is included
  here. Building from source with sound needs the FMOD Engine 2.02 headers (free fmod.com account), see
  `engine/build-from-source.sh`; without them the source build is silent.
- No Steam online lobbies (this build has no Steamworks); play together over direct IP / LAN instead. Multiplayer
  has had little testing so far: reports welcome.
- Achievements are off (the game marks these runs as modded).

## Building from source

`engine/wicked-rendition.patch` is every change to Barony's source (on top of the official v5.0.2 commit
named in `engine/build-from-source.sh`). That script fetches the official source, applies the patches and
builds in Valve's Steam Runtime SDK container.

`tools/` is the converter that turns Wicked Rendition's maps, models and items into Barony 5 data;
`patches/` is our own data (differences from Barony's files, and files we made).

## Credits and licence

- **Barony** by Turning Wheel LLC. Barony's code is open source; the game's art, music and data are not
  included here and come from your own copy.
- **Wicked Rendition** by Luscnir and contributors. Its maps, models, images and sounds are not included here;
  they come from your own Workshop download.
- Ported mods belong to their authors; they're only merged from your own downloads.
- This port's code is under the **GNU GPL 3.0** (it includes Wicked Rendition's GPL code). See `LICENSE` and
  `NOTICE.md`.

Unofficial; not affiliated with Turning Wheel or the Wicked Rendition team.
