# What the file needs

The Optimizer reads one CSV. Two shapes work.

## 1. Ad-level weekly file (best)

One row per ad per week. Export from each ad platform, then stack them into one file. [sample-data/ads-weekly.csv](../sample-data/ads-weekly.csv) is a full example.

| Column | Needed | What it is |
|---|---|---|
| `week` | Yes | First day of the week, for example `2026-12-07`. Any text that sorts in date order works. |
| `channel` | Yes | `linkedin`, `google`, `meta`, `display` or your own names |
| `campaign` | Yes | Campaign name |
| `ad` | Yes | Ad or creative name |
| `objective` | Recommended | `lead_gen` or `awareness`. If blank, the setting `objective_by_channel`, then `default_objective`, is used. |
| `spend` | Yes | Dollars |
| `impressions`, `clicks` | For awareness and fatigue | |
| `leads`, `mqls`, `sqls` | For lead gen | Counts of leads that reached each stage, from your CRM matched to the ad |
| `frequency` | Awareness only | Average times one person saw the ad that week |

Four or more weeks are needed for the creative fatigue check.

## 2. The Reporting Agent's source table

Use the `source_table.csv` from [step 8](https://github.com/rachelhong-marketing/b2b-campaign-reporting-agent). It has one row per month, channel and asset. It has no ad-level or frequency detail, so the creative ranking, fatigue and frequency checks are skipped. Tell the Optimizer which channels are awareness in your settings, for example `"objective_by_channel": {"Display": "awareness"}`.

Rows marked `[UNMAPPED]`, and any channel with spend but no leads, are held back. Fix the mapping in the Reporting Agent first.
