# Enemy and boss scaling (live numbers)

This file holds the scaling that is in the mod now, as of round 223 (mod 1.1.7). The history of how it got here, round by round, is in [open_world.md](open_world.md), section 5. Keep this file in step with `SEED_SCALES` and `SEED_RAMP` in `FFRArchipelago/Scripts/main.lua` and the curves in `game.lua`.

## What it does

On a seed's save, once the story is past the open-world start, the mod rewrites the enemy and boss rows of `DT_UnitParameter` to follow the party's level. It rewrites them again when the party's level changes, when a setting changes, and when the game loads the table again. A save that is not the seed's gets the game's own rows.

The player picks it in the **Archipelago** entry (the Settings tab). Enemies and bosses each have a switch and a strength (Casual, Normal, Expert). **AP: Custom scaling** replaces the strengths with six sliders. **AP: Scaling level cap** (25 to 99, round 216) is one cap for both kinds, with the strengths and with Custom. A kind that is switched off keeps the game's own stats, whatever the cap. The default is Normal for both, and 99, which is no cap.

The game's own difficulty (`DT_GameDifficultyParam`) applies on top in battle. For example, the game's Expert gives enemies x1.6 HP and the party x1.4 damage taken.

## Step by step

1. **Party level.** This is the average level of the party members, rounded.
2. **Counted level.** Up to 30 it is the party level. Above 30 it grows 0.75 for each party level: 40 counts as 37.5, 60 as 52.5 (`slowFrom`, `slowRate`).
3. **Ramp.** Each strength value is a pair, *start* to *top*. It is the start at party level 5 or below and the top at 25 or above, in a straight line between (`rampFrom`, `rampTo`).
4. **Band.** The centre is the counted level times the level %. Enemies are pulled into a band from 1 under the centre to `above` over it (1 on Casual and Normal, 3 on Expert). Bosses go 2 each way. Below counted level 9 the upper offset is at most `floor(counted / 3)` (`abovePer`), for enemies and bosses: +0 at levels 1 and 2, +1 at 3 to 5, +2 at 6 to 8. Without it a level 1 party met every enemy off Grandshelt at level 4 (round 213). An enemy whose own level is inside the band keeps its level. One below goes to the bottom, and one above goes to the top. Regions ahead of the party therefore sit at the top of the band.
5. **Stats.** Each stat moves from the unit's own level to its new level along a curve fitted to the game's own enemies: `stat x (to / from)^b x e^(c x (to - from))`. The curve stops at level 70. Then HP is multiplied by the HP %, and Attack and Intelligence by the power %. For bosses the power % reaches Sanctity too (round 223, see "The curves").
6. **Small parties.** For each empty slot of four, bosses lose 12% HP and power (`emptySlotCut`) and normal enemies 6% (`enemyEmptySlotCut`, round 213).
7. **Late HP taper.** For each counted level over 30, enemies lose 4.5% of their HP, down to 20%. Bosses lose 1%, down to 50% (`taperFrom`, `hpTaper`, `bossHpTaper`, `hpFloor`, `bossHpFloor`). Since round 163 power tapers too: enemies lose 1.5% of it for each counted level over 30, down to 50%, and bosses 1%, down to 60% (`attackTaper`, `attackFloor`, `bossPowerTaper`, `bossPowerFloor`). The `scale:` line shows HP and power after the taper.
8. **MRP.** Battles pay MRP as if the band's centre were the counted party level, so an easy band does not cut the vision grind (`mrpLift`). EXP and gil follow the enemies' real level.
9. **Level cap.** Each kind is scaled for the party's level, or for the first party level whose band centre is at the cap (`state.heldLevel`). Everything above is worked out for that level: the ramp, the counted level, the taper and MRP. So levels, HP, power and rewards all stop together. Capping the level alone would let the late taper go on cutting HP and power, and enemies would get weaker as the party grew. The band's top never goes over the cap either. A kind with a higher level % reaches the cap earlier: with a cap of 40 on Normal both stop at party level 42, and on Expert bosses stop at 38 and enemies at 40. The small-party cut still follows the party's size.

## The strengths

Each value is *start* (party level 5) to *top* (party level 25).

| Strength | Enemy level | Enemy HP | Enemy power | Band over centre | Boss level | Boss HP | Boss power |
|---|---|---|---|---|---|---|---|
| Casual | 95% to 100% | 85% to 100% | 85% to 100% | +1 | 100% | 100% to 65% | 100% to 90% |
| Normal | 100% to 103% | 95% to 115% | 95% to 115% | +1 | 107% to 103% | 110% to 75% | 108% to 100% |
| Expert | 103% to 106% | 105% to 125% | 105% to 125% | +3 | 110% | 115% to 95% | 112% to 110% |

