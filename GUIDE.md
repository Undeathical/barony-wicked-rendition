# Barony: Wicked Rendition — player guide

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
- Skip a portal and you stay on Barony's normal area. Routes can be mixed (Burg then labyrinth, say).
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
- **Time Fragments 1-5:** each is a portal beside the exit of one of Barony's own secret levels: great castle,
  minotaur maze, mystic library, cockatrice lair, Bram's castle.
- **Burg secrets:** Matilda's forest or the cryptic spiral (chosen per run).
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
- **Yeti Chieftain (new):** a rare Tundra mini-boss with yeti brutes and frost-bound runes. Drops the
  **yeti-fur mantle** (cloak, AC 1): you can't be slowed.
- **Blood Countess (new):** a rare Catacombs vampire with blood thralls. Drops the **bloodstone amulet**: you can't bleed.
- **The Foreman (new):** a rare Factory automaton with factory hands. Drops **foreman's goggles** (mask, PER +1): you
  can't be paralysed (cockatrices).
- Some WR monsters, like the yeti and metallic beast, can also appear as rare mini-boss variants (about 1 in 50).

## A living world

- **Wandering adventurers:** some levels have a party of two to four adventurers (warrior, ranger, mage, cleric),
  equipped for the depth, travelling the level and fighting what they meet. They're friendly. Talk to the leader to
  recruit them; each companion then decides whether to come along too.
- **Wandering traders:** a travelling merchant, sometimes with a caravan guard, walks the level with a small shop
  (arms, jewelry, potions, food, tools or hunting gear). Walk up to them and they stop to trade. Attacking one makes
  that trader hostile, but not every shopkeeper in the dungeon.
- **Villages:** on Burg, Tundra and Farm levels you may stumble on a small village: houses, a market with a
  shopkeeper, a fountain and named villagers. No monsters or traps spawn inside it.
- **Busier towns:** Snow Town and Barony's own towns have more townsfolk about.
- Barony rebuilds a level when you load a save, so wandering parties and traders you haven't recruited may be
  different people after a reload. Recruited companions come back with you as usual.

## Tabletop rules (new in 0.4)

- **Dice:** your swings and arrows, and those aimed at you, roll a d20. A natural 1 fumbles (except against an enemy
  that isn't watching you), and a natural 20 crits for half again the damage. Poison, bleeding, paralysis, sleep,
  confusion, fear and slow allow a saving throw (CON, INT or DEX against a difficulty that grows with depth, up to
  18); a save halves the effect and a natural 20 shrugs it off. Only notable rolls are shown in combat; `/wr_dice 0`
  hides them all and `/wr_dice 2` shows every roll.
- **Skill checks:** lockpicking shows its roll against the lock (your lockpicking skill matters; rogues are best).
  Most chests aren't locked, and a locked one can still be bashed open. Talking to an angry human may talk them down
  (Leadership and CHR), once a minute each.
- **Villages:** the elder gives slay quests for the commonest monster on the floor, with a gold reward; quests are
  kept in your save. Beside every elder you'll find a **smith** (repair and charging scrolls), a **priest** (remove
  curse, healing and cure ailment potions), a **sage** (identify and magic mapping) and an **innkeeper** (a
  guaranteed safe long rest for 30 gold plus 5 per depth).
- **Notice board:** each village plaza has a signpost. Read it for posted work and a rumour; read it again within
  8 seconds to take the job. It's the same slay quest the elder gives, so a village whose elder has died still has
  work.
- **Talking:** villagers have things to say and answers to choose. Talk to start; talk again to step through the
  answers (shown as "> answer"); stop for 3 seconds to give the one shown. Walk away to end it. What you say is
  remembered, and can change your renown.
- **Rests:** use a bed. The first rest on a floor is a long rest (full HP and MP, cures ailments), then up to two
  short ones (some HP and MP). Resting costs food, and enemies nearby stop you. Monsters may interrupt you, less
  often near villagers or with followers on watch. In co-op, everyone close to the bed has to agree.
- **Recruits:** wandering adventurers come as fighters (tougher when hurt, harder hitting later), clerics (heal the
  party), rogues (sneak attacks) and wizards (cast from spellbooks), and they level up as they fight.
- **Renown:** from -100 to 100 (see it with `/wr_renown`). Quests and kind words raise it; striking or killing
  merchants, murdering villagers or travellers, and rudeness lower it, and it drifts back a little each floor.
  Heroes get better prices and an extra follower. The infamous pay more, the innkeeper won't serve them, humans
  won't join them and villagers take up arms.
- **Feats:** at levels 4, 8, 12 and so on you choose a feat from three (`/feat 1`, `2` or `3`; `/feat` shows the
  offer and your feats). If you don't choose, you take the first when you next go down the stairs. Characters from
  older versions get the picks they're owed (a level 12 character gets three, one at a time).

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

- **Random starting gear (new in 0.4.2):** a new character's weapon, armour, jewellery, potions, scrolls, staffs,
  food, gems and thrown items are swapped for random ones of the same kind and a similar tier. Spellbooks, tools,
  ammunition and class-defining items stay. Type `/wr_random_kit 0` before starting to keep the standard kits (it
  resets when the game restarts; in co-op, everyone should use the same setting). Challenge runs, seeded runs and
  the tutorial always keep the standard kits.
- **Conjurer (changed in 0.4.2):** open to every race. Commands more skeleton knights as they grow (1, then 2 at
  level 5, 3 at 10, 4 at 15); casting at the limit sends back the oldest. Each summon has its own name, fights as a
  warrior, an archer (bow, crossbow or gun) or a staff caster, and gets random gear (better gear is rarer) that it
  keeps across floors and never drops. A summon that can't find room fails without costing your skeletons. Knights
  share one level and set of stats, so a new knight copies the latest.
- **Sharpshooter:** an armoured archer who starts with a blessed makeshift bow, a full quiver, bear traps, a stone axe
  and a healing potion.
- **Prophet:** frail, a healer who starts with a bone spear, a sacrificial dagger (trades blood for power), a cross of
  lich banishment, and spellbooks of healing, ultra healing and detect food.
- **Tourist:** random attributes, skills, gold and equipment, so every run differs.
- **Lunatic:** can never have more than 1 HP; starts with a wooden warhammer, a potion of water, a unicorn horn, a
  green torch and a large mana pool. Not for the faint of heart.
- **Druid (new in 0.4.1):** a nature healer with a quarterstaff, wooden shield, hood and leather armour. Knows
  Healing and carries spellbooks of troll's blood, spray web and poison, plus apples, cabbage and a healing potion.
  Tougher and with more mana than most, but clumsy.
- **Warlock (new in 0.4.1):** a frail pact caster with an iron dagger, the elementalist hat, a cloak of protection
  and mana gloves. Knows Force Bolt and carries spellbooks of drain soul, curse flesh and steal weapon, and the
  sacrificial dagger. Their pact means even a short rest refills their mana completely.

## Notable items and spells

- **Golden key** (Vault pedestals, opens the farm exit) and **Symbols of Rage, Cruelty and Hatred** (Portal Mural
  pedestals). They are held like orbs and placed on pedestals. The mysterious merchant takes them like orbs too: drop one
  at his feet, and talking to him opens his shop.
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
- Give the mysterious merchant a golden key and he sells the Inquisitor sword, bow and axe; buying one uses up the key.
