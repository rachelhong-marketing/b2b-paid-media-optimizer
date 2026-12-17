# B2B Paid Media Optimizer

> **B2B Campaign Toolkit**, step 10 of 10
>
> [1. Position](https://github.com/rachelhong-marketing/b2b-product-marketing-agent) → [2. Plan](https://github.com/rachelhong-marketing/b2b-campaign-assistant) → [3. Content](https://github.com/rachelhong-marketing/b2b-content-strategy-assistant) → [4. Audit](https://github.com/rachelhong-marketing/b2b-geo-audit-kit) → [5. Set up](https://github.com/rachelhong-marketing/b2b-paid-media-planner) → [6. Test](https://github.com/rachelhong-marketing/b2b-campaign-test-planner) → [7. Reach](https://github.com/rachelhong-marketing/b2b-outreach-nurture-agent) → [8. Report](https://github.com/rachelhong-marketing/b2b-campaign-reporting-agent) → [9. Prove](https://github.com/rachelhong-marketing/b2b-pipeline-attribution-tool) → **10. Optimize**

Once your ads are live, the question every week is the same: what should I change? This AI agent reads your ad results and answers it. It finds ads that are wasting money, which creatives are winning or wearing out, which awareness ads have a frequency, cost or click-rate problem, what to test next, and how much budget to move and where. It gives you the list in an Excel workbook and a short Word report.

It **recommends only**. It never connects to or changes an ad account. You make every change.

It runs as a Claude Code skill, with Python doing every sum and check. All data here is made up.

## What you give it, and what you get back

### What you give it

| You provide | What it is |
|---|---|
| An ad file | One CSV, one row per ad per week: channel, campaign, ad, objective, spend, impressions, clicks, leads, MQLs, SQLs, frequency. Or the `source_table.csv` from [step 8](https://github.com/rachelhong-marketing/b2b-campaign-reporting-agent). See [docs/inputs.md](docs/inputs.md). |
| Your settings | Your target cost per MQL (marketing qualified lead), your awareness targets, and how much budget you are willing to move at once. See [docs/settings.md](docs/settings.md). |

### What you get back

| Output | What it looks like | Example |
|---|---|---|
| Actions for the week | The top changes in plain English, each with its number, reason and confidence | [Word report](examples/1-weekly-run/optimizer-report-2026-12-07.docx) |
| Excel workbook | Actions, a lead gen scorecard, an awareness scorecard, budget moves, test ideas, data notes and the settings used | [Workbook](examples/1-weekly-run/optimizer-actions-2026-12-07.xlsx) |
| Every finding | One row per ad with its status and why | [findings.csv](examples/1-weekly-run/findings.csv) |

## Lead gen and awareness are judged differently

An awareness campaign is not supposed to produce leads, so it is never marked as wasted for having none. Each row carries an objective, and each objective has its own rules.

| | Lead gen ads | Awareness ads |
|---|---|---|
| Judged on | Cost per MQL against your target | Cost per thousand impressions (CPM), click rate and frequency |
| Flagged when | No MQLs after enough spend, or cost per MQL is well above target | CPM is over target, click rate is under the floor, or people see it too often |
| Can receive budget | Yes, if it is a clear winner | No |

## How it decides

1. **Data first.** If a channel has spend but no leads, or a row is marked [UNMAPPED], those ads are held back. That is a tracking problem, not a performance problem. Fix it in the Reporting Agent.
2. **Not judged too early.** An ad is not judged until it has spent twice your target cost per MQL. With a $400 target, that is $800.
3. **MQLs, not leads.** No MQLs after that spend is **CUT**. More than 1.5 times your target is **REDUCE**. Under your target with at least 5 MQLs is **STRONG**. All of these numbers are settings.
4. **Confidence on every call.** One MQL is a rough number, and the report says so.
5. **Wearing out.** Spend held steady, but leads and click rate fell between the first and second half of the period. This needs 4 or more weeks.
6. **Capped budget moves.** It takes money only from CUT and REDUCE ads, up to your cap (20% of lead gen spend by default), and gives it only to clear winners. A winner can grow by at most 100% in a week. Brand search never gets new budget, because those clicks come from people who already know you. The expected extra MQLs are shown as a low and a high case, never as a promise.
7. **Test ideas.** Each worn-out or failing ad becomes a test idea for the [Test Planner](https://github.com/rachelhong-marketing/b2b-campaign-test-planner) (step 6), which sizes the test.

## On the sample data

[sample-data/ads-weekly.csv](sample-data/ads-weekly.csv) has 11 ads over 4 weeks. The run finds:

| Ad | What it finds |
|---|---|
| LinkedIn webinar invite | $3,200 spent over 4 weeks, 0 MQLs. **Pause** |
| Meta lookalike ebook | $3,600 per MQL, from 1 MQL. **Cut**, low confidence |
| Google competitor terms | $800 per MQL, 2x the target. **Reduce next week** (no room under the cap) |
| LinkedIn benchmark report carousel | Same spend, leads down 42%, click rate down 25%. **Refresh the creative** |
| Meta retargeting and Google category terms | $143 and $286 per MQL. **Add $1,700 a week** between them, expected +3.6 to +5.9 MQLs |
| Google brand terms | $89 per MQL, but **not scaled**: people already know you |
| LinkedIn brand video (awareness) | 5.2 views per person, CPM $48 against a $35 target. **Fix** |
| Display banners (awareness) | Click rate 0.12%, under the 0.3% floor. **Fix** |

The second example, [examples/2-from-reporting-agent](examples/2-from-reporting-agent/), runs on the Reporting Agent's source table. It holds back the two [UNMAPPED] rows and skips the checks that need ad-level detail.

## Use it with Claude Code

Download the repo, open the folder in Claude Code, and ask:

- "Run the optimizer on sample-data/ads-weekly.csv."
- "Which of my ads should I cut, and why?"
- "My awareness ads have no leads. Are they wasting money?"

The skill is in [`.claude/skills/paid-media-optimizer/SKILL.md`](.claude/skills/paid-media-optimizer/SKILL.md).

## Command line

Python 3. The Excel and Word files need `pip install openpyxl python-docx`.

```bash
python3 -m optimizer check sample-data/ads-weekly.csv --settings sample-data/settings.json
python3 -m optimizer run sample-data/ads-weekly.csv --settings sample-data/settings.json --out my-output
python3 -m unittest discover -s tests
```

## What it will not do

- It does not connect to Google Ads, LinkedIn or Meta, and it never changes anything in them. Export your results and feed it a file.
- It does not predict results. The expected MQL change is a range based on how your past spend performed.
- It does not look at pipeline or revenue. For that, use [step 9](https://github.com/rachelhong-marketing/b2b-pipeline-attribution-tool).

## The B2B Campaign Toolkit

Ten tools, one per step of a B2B campaign, from positioning to optimizing live spend. Each works on its own; together they cover the whole cycle. All sample data is made up.

| Step | Tool | What it does |
|---|---|---|
| 1. Position | [B2B Product Marketing Agent](https://github.com/rachelhong-marketing/b2b-product-marketing-agent) | Assist the product marketer: draft ideal customer profile hypotheses from deals, target accounts and sales notes, read competitors' public websites for competitive intelligence, and suggest positioning and messaging moves, plus persona guides, pitch deck outlines and messaging pillars backed by approved proof. The product marketer decides. |
| 2. Plan | [B2B Campaign Assistant](https://github.com/rachelhong-marketing/b2b-campaign-assistant) | Turn the positioning into a campaign angle, write the campaign plan and core brief, then draft execution briefs, keywords, landing page and ad copy, all checked before launch. |
| 3. Content | [B2B Content Strategy Assistant](https://github.com/rachelhong-marketing/b2b-content-strategy-assistant) | Pick content topics inside the campaign angle from audience questions, news, competitors and keyword data, outline and check each piece so search and AI answer tools can quote it, and log whether AI answers cite you. |
| 4. Audit | [B2B GEO Audit Kit](https://github.com/rachelhong-marketing/b2b-geo-audit-kit) | Check that your pages can be found and quoted by search and AI answer tools, and audit the content strategy for coverage gaps, stale and competing pages and funnel balance. |
| 5. Set up | [B2B Paid Media Planner](https://github.com/rachelhong-marketing/b2b-paid-media-planner) | Forecast budget by channel from past results, plan channels and retargeting, then build and check tracking links before launch. |
| 6. Test | [B2B Campaign Test Planner](https://github.com/rachelhong-marketing/b2b-campaign-test-planner) | Plan tests in waves, let the ad platform call the winner, check MQLs, and size tests when volume is small. |
| 7. Reach | [B2B Account Outreach and Nurture Agent](https://github.com/rachelhong-marketing/b2b-outreach-nurture-agent) | After launch, route leads to nurture or the SDR, find the gaps in target-account contacts from ZoomInfo or Clay, match LinkedIn followers and post engagers to your target accounts, and draft sequences, nurture emails and soft first notes for a person to approve. |
| 8. Report | [B2B Campaign Reporting Agent](https://github.com/rachelhong-marketing/b2b-campaign-reporting-agent) | Consolidate ad platform and CRM data into one file, check every channel and funnel stage for gaps, and draft insights. |
| 9. Prove | [B2B Pipeline Attribution Tool](https://github.com/rachelhong-marketing/b2b-pipeline-attribution-tool) | Check the CRM data can be trusted, then show sourced and influenced pipeline. |
| 10. Optimize | **B2B Paid Media Optimizer** (this repo) | Read live ad results, find waste, wearing-out creatives and awareness problems, and recommend a capped budget move and the next tests. |

### Which tool is for your role

Teams are organized by function, and the steps cut across them. Start here:

| If you are a... | Start with |
|---|---|
| Product marketer | [1. Product Marketing Agent](https://github.com/rachelhong-marketing/b2b-product-marketing-agent) |
| Demand gen or campaign manager | [2. Campaign Assistant](https://github.com/rachelhong-marketing/b2b-campaign-assistant), [5. Paid Media Planner](https://github.com/rachelhong-marketing/b2b-paid-media-planner), [6. Campaign Test Planner](https://github.com/rachelhong-marketing/b2b-campaign-test-planner), [7. Account Outreach and Nurture Agent](https://github.com/rachelhong-marketing/b2b-outreach-nurture-agent), [10. Paid Media Optimizer](https://github.com/rachelhong-marketing/b2b-paid-media-optimizer) |
| Content marketer or SEO owner | [3. Content Strategy Assistant](https://github.com/rachelhong-marketing/b2b-content-strategy-assistant), [4. GEO Audit Kit](https://github.com/rachelhong-marketing/b2b-geo-audit-kit) |
| Paid media manager | [5. Paid Media Planner](https://github.com/rachelhong-marketing/b2b-paid-media-planner), [6. Campaign Test Planner](https://github.com/rachelhong-marketing/b2b-campaign-test-planner), [10. Paid Media Optimizer](https://github.com/rachelhong-marketing/b2b-paid-media-optimizer) |
| SDR or ABM team | [7. Account Outreach and Nurture Agent](https://github.com/rachelhong-marketing/b2b-outreach-nurture-agent) |
| Marketing operations or analytics | [6. Campaign Test Planner](https://github.com/rachelhong-marketing/b2b-campaign-test-planner), [8. Campaign Reporting Agent](https://github.com/rachelhong-marketing/b2b-campaign-reporting-agent), [9. Pipeline Attribution Tool](https://github.com/rachelhong-marketing/b2b-pipeline-attribution-tool) |
