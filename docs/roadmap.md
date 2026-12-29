# Roadmap

What to build next, in order, and what goes together. The ideas themselves, with what is known, are in [IDEAS.md](../IDEAS.md); numbers below are its idea numbers (done ones are in [ideas_archive.md](ideas_archive.md)). This file says only the order and the reasons. Shipped milestones are in [roadmap_archive.md](roadmap_archive.md). Updated 2026-12-28, after the v1.1.7 release.

## Where we are

v1.0.0, the first full release, came out on 2026-12-11 (tag `1.0.0`, from e0959ea). Every story boss, cave master, optional boss and esper is a location; shops, the Arena, the Chamber of Arms and the merchant ships are options; the scaling is where testers like it; and the mod runs on the game's 2026-12-10 update under UE4SS v3 and v4. How we got here is in [roadmap_archive.md](roadmap_archive.md).

v1.1.6 was the first stable release of the 1.1 line (2026-12-26). v1.1.7, a hotfix with round 223's boss scaling and quiet DeathLinks and round 224's save cards, is the stable release now (2026-12-28, from `release/1.1`). `main` is on the 1.2 line (CLAUDE.md, "Versions").

A contributor opened the first outside pull request on 2026-12-11: DeathLink ([wrjones104/ffresonance-archipelago#1](https://github.com/wrjones104/ffresonance-archipelago/pull/1)). The same contributor's music shuffle ([wrjones104/ffresonance-archipelago#2](https://github.com/wrjones104/ffresonance-archipelago/pull/2)) was merged on 2026-12-14 and released in v1.1.2.

## The order

### Now: the 1.2 line, Librasanity and traps

Planned 2026-12-28 with the user. Librasanity is the main feature, as players ask for it most. Traps come second. The version numbers are a guess: they follow the tester builds.

| Build | What goes in |
|---|---|
| Round 225 (probe, passed) | When the save marks an enemy as scanned, whether any member can use Libra, whether MRP can be given, and a map reload call for Dirnado (72) |
| 1.2.0 (tester) | Released 2026-12-28. Built and passed in round 226: Librasanity (30) with its new filler, MRP items (80), the option to start with every enemy scanned, and a notice on a Dirnado start (72). Round 227, passed: no Libra at all before the Libra item |
| 1.2.1 (tester) | Traps (20), all statuses and boss battles included, with a line per trap in the yaml, and the trim of `ffrap_dlprobe`, so one DeathLink test covers both. Round 228, passed: the trap probe and the trim. Round 229, passed: `exclude_rare_scans` (30), and Knockdown on an enemy's first turn (41). Round 230, passed: the trap items, `trap_chance` and `trap_weights`. Round 231, passed: a member's checks in the skills menu (81). Round 232, passed: its smaller text, and the scouted item in a locked safe (82). Round 233: the template yaml's new defaults, 30 fragments and 5% traps |
| 1.2.2 (tester) | Leftover tutorial scenes (78), the missing gifts (43), and enemysanity (30) if Librasanity went well |
| 1.2.3 (tester), then stable | The PopTracker pack for the new locations (47), once the list has settled. Its stand-in for `final_boss_fragments` before a seed is connected is still 25; the default is 30 since round 233 |

- Dirnado (72) is not fixed: round 225 found no map reload that Lua can call. A notice tells the player to walk into Dilmagia and out. Starting inside Dilmagia is the way left to try.
- The jump rope (62), merchant ship 5 (70) and Alluvion's second fight (73) go in 1.2.2 if there is room, or in 1.3.
- Not in 1.2: boss re-fights (79), quest stat bonuses (45), gear lines (71), enemy randomization (7, 8) and the in-game client (12).

### 1. The 1.1 line: DeathLink and shuffled party skills

Planned 2026-12-11 with the user. The two do not touch each other, so they can be built and tested in the same tester builds.

**DeathLink (41): done, released in v1.1.0 (tester, 2026-12-14).** A contributor's PR #1 with the game's own kill: Execution, Doom, or Knockdown on the next enemy's own turn (`death_link_mode`), the "DeathLink: <name>" banner, and Retry greyed out after a DeathLink loss (rounds 172 to 188). The `ffrap_dlprobe` probes stay in v1.1.6: the live DeathLink's skill swap and banner label (`G.SkillSwapArm`, `G.SkillLabelArm`) are in the same block, so a trim needs its own in-game DeathLink test. Do it first on the 1.2 line. Now in [docs/ideas_archive.md](ideas_archive.md).

**Party skills, vanilla and chaos (28, steps 1 and 2): passed in rounds 189 to 192, with scouted rewards in the Level Up window; shipped in v1.1.1 (tester).** Each skill's level is a location, and the skill is an item. Decided with the user (2026-12-11): Limit Bursts stay with their member and are never shuffled; a yaml option sets a level cutoff (skills past it are learned as in the base game); a yaml option picks one item per skill or progressive skills. The logic work: level locations by tier, and boss capabilities counted from skill items, with a healing guarantee like `early_healing_vision`.

**Music shuffle (9): done, released in v1.1.2 (tester, 2026-12-14; rounds 193 to 196).** A contributor's PR #2: `music_shuffle` off, `per_track` or `every_area`, map music among map music and battle music among battle music. Left for later: the in-game menu to roll again (with 6 below).

### 2. Traps (20)

In the 1.2 line, above. On DeathLink's held queue (round 180), or the same battle-start hook. Ailments (Confusion and Sleep too) and stat downs, banked until the next battle starts. Decided 2026-12-28: `trap_chance` (off by default then, 5 since round 233) and one yaml line per trap, no switch after the seed is rolled, and no exception for bosses.

### 3. The rest of shuffled skills (28)

Chaos mode is done (rounds 191 and 192, v1.1.1: every shuffled skill is dealt over the members' level slots). Vision awakening levels are done too (rounds 197 to 204). So are the Visions' Mastery Ranks (rounds 205 to 211) and mixed chaos (round 212). All of it shipped together in v1.1.3 (tester, 2026-12-16). Next: traps (2 above).

Vision awakening started in round 197 with a probe (`ffrap_awake`), which passed: one integer per row switches a level on or off, and any skill works in a Vision's slot. Vanilla was built in round 198 and fixed in 199 and 200 (rows cleared but for a stand-in skill, thresholds left alone). Chaos was built in round 201, and since round 202 an awakening's item works without the stars. Rounds 203 and 204 mark the stars in the menus: gold for awakened, blue for received. The Mastery Ranks (skills earned with MRP) started in round 205 with a probe, `ffrap_mastery`, which passed. Vanilla was built in round 206, and its main checks passed: an option picks whether any character or each character earns the checks, and a rank cutoff is 7 by default. Round 207 shows the checks and skills in the Mastery Bonuses list, and passed. Round 208 sends these checks faster, and round 209 shows the awakening checks in the Awakening Level tab. Both passed. Round 210 fixes the abilities menu, which showed the wrong member's skills with `each_character`, and passed. Round 211 adds chaos for the Mastery Ranks, and passed. Round 222 adds progressive Mastery Rank items (`mastery_rank_items`), and passed. Mixed chaos came last, in round 212, so its pool can hold their skills. It is the `mixed_skill_chaos` switch, which deals party and Vision skills from one pool (the user's ask after round 197). Decided with the user (2026-12-14): 78 locations, progressive items per Vision by default, and chaos deals the level 0 kits too.

### 4. More locations and pool options

Each behind its own option, off by default, as new location groups have been since v0.33.0:
- Librasanity and enemysanity (30): in the 1.2 line, above.
- Boss re-fights (79). They would let boss scans be checks too.
- Character-quest stat bonuses as items (45). Still unknown what writes them.
- The jump rope minigame (62).
- Merchant ship 5 with the radar treasures (70).
- Gear shuffled or progressive (71).

### 5. PopTracker pack (47)

After shuffled skills, which change the location list. A pack copies the logic and the location list, so each logic change or location rename means a pack update. Universal Tracker, built into the client (archived idea 58), covers text and logic tracking until then.

### 6. Randomizer extras

Ideas 7 (enemy randomization), 8 (stats, weaknesses), 9 (the reroll menu; the music shuffle itself is in 1.1.2), 46 (custom vision mods), and 50 (the field character follows the party leader), plus shuffled boss order (25.2), random per-seed objectives (25.3), and party slots as items (25.5). Fun, but none of them make a seed fairer.

- 50 is cosmetic but touches the field pawn, which the airship position and gate crossings read (round 69). Cutscenes may look for Rain. Its first step is cheap and goes under Polish: test the Nexus "Change field Leader" mod (Party Members Only) with ours.
- 8 and boss logic touch the same thing: boss logic reads each boss's weaknesses from fixed tables. Weakness randomization must hand its rolls to the logic too, or the logic asks for the wrong elements.
- 7 and 8 clash with FFRRandomizer (10). Settle the compatibility story first.

### Long shot

The in-game client (12). Option B (start the client from the game) is a quality-of-life change with some risk; Option A (a C++ `APCpp` client) is a project of its own. Only if players keep tripping on the separate client.

## Polish, any time

Small items to pick up when a round has room:

- Back-to-back check pop-ups: when two checks arrive at once, the second pop-up shows the game's item (15).
- The Oblivion Palace safes live refresh when shards arrive while standing inside the palace (37): leave unless cheap.
- Archipelago page layout: headings and framed rows (38). Nice, not needed.
- The two missing gifts, `1407` and `1409` (43).
- Dragon's Maw's lag, seen by one tester (55).
- A longer play on UE4SS v4, for other reads that hand back an object (61).
- Test the Nexus "Change field Leader" mod, Party Members Only version, with ours, and list it in the README if it works (50, way 1). Its permissions do not let us take its code.
- Remove the old autosave prologue-skip fallback once the direct open start (`ffrap_newstart`, v0.32.0) has full playtest mileage (52).
- Open findings to watch: free achievements (60), three scaling strengths or two (64), the long-session slowdown (66), boss HP after round 223's cut (67).
- Artifacts: parked (26).

## What goes together

| Group | Ideas | Shared piece |
|---|---|---|
| Battle start | 20, 41 | the banked-effect queue, the battle-start hook and the enemy's cast |
| Shuffled skills | 28 | the level table rows (`G.LevelTableRows`) and each member's skill list (`G.SyncPartySkills`) |
| Pool shape | 28, 71 | item-per-thing or progressive, as a yaml option |
| Big location counts | 30, 45, 80 | filler |
| Bosses fought again | 30, 79 | boss scans, which could be missed for good without a re-fight |
| Enemy data | 7, 8, boss logic | the logic must read the rolled weaknesses |
| Trackers | 28, 47 | the location list must settle before a pack |
| Other mods | 10, 50 | the compatibility list |
