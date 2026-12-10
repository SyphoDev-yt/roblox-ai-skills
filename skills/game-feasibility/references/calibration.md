# Calibration log

One line per audited game that launched: the pre-build score and verdict, then what roblox-game-health measured
after a week (D1, session length, playtime, peak players). The point is to find out whether the bands mean anything.
If GOOD games keep landing poor D1, the rubric's weights are wrong, and this file is the evidence to change them.

| Date audited | Game | Score / verdict | Launched | Week-1 D1 | Session | Peak players | Did the verdict hold? |
|---|---|---|---|---|---|---|---|

## Audited ideas that someone else shipped

Not your own launches, so not rows above, but evidence on whether a verdict held.

- **Illegal Chess** (audited 33.5 BAD on 2026-11-09: 1v1 chess with cheating, no bots). Checked 2026-11-29 12:49 UTC: a game named "Illegal Chess" (universe 10773908096, created 2026-10-31) holds 979 playing, 1.05M visits, 85.9% like. Its own description is plain chess with bots, puzzles, ranks and quests, with no cheating mentioned (gameplay not checked). The two games that describe chess with weapons or optional rules hold 45 and 36. Reading: the BAD verdict held for the twist as pitched, but the audit did not foresee that the name on a plain chess game with bots, launched into the plain-chess wave (RoChess! 8,996), would reach about 1,000. Lesson: when a wave is live, also score the plain version carrying the pitch's name.
- **Throw X for Y / "for-animals throw/snipe"** (called a DECLINE trap by the roblox-game-ideas runs of 17 Nov and
  1 Dec). Checked 2026-12-02 14:14 UTC: **Snipe For Animals** (universe 10776692342,
  created 2026-11-14, the parent's loop + the sniper fantasy) holds **122,107 playing**, more than the parent
  (Throw Food For Animals 119,269). The verdict failed. Cause: the whole family was scored as one cohort, so the
  mutations' breakout rate (5 of 74 at 10,000) was hidden among the re-skins (0 of 27 at 10,000). Even the re-skin
  call was harsh (5 of 27 at 1,000). Fix: `mutations.py`, the rubric's combination section, and score.py's
  `"kind": "combination"`. Re-audit a missed idea like this under the new rules and log the
  result in roblox-game-ideas' `data/ideas_log.md`, so the next idea run sees it.
