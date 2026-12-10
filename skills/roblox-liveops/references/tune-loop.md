# The tune loop (stage 6)

Tizzy's loop: numbers and notes together, ONE hypothesis about the biggest
bottleneck, ONE change, measure again. His D1 went from 6-8% to about 16% after
he fixed one wall around minute 10. That is one game, not a benchmark.

## After every playtest window

1. **Export.** Creator Dashboard > Analytics:
   - Funnels (onboarding + each progression funnel). There is no documented
     export format, so `review` reads a CSV with step / users / funnel columns, or
     `templates/dashboard_export.json` filled in by hand.
   - Retention D1 / D7, and the Benchmarks band (100+ DAU; the 50th-90th
     percentile of similar games). Compare with that band, never the video.
   - Feedback: run `feedback_report.py --pull` (and `--csv` / `--ai` for the
     dashboard comments and AI report) first, so `review` has the notes.
2. **Review.** `liveops.py review --dir . --dashboard <export>` writes
   `liveops/review_<date>.md`: per funnel, every step's conversion, the largest
   drop (5+ players), the mailbox notes written AT that step (a note carries the
   player's last step in every funnel), their themes, and the pace sim's median
   for both ends of the drop with any LATE / WALL it raised there.
3. **Decide, with the user.** One hypothesis, citing the notes or the sim. One Config
   edit, `File.Path old -> new`. One metric with a predicted value.
4. **Check the edit headless.** Re-run `pace_sim.py` and
   `pace_sim.py --with-purchases` on it. A fix that moves the wall but lets a
   product skip it is not a fix.
5. **Log it.** `liveops.py change --step Funnel.Key --was <conv%> --hypothesis ...
   --edit ... --predict ...` appends to `liveops/changes.md`. It refuses a second
   edit in one entry and a new entry while the last one is unmeasured.
6. **Ship to the test place, then live** (the user publishes).
7. **Next review measures it.** `review` fills the open entry's `result` with the
   new conversion at that step. A change that moved nothing is a finding too.

## Reading a drop

- **Large drop + "stuck / how do I" notes at that step:** teaching problem.
  Contextual tutorial (stage 2) or a clearer prompt, not a balance change.
- **Large drop + the sim says LATE or WALL there:** pacing problem. One number in
  Config (XP, spawn level, boss level, drop rate).
- **Large drop, no notes, the sim says fine:** the model is missing something.
  Watch a fresh-profile run before changing the game.
- **A step at 100%:** check the wiring gate. Roblox counts a skipped step as
  completed, so a step nothing fires looks perfect.
- **Demographics** that differ from the design's audience are a backlog item for
  the user, never an automatic change.
