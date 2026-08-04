# Hearth Inbound Lead Routing — Case Study

A data-driven lead scoring and routing system for Hearth's inbound sales pipeline, built from analysis of 6,220 leads, 183K sales activities, and 791 opportunities (Oct 2025 – Apr 2026).

## The Problem

Hearth receives thousands of inbound leads from paid channels (Google, Bing, Meta, TikTok). Currently, leads are assigned to reps semi-randomly and sit in queues — 2,628 queue-assigned leads produced zero wins. Meanwhile, the best leads aren't reaching the best reps, and response times vary wildly.

## Key Findings

| Factor | Best Segment | Win Rate | Worst Segment | Win Rate | Spread |
|--------|-------------|----------|---------------|----------|--------|
| Revenue Band | $5-10M | 30.6% | <$250K | 6.2% | 5x |
| Channel | Bing | 20.6% | TikTok | 4.6% | 4.5x |
| Speed to Call | <5 min | 17.0% | >24 hrs | 9.3% | 1.8x |
| Rep Assignment | Top closers | 50.2% | Bottom quartile | <10% | 5x+ |

**Revenue band** is the single strongest predictor of conversion — a $5M+ contractor is 5x more likely to close than a sub-$250K one. The existing draft routing plan missed this entirely.

## Scoring Model

Each lead gets a score (0-100) at creation from four attributes available at ingest:

| Component | Weight | Logic |
|-----------|--------|-------|
| Revenue Band | 0-40 pts | $5-10M = 40, $1-5M = 30, $500K-1M = 20, $250-500K = 12, <$250K = 5, Personal Loan = 0 |
| Channel | 0-30 pts | Bing = 30, Google = 22, Meta = 10, TikTok = 5 |
| Brand Campaign | 0-10 pts | +10 if brand campaign |
| Named Vertical | 0-10 pts | +10 if roofing, HVAC, or plumbing |

## Tiered Routing

| Tier | Score | SLA | Rep Pool |
|------|-------|-----|----------|
| Tier 1 (Hot) | 55+ | 5 min | Top 8 closers (43-68% win rate) |
| Tier 2 (Standard) | 30-54 | 15 min | Mid-tier closers (20-43%) |
| Tier 3 (Low) | <30 | 60 min | Junior reps + nurture |

## What's Here

```
├── route_leads.py          # Lead scoring & routing engine
├── sample-leads.csv        # 10 sample leads (provided input)
├── sample-leads_routed.csv # Routing output for the 10 sample leads
├── hearth_router.html      # Interactive routing dashboard (open in browser)
├── hearth_joined_dataset.csv  # Full joined dataset (6,220 leads w/ activities + opps)
└── docs/
    ├── Hearth_Routing_Proposal.pdf   # 2-page analysis & implementation plan
    └── Hearth_Draft_Assessment.pdf   # 1-page critique of existing draft plan
```

## Usage

**Route a CSV of leads:**
```bash
python route_leads.py sample-leads.csv
```

**Route a single lead via JSON:**
```bash
echo '{"channel":"bing","contractor_annual_revenue":"$5,000,000 to $9,999,999","campaign_vertical":"plumbing"}' | python route_leads.py --json
```

**Interactive dashboard:**
Open `hearth_router.html` in any browser. Score individual leads, view analysis, or batch-process a CSV.

## Example Output

```
L90006  Score: 85/100  |  TIER 1 — HOT  |  Priority: HIGH
        Assigned: rep_182  |  SLA: 5 min
        Why: Revenue '$5-10M' +40; Channel 'bing' +30; Vertical 'plumbing' +10; MQL +5

L90005  Score: 0/100   |  TIER 3 — LOW  |  Priority: LOW
        Why: HARD GATE: Personal Loan Inquiry, auto-disqualify
```

## Opportunity Sizing

Routing the top 20% of leads to the best closers with enforced SLAs can conservatively move blended close rate from 12% to 16-18%, adding ~250-375 wins/year at ~$1,500 ARR = **$375K-$560K incremental ARR** on the same lead spend.

## Data Notes

- 72 "Personal Loan Inquiry" leads are wrong-product junk (consumer lending, not contractor SaaS) — auto-filtered
- 2,628 queue-assigned leads with zero conversions — treated as unrouted
- rep_128 (208 leads, 0 wins) and rep_170 (150 leads, 0 wins) are SDR/qualifier roles, not closers
- Activities join via `who_id` which maps to either lead ID (L-prefix) or converted contact ID (C-prefix)
- 99.7% of leads have vertical = "other" — vertical scoring is a bonus, not primary driver
