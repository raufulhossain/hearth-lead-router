#!/usr/bin/env python3
"""
Hearth Inbound Lead Router
--------------------------
Scores and routes inbound leads based on historical conversion analysis
of 6,220 leads (Oct 2025 - Apr 2026).

Usage:
    python route_leads.py sample-leads.csv
    python route_leads.py single_lead.csv
    echo '{"channel":"bing","contractor_annual_revenue":"$5,000,000 to $9,999,999"}' | python route_leads.py --json

Outputs: tier, priority score, assigned rep pool, SLA, and reasoning.
"""

import sys
import json
import csv
import os
from datetime import datetime

# ============================================================
# SCORING WEIGHTS (derived from conversion analysis)
# ============================================================

# Revenue band → score (0-40)
# Based on: $5-10M = 30.6% win rate, $1-5M = 21.4%, <$250K = 6.2%
REVENUE_SCORES = {
    "$25,000,000 and greater":      40,
    "$10,000,000 to $24,999,999":   35,
    "$5,000,000 to $9,999,999":     40,
    "$1,000,000 to $4,999,999":     30,
    "$500,000 to $999,999":         20,
    "$250,000 to $499,999":         12,
    "Less than $250,000":            5,
    "Personal Loan Inquiry":         0,
}
REVENUE_DEFAULT = 10  # unknown/missing

# Channel → score (0-30)
# Based on: Bing 20.6%, Google 16.9%, Meta 8.2%, TikTok 4.6%
CHANNEL_SCORES = {
    "bing":   30,
    "google": 22,
    "meta":   10,
    "tiktok":  5,
}
CHANNEL_DEFAULT = 10

# Brand campaign bonus (0-10)
BRAND_BONUS = 10

# Named vertical bonus (0-10)
# Roofing/HVAC had 25-33% win rates but small samples; signal is real
NAMED_VERTICAL_BONUS = 10
NAMED_VERTICALS = {"roofing", "hvac", "plumbing"}

# MQL bonus — lead qualified = signal of intent
MQL_BONUS = 5

# Tier thresholds
TIER_1_THRESHOLD = 55  # hot leads
TIER_2_THRESHOLD = 30  # standard leads
# Below 30 = Tier 3 (low priority)

# Rep pools (from historical performance, min 20 leads)
# Tier 1 closers: 43-68% win rate
TIER_1_REPS = ["rep_132", "rep_04", "rep_39", "rep_171", "rep_77",
               "rep_126", "rep_124", "rep_182"]

# Tier 2 reps: 20-43% win rate
TIER_2_REPS = ["rep_158", "rep_37", "rep_98", "rep_15", "rep_209",
               "rep_86", "rep_172", "rep_127", "rep_108", "rep_176"]

# Tier 3: junior reps or nurture automation
TIER_3_REPS = ["rep_68", "rep_12", "rep_142", "rep_113", "rep_122",
               "rep_155", "rep_148"]


def clean_value(val):
    """Handle messy input: None, NaN, empty strings, whitespace."""
    if val is None:
        return None
    if isinstance(val, float):
        import math
        if math.isnan(val):
            return None
    val = str(val).strip()
    if val.lower() in ("", "nan", "none", "null", "n/a", "na"):
        return None
    return val