Round 159 moved each strength up one: Casual is round 158's Normal, Normal is round 158's Expert, and Expert is a new step over it. Round 213 put Normal's band back to +1. Its +3 put every region ahead of the party three levels over it, which made the mid-game spongy (1.7 times a same-level enemy's HP at party level 25) and a level 1 start off Grandshelt a wall. Enemies inside the band, such as Grandshelt's own early on, only feel the percentages, and those stay.

Round 223 cut the bosses' tops, mostly their HP. Lux at party level 29 on Normal had 100,000 HP and took ten minutes. The starts stay, since round 159 found the first bosses too weak, so boss percentages now fall as the party grows. A boss's HP itself still rises with every level.

**Custom:** each slider (enemy level, HP and power; boss level, HP and power) sets its value's *top*. The *start* keeps the chosen strength's ratio, so the early ramp keeps its shape. Where the pair falls, the start is held to the strength's own or the slider's value, whichever is higher (round 223): Boss HP at 115 starts at 115, not 169. The taper, the band and the small-party cut still apply. The slider defaults are Normal's tops: 103, 115, 115, 103, 75, 100. Custom keeps the enemy strength's band too (+1 on Normal).

## What it comes to

These tables are for a party of four, with HP and power after the taper. The band is the level range enemies are pulled into, with its centre in brackets. Percentages are of the curve's stats for the new level.

**Normal**

| Party level | Counted as | Enemy band (centre) | Enemy HP | Enemy power | Boss band (centre) | Boss HP | Boss power |
|---|---|---|---|---|---|---|---|
| 1 | 1 | 1 to 1 (1) | 95% | 95% | 1 to 1 (1) | 110% | 108% |
| 3 | 3 | 2 to 4 (3) | 95% | 95% | 1 to 4 (3) | 110% | 108% |
| 5 | 5 | 4 to 6 (5) | 95% | 95% | 3 to 6 (5) | 110% | 108% |
| 10 | 10 | 9 to 11 (10) | 100% | 100% | 9 to 13 (11) | 101% | 106% |
| 15 | 15 | 14 to 16 (15) | 105% | 105% | 14 to 18 (16) | 93% | 104% |
| 20 | 20 | 19 to 21 (20) | 110% | 110% | 19 to 23 (21) | 84% | 102% |
| 25 | 25 | 25 to 27 (26) | 115% | 115% | 24 to 28 (26) | 75% | 100% |
| 30 | 30 | 30 to 32 (31) | 115% | 115% | 29 to 33 (31) | 75% | 100% |
| 40 | 37.5 | 38 to 40 (39) | 82% | 103% | 37 to 41 (39) | 70% | 93% |
| 50 | 45 | 45 to 47 (46) | 59% | 92% | 44 to 48 (46) | 65% | 86% |
| 60 | 52.5 | 53 to 55 (54) | 42% | 82% | 52 to 56 (54) | 60% | 80% |
| 70 | 60 | 61 to 63 (62) | 30% | 73% | 60 to 64 (62) | 56% | 74% |
| 80 | 67.5 | 69 to 71 (70) | 23% | 66% | 68 to 72 (70) | 52% | 69% |
**Casual**

| Party level | Counted as | Enemy band (centre) | Enemy HP | Enemy power | Boss band (centre) | Boss HP | Boss power |
|---|---|---|---|---|---|---|---|
| 1 | 1 | 1 to 1 (1) | 85% | 85% | 1 to 1 (1) | 100% | 100% |
| 3 | 3 | 2 to 4 (3) | 85% | 85% | 1 to 4 (3) | 100% | 100% |
| 5 | 5 | 4 to 6 (5) | 85% | 85% | 3 to 6 (5) | 100% | 100% |
| 10 | 10 | 9 to 11 (10) | 89% | 89% | 8 to 12 (10) | 91% | 98% |
| 15 | 15 | 14 to 16 (15) | 93% | 93% | 13 to 17 (15) | 83% | 95% |
| 20 | 20 | 19 to 21 (20) | 96% | 96% | 18 to 22 (20) | 74% | 93% |
| 25 | 25 | 24 to 26 (25) | 100% | 100% | 23 to 27 (25) | 65% | 90% |
| 30 | 30 | 29 to 31 (30) | 100% | 100% | 28 to 32 (30) | 65% | 90% |
| 40 | 37.5 | 37 to 39 (38) | 71% | 89% | 36 to 40 (38) | 60% | 83% |
| 50 | 45 | 44 to 46 (45) | 51% | 80% | 43 to 47 (45) | 56% | 77% |
| 60 | 52.5 | 52 to 54 (53) | 36% | 71% | 51 to 55 (53) | 52% | 72% |
| 70 | 60 | 59 to 61 (60) | 26% | 64% | 58 to 62 (60) | 48% | 67% |
| 80 | 67.5 | 67 to 69 (68) | 20% | 57% | 66 to 70 (68) | 45% | 62% |
**Expert**

