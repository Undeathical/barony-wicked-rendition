> Proposal from Cloud for README.md; facts drawn from README.md, dev/NOTES.md, tools/convert.py, tools/wr_item_names.txt,
> tools/wr_spells.json, patches/*.json, patches/files/data/*, and engine/wicked-rendition.patch (src/wicked.cpp, monster files).
> Updated with Deck's corrections and the 0.3.0 content from its replies. Cloud cannot run the game, and anything not
> confirmed by those sources or by Deck has been left out.

# Player guide

## How routes work

Barony's depth numbers stay the same; a hidden per-run "route" decides which area a depth band uses. The route is saved
with your game, and in co-op the host's choices are sent to everyone. If you switch on a campaign mod such as Prince of
Nightmares, the routes step aside.

| Route | Replaces | How you get in |
|---|---|---|
| The Burg | swamp, depths 5-9 | A portal in the last mine (depth 4), or the Vault's Burg exit |
| The Farm | depths 6-10 | The Vault's farm exit, which needs a golden key |
| The Tundra | labyrinth, depths 10-14 | A portal in a hidden room on depth 9 (or the Farm's tundra exit) |
| The Catacombs | ruins, depths 15-19 | A portal in a hidden room on depth 14 |
| The Factory | depths 30-34 | A portal in a hidden room on depth 29 |

- Depth 4 is always WR's last mine. Depths 5, 10 and 15 are short transition maps when you cross between areas.
- The Burg runs 5-9; the Tundra's floors are 11-14 (10 is the transition); the Catacombs' floors are 16-18, then
  depth 19 is the Portal Mural and depth 20 is Boss2.
- The Farm: depth 6 is the arrival map, 7-9 are farm floors, and depth 10 has two exits, one to the labyrinth and one
  to the Tundra.
- The Factory: depth 30 is the caves, 31-33 are factory floors, and 34 is the treasure floor, whose exit leads to the Necropolis.
- Skip a portal and you stay on Barony's normal area. The route is chosen per depth band (early, middle, late and
  factory), so routes can be mixed (Burg then labyrinth, say).
- Sewage in the Burg is poisonous unless you resist poison (the Sewer Waders make you immune).

## Side areas and secret levels

- **Ant Nest and Key Temple:** WR's start map has a secret ladder to the Ant Nest; its ladder hole leads down to the
  Key Temple, which holds a golden key.
- **The Vault:** a secret room on depth 4 is always there. The Vault's exits lead to the swamp (ladder), the Burg, or
  the Farm once a golden key has been placed on a pedestal.
- **Wheat Fields:** secret levels reached from a Farm floor's secret room (depths 8-9 of that route).
- **The Gap:** a 20% chance on depth 12 for a secret room; the Gap is a crossing between labyrinth and tundra and
  drops you on depth 14.
- **Chamber of Worms:** a 25% chance on depth 17; the worms floor is secret depth 18, then back to depth 19 on your route.
- **Time Fragments 1-5:** Fragment 1 is a portal added to v5's great castle, which Barony calls "The Haunted Castle"
  (secret depth 9). Fragments 2-5 are in the minotaur maze, the mystic library, the cockatrice lair and Bram's castle.
- **Burg secrets:** at secret depth 7, Matilda's Forest or the Cryptic Spiral, alternating by the map's seed.
- **Tundra secrets:** snow town, cathedral and freezing dungeon (depths 12, 13, 14).
- **Catacombs secrets:** the lone shop or the stone puzzle (chosen per run) around depth 17, and The Flesh around depth 19.
- The haunted house is left out because the original map is unreadable.

## The Abyss (alternate ending)

Instead of the usual finish, WR's alternate ending adds depths 36-44 after the Sanctum:
Necropolis (36), two early Abyss floors, two mid, two late, the walk to the Fallen One (43), and the boss arena (44).
You reach it by the portal on the Catacombs' Portal Mural (depth 19) or by the Factory's treasure-floor exit (depth 34).

The **Fallen Lich** fights like this: at half health the arena's columns shatter; at a quarter the lights go out; it
sometimes dodges when hit; it calls fallen clones every 20 seconds while fewer than three are alive; when it dies the
pedestal bases open. Blessed water hurts it.

## Bosses and mini-bosses

- **Rat King (new in this port):** a rare Burg sewer mini-boss (220 HP, level 12) with four followers, royal rats (45 HP)
  and sewer roaches (30 HP). He always drops the **Sewer Waders** (boots, AC 2, immune to sewage poison) and some
  cheese, and gives triple experience.
- **Matilda:** boss of her forest secret level.
- **Fallen Lich:** the Abyss boss (above).
- Some WR monsters, like the yeti and metallic beast, can also appear as rare mini-boss variants (about 1 in 50).

## New in 0.3.0

- **Mini-bosses:** the Yeti Chieftain (Tundra), the Blood Countess (Catacombs) and the Foreman (Factory). Each comes
  with followers and drops new gear: the yeti mantle, bloodstone amulet and foreman's goggles. Between them they block
  slowing, bleeding and paralysis.
- **A livelier world:** wandering adventurer parties you can recruit, wandering traders who stop to trade when you come
  close, occasional village rooms, and more townsfolk.

## The 20 monsters

Each is built on a Barony monster; areas come from the spawn tables.

1. **Cockroach** (rat-based): Burg, Catacombs, Ant Nest.
2. **Burg guard** (goblin-based): the Burg's armed patrols.
3. **Gargoyle** (cockatrice-based): Burg and Abyss; always carries a slow spell.
4. **Matilda** (spider-based): Burg secret boss.
5. **Cryorune** (rat-based): Tundra; casts cold and magic missile.
6. **Yeti** (troll-based): Tundra.
7. **Ice demon** (demon-based).
8. **Eyeball** (rat-based): Catacombs and Abyss; some cast fireball or teleport away.
9. **Fleshling** (gnome-based): the most common Catacombs monster.
10. **Abomination** (shadow-based): drops the book "The fall of Necropolis".
11. **Chlorosh** (goatman-based): Abyss; armed fighters and spellcasters.
12. **Fallen lich** (ice lich-based): Abyss boss.
13. **Giant ant** (rat-based): Ant Nest and Farm; calls more ants.
14. **Dust devil** (kobold-based): Farm; hooded fighters with daggers, bows and swords.
15. **Parasite** (slime-based): Chamber of Worms.
16. **Metallic beast** (demon-based): Factory.
17. **Sku-lit** (rat-based).
18. **Ran-gic** (rat-based).
19. **Wan-rit** (rat-based).
20. **Fallen clone** (ice lich-based): summoned by the Fallen Lich.

## Classes

- **Sharpshooter:** an armoured archer who starts with a blessed makeshift bow, a full quiver, bear traps, a stone axe
  and a healing potion.
- **Prophet:** frail, a healer who starts with a bone spear, a sacrificial dagger (trades blood for power), a cross of
  lich banishment, and spellbooks of healing, ultra healing and detect food.
- **Tourist:** random attributes, skills, gold and equipment, so every run differs.
- **Lunatic:** can never have more than 1 HP; starts with a wooden warhammer, a potion of water, a unicorn horn, a
  green torch and a large mana pool. Not for the faint of heart.

## Notable items and spells

- **Golden key** (Vault pedestals, opens the farm exit; from 0.3.0 it can also be traded: drop it at the mysterious
  merchant's feet, he picks it up, and talking to him opens his shop with the Inquisitor sword, bow and axe; buying
  one uses up the key) and **Symbols of Rage, Cruelty and Hatred** (Portal Mural
  pedestals). They are held like orbs and placed on pedestals. The merchant who trades for orbs also takes them.
- **Abyssal set** with named pieces: Spirit Visage, Void Mail, Ghost Claws, Phantom Walker, Ectoplasm, Mirage Mask,
  Deep Lament, the sword Gorefiend, Winter's Bite, Pyz, Klirynippe and the crossbow Viper (its bolts briefly stun).
- **Inquisitor set:** Imperial Crown, The Kingdom, Nature's Steps, Grasp of The Divine, Archangel's Wisp (a bright
  lantern), Cage of The Forgotten (a backpack that adds rows), The Impaler (stabs like a halberd) and Fairy Wing (a bow
  that sometimes pacifies).
- **Lost set:** Pyre, Venomancer's Mark, Stardust Cape, Meteor Armor, Tuskdren and more.
- **Sewer Waders** (Rat King), **unicorn horn**, **green torch**, **bone spear**, **cross of lich banishment**.
- **Scroll of legends** (worth 5000 gold), **pocket cannon** (ATK 17), **boulder launcher**, **executioner axe**,
  **granite maul**, **trident**, **tin set**, ice gloves, boots of lightness, flying shoes, mana gloves, lifesteal
  knuckles, anti-sleep, anti-charm and anti-bleed shields.
- Food: cheddar cheese wheel, pizza, salmon, tentacle pie, banana, and more.

**Spells (spellbooks):**
- **Death Coil:** projectile sorcery spell, 45 mana, damage 150.
- **Ultra Healing:** area thaumaturgy spell, 90 mana.

### Spoilers

- The golden key is on a Key Temple floor; carry it to the Vault, place it on any pedestal, and the farm exit opens.
- The Abyss portals: the Mural's portal and the Factory treasure exit both go to the Necropolis.
