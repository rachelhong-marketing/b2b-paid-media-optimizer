# Settings

Pass a JSON file with `--settings`. Anything you leave out uses the default. An unknown setting name is refused, so typos don't go unnoticed. [sample-data/settings.json](../sample-data/settings.json) is an example.

| Setting | Default | What it does |
|---|---|---|
| `target_cost_per_mql` | 400 | The cost you are happy to pay for one MQL. Everything in lead gen is judged against it. |
| `min_spend_multiple` | 2 | An ad is not judged until it has spent this many times your target. With a $400 target, that is $800. |
| `flag_above_multiple` | 1.5 | An ad that has spent enough and costs more than this multiple of your target is marked REDUCE. |
| `min_mqls_to_pick_winner` | 5 | An ad under your target with fewer MQLs than this is "STRONG (small sample)" and cannot receive budget. |
| `max_budget_shift_pct` | 20 | The most the tool will move in one week, as a share of lead gen spend. |
| `max_increase_pct` | 100 | The most one winning ad can grow in a week. |
| `expected_efficiency_low`, `_high` | 0.5, 0.8 | New money rarely works as well as old money. These set the low and high case for the expected extra MQLs. |
| `protect_from_scaling` | `["brand"]` | Words in an ad or campaign name. Matching ads never receive new budget, because brand searches come from people who already know you. |
| `target_cpm` | none | Target cost per thousand impressions by channel, for awareness, for example `{"linkedin": 35, "meta": 12}` |
| `cpm_flag_multiple` | 1.2 | Awareness CPM above this multiple of the target is flagged. |
| `min_ctr_pct` | 0.3 | Awareness click rate below this is flagged. |
| `max_weekly_frequency` | 4 | Awareness frequency above this is flagged. |
| `fatigue_drop_pct`, `fatigue_ctr_drop_pct` | 40, 20 | Spend held steady, but leads fell by the first number and click rate by the second, between the first and second half. |
| `default_objective` | `lead_gen` | Used when a row has no `objective` and no channel setting. |
| `objective_by_channel` | none | For example `{"Display": "awareness"}` |

## How "spend with no leads" is decided

1. **Judging starts late.** Nothing is judged until an ad has spent `min_spend_multiple` times your target. Before that it shows WATCH with "too early".
2. **No MQLs after that is CUT.** The judge is MQLs, not leads, because cheap leads that never qualify are not a win. The report still shows the lead count.
3. **Too expensive is REDUCE.** Cost per MQL above `flag_above_multiple` times your target, after enough spend.
4. **Confidence is shown on every call.** High means 5 or more MQLs, or no MQLs after spending 4 times your target. Low means one MQL, so the exact cost is rough.
5. **Awareness ads are never judged on leads.** They are judged on CPM, click rate and frequency.