def score_lead(lead):
    """
    Score a lead record (dict) and return routing decision.
    
    Returns dict with: score, tier, priority, rep_pool, sla_minutes, reasoning
    """
    reasoning = []
    score = 0

    # --- Revenue band ---
    rev = clean_value(lead.get("contractor_annual_revenue"))
    if rev and rev in REVENUE_SCORES:
        pts = REVENUE_SCORES[rev]
        score += pts
        reasoning.append(f"Revenue '{rev}' +{pts}")
    elif rev == "Personal Loan Inquiry":
        reasoning.append("Personal Loan Inquiry: wrong product, score 0")
    elif rev:
        score += REVENUE_DEFAULT
        reasoning.append(f"Unknown revenue '{rev}' +{REVENUE_DEFAULT} (default)")
    else:
        score += REVENUE_DEFAULT
        reasoning.append(f"Missing revenue +{REVENUE_DEFAULT} (default)")

    # --- Channel ---
    ch = clean_value(lead.get("channel"))
    if ch:
        ch_lower = ch.lower().strip()
        pts = CHANNEL_SCORES.get(ch_lower, CHANNEL_DEFAULT)
        score += pts
        reasoning.append(f"Channel '{ch}' +{pts}")
    else:
        score += CHANNEL_DEFAULT
        reasoning.append(f"Missing channel +{CHANNEL_DEFAULT} (default)")

    # --- Brand campaign ---
    brand = lead.get("is_brand_campaign")
    if isinstance(brand, str):
        brand = brand.strip().lower() == "true"
    if brand:
        score += BRAND_BONUS
        reasoning.append(f"Brand campaign +{BRAND_BONUS}")

    # --- Named vertical ---
    vert = clean_value(lead.get("campaign_vertical"))
    if vert and vert.lower() in NAMED_VERTICALS:
        score += NAMED_VERTICAL_BONUS
        reasoning.append(f"Named vertical '{vert}' +{NAMED_VERTICAL_BONUS}")

    # --- MQL ---
    mql = clean_value(lead.get("mql_at"))
    if mql:
        score += MQL_BONUS
        reasoning.append(f"MQL timestamp present +{MQL_BONUS}")

    # --- Personal Loan hard gate ---
    if rev == "Personal Loan Inquiry":
        score = 0
        reasoning.append("HARD GATE: Personal Loan Inquiry, auto-disqualify")

    # --- Tier assignment ---
    if score >= TIER_1_THRESHOLD:
        tier = 1
        priority = "HIGH"
        rep_pool = TIER_1_REPS
        sla = 5
    elif score >= TIER_2_THRESHOLD:
        tier = 2
        priority = "MEDIUM"
        rep_pool = TIER_2_REPS
        sla = 15
    else:
        tier = 3
        priority = "LOW"
        rep_pool = TIER_3_REPS
        sla = 60

    # Round-robin within pool (use lead_id hash for deterministic assignment)
    lead_id = lead.get("lead_id", "unknown")
    rep_idx = hash(str(lead_id)) % len(rep_pool)
    assigned_rep = rep_pool[rep_idx]

    return {
        "lead_id": lead_id,
        "score": score,
        "tier": tier,
        "priority": priority,
        "assigned_rep": assigned_rep,
        "rep_pool": ", ".join(rep_pool[:4]) + "...",
        "sla_minutes": sla,
        "reasoning": "; ".join(reasoning),
    }


def route_csv(filepath):
    """Route all leads in a CSV file."""
    results = []
    with open(filepath, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            result = score_lead(row)
            results.append(result)
    return results


def route_json(json_str):
    """Route a single lead from JSON."""
    lead = json.loads(json_str)
    return score_lead(lead)


def print_results(results):
    """Pretty-print routing results."""
    print(f"\n{'='*90}")
    print(f"  HEARTH LEAD ROUTING ENGINE — {len(results)} leads processed")
    print(f"{'='*90}\n")

    for r in results:
        tier_label = {1: "TIER 1 — HOT", 2: "TIER 2 — STANDARD", 3: "TIER 3 — LOW"}
        print(f"  {r['lead_id']}")
        print(f"    Score: {r['score']}/100  |  {tier_label[r['tier']]}  |  Priority: {r['priority']}")
        print(f"    Assigned: {r['assigned_rep']}  |  SLA: {r['sla_minutes']} min")
        print(f"    Why: {r['reasoning']}")
        print()

    # Summary
    tiers = {1: 0, 2: 0, 3: 0}
    for r in results:
        tiers[r['tier']] += 1
    print(f"  Summary: {tiers[1]} Tier 1 (hot), {tiers[2]} Tier 2 (standard), {tiers[3]} Tier 3 (low)")
    print(f"{'='*90}\n")


def write_csv_output(results, outpath):
    """Write results to CSV."""
    fields = ["lead_id", "score", "tier", "priority", "assigned_rep", "sla_minutes", "reasoning"]
    with open(outpath, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for r in results:
            writer.writerow({k: r[k] for k in fields})
    print(f"  Output written to: {outpath}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python route_leads.py <leads.csv> [--output results.csv]")
        print("       echo '{...}' | python route_leads.py --json")
        sys.exit(1)

    if sys.argv[1] == "--json":
        json_input = sys.stdin.read().strip()
        result = route_json(json_input)
        print(json.dumps(result, indent=2))
    else:
        filepath = sys.argv[1]
        if not os.path.exists(filepath):
            print(f"Error: file '{filepath}' not found")
            sys.exit(1)

        results = route_csv(filepath)
        print_results(results)

        # Also write CSV output
        outpath = filepath.replace(".csv", "_routed.csv")
        if outpath == filepath:
            outpath = "routed_output.csv"
        write_csv_output(results, outpath)
