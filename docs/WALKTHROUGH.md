# Loom walkthrough outline (5-10 minutes)

1. **The problem (30 s).** The weather that matters is the weather at arrival, not at departure.
2. **Plan a trip (90 s).** Use a long route through real weather that day. Choose suggestions, set a load
   above 40,000 lb, and point out the origin-timezone hint.
3. **Read the result (90 s).** The sign, the reason, and why each other route ranked lower.
4. **Checkpoints (60 s).** Open one. Show the arrival time, the forecast hour used and the load rule.
5. **Heatmap (60 s).** Move the slider and press Play. Explain why the dots stay the same.
6. **Risk logic (2 min).** `risk/classification.py`, `risk/load_rules.py`, `risk/aggregation.py`,
   `recommendations/engine.py`. Mention the boundary choices and the No Travel rule.
7. **Third route (45 s).** `routing/corridors.py`: real roads, clearly labelled, never padded.
8. **Tests and limits (60 s).** Run both suites. Name the main limits: car routing and no rest breaks.