| Party level | Counted as | Enemy band (centre) | Enemy HP | Enemy power | Boss band (centre) | Boss HP | Boss power |
|---|---|---|---|---|---|---|---|
| 1 | 1 | 1 to 1 (1) | 105% | 105% | 1 to 1 (1) | 115% | 112% |
| 3 | 3 | 2 to 4 (3) | 105% | 105% | 1 to 4 (3) | 115% | 112% |
| 5 | 5 | 4 to 6 (5) | 105% | 105% | 4 to 7 (6) | 115% | 112% |
| 10 | 10 | 9 to 13 (10) | 110% | 110% | 9 to 13 (11) | 110% | 112% |
| 15 | 15 | 15 to 19 (16) | 115% | 115% | 15 to 19 (17) | 105% | 111% |
| 20 | 20 | 20 to 24 (21) | 120% | 120% | 20 to 24 (22) | 100% | 111% |
| 25 | 25 | 26 to 30 (27) | 125% | 125% | 26 to 30 (28) | 95% | 110% |
| 30 | 30 | 31 to 35 (32) | 125% | 125% | 31 to 35 (33) | 95% | 110% |
| 40 | 37.5 | 39 to 43 (40) | 89% | 112% | 39 to 43 (41) | 88% | 102% |
| 50 | 45 | 47 to 51 (48) | 64% | 100% | 48 to 52 (50) | 82% | 95% |
| 60 | 52.5 | 55 to 59 (56) | 45% | 89% | 56 to 60 (58) | 76% | 88% |
| 70 | 60 | 63 to 67 (64) | 32% | 80% | 64 to 68 (66) | 70% | 81% |
| 80 | 67.5 | 71 to 75 (72) | 25% | 71% | 72 to 76 (74) | 65% | 76% |
The low HP percentages late in the game are against a steep curve. At level 40 a curve enemy's HP grows about 9.8% a level, a boss's about 5%, and the party's damage about 1.7%. On every strength, the time to kill an enemy grows about 2.5 times from party level 30 to 70, and a boss about 1.7 times. That leaves out gear, visions and abilities.

The power taper is for the same kind of gap. At level 40 a curve enemy's Attack grows about 3.75% a level and the party's about 1.7%. With the counted level's 0.75 a party level, that is about 1.5% a counted level, which the enemies' taper takes back. Round 163: a tester at party level 47 on Normal took 1600 from a plain hit in the Crystal Tower, with 2000 HP.

## The curves

`G.ENEMY_CURVE` in `game.lua` is fitted over 256 of the game's normal enemies: `log(stat) = a + b log(level) + c level`.

| Stat | b | c |
|---|---|---|
| HP | 0.3675 | 0.08917 |
| Break | -0.1249 | 0.05094 |
| Attack | 0.3207 | 0.02946 |
| Defence | 0.7752 | 0.00867 |
| Intelligence | 0.5644 | 0.03269 |
| Mind | 0.7289 | 0.01236 |
| Agility | 0.7853 | 0.00899 |
| EXP | -0.0647 | 0.12967 |
| Gil | 0.0934 | 0.09910 |
| Battle MRP | 0.0689 | 0.06162 |

- **Bosses** take HP from `G.BOSS_CURVE` (b 0.91163, c 0.02766), fitted to the game's own bosses. The enemy curve gave Siren 2.4 million HP at level 57.
- **Sanctity** drives Light magic and healing. The game takes it from Mind plus the row's own `Divine`, which is 0 for most units. Since round 223 `Divine` moves with Mind's curve, and a boss's power % of the sum is written through `Divine` alone (it can go under 0), so magic defence stays as it was. Normal enemies' power does not touch Sanctity. Not yet proven in game (playtesting.md, round 223).
- **Defence** grows as the curve's factor to the power 0.75 when it grows (`G.DEFENCE_GROWTH`), so physical damage keeps up.
- **Arena rank units** (groups 9705 to 9721) scale as bosses. They also take the lower HP of the boss curve and `G.ARENA_CURVE` (7.8% a level, no top at 70), because their own levels go up to 99.
- **Which units count as bosses:** the game's Boss category; units in a boss location's group (cave masters and others in the Enemy category), which get a boss's EXP if they have none; and the Arena rank units. The Arena's Fledgling battles use field units and stay enemies.
- **Not scaled:** MP, and units of other categories (party members, guests).

## Reading the log

Each rescale logs one line:

```
scale: party level 12 (1007:12 1008:12 1002:12), counted as 12, strength normal: enemies centre 12 (101%), 11 to 15, HP 102%, attack 102%; bosses centre 13 (109%), HP 99%, power 96%; MRP as level 12 (3 in the party)
```

With a level cap under 99 the strength reads `normal, level cap 40`. A kind the cap holds ends with `held since party level 42`, and `MRP as level 39 (bosses 36)` shows both when they differ.

Each battle won logs `battle: won (...), N s off the field; strength ..., party level ...`. Both name the strength, or the Custom values, so reports can be compared.
