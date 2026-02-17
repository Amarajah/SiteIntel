"""
Opportunity detection service.

Reads ALL crawled pages for a session and detects SEO patterns.
Uses raw Page model fields — no OpenAI calls here.
Fast, free, deterministic data analysis to identify potential issues/opportunities.

OpenAI is only called once afterwards to write the executive summary.
"""

from typing import List, Dict, Any


# Impact scoring weights — used to rank opportunities
IMPACT_WEIGHTS = {
    "missing_meta":       90,
    "thin_content":       85,
    "duplicate_titles":   80,
    "missing_h1":         75,
    "slow_response":      60,
    "missing_alt_text":   50,
    "poor_readability":   45,
}


def detect_opportunities(pages: list, classified_pages: list) -> List[Dict[str, Any]]:
    """
    Detect SEO opportunities across all crawled pages.

    Args:
        pages:            All Page objects for the session
        classified_pages: The 5 AI-classified Page objects

    Returns:
        List of opportunity dicts, top 5 ranked by impact,
        grouped as high/medium/low effort.
    """

    if not pages:
        return []

    total = len(pages)
    opportunities = []

    # ── Pattern 1: Missing meta descriptions ─────────────────────
    missing_meta = [
        p for p in pages
        if not p.meta_description or p.meta_description_length == 0
    ]
    if missing_meta:
        pct = round(len(missing_meta) / total * 100)
        opportunities.append({
            "id":              "missing_meta",
            "title":           "Meta descriptions missing across site",
            "impact":          "high" if pct >= 50 else "medium",
            "effort":          "low",
            "affected_pages":  len(missing_meta),
            "total_pages":     total,
            "percentage":      pct,
            "weight":          IMPACT_WEIGHTS["missing_meta"],
            "recommendation":  (
                f"{len(missing_meta)} of {total} pages ({pct}%) have no meta description. "
                f"Meta descriptions directly influence click-through rates in search results. "
                f"Prioritise pages with the highest organic traffic potential."
            ),
        })

    # ── Pattern 2: Thin content ───────────────────────────────────
    thin_pages = [
        p for p in pages
        if p.word_count is not None and p.word_count < 300
    ]
    if thin_pages:
        pct = round(len(thin_pages) / total * 100)
        opportunities.append({
            "id":              "thin_content",
            "title":           "Thin content limits ranking potential",
            "impact":          "high" if pct >= 40 else "medium",
            "effort":          "high",
            "affected_pages":  len(thin_pages),
            "total_pages":     total,
            "percentage":      pct,
            "weight":          IMPACT_WEIGHTS["thin_content"],
            "recommendation":  (
                f"{len(thin_pages)} of {total} pages ({pct}%) contain fewer than 300 words. "
                f"Thin content pages struggle to rank for competitive terms. "
                f"Expanding the top-priority pages to 500+ words will have the highest ROI."
            ),
        })

    # ── Pattern 3: Duplicate titles ───────────────────────────────
    duplicate_title_pages = [
        p for p in pages if p.is_duplicate_title
    ]
    if duplicate_title_pages:
        pct = round(len(duplicate_title_pages) / total * 100)
        opportunities.append({
            "id":              "duplicate_titles",
            "title":           "Duplicate page titles splitting authority",
            "impact":          "high",
            "effort":          "low",
            "affected_pages":  len(duplicate_title_pages),
            "total_pages":     total,
            "percentage":      pct,
            "weight":          IMPACT_WEIGHTS["duplicate_titles"],
            "recommendation":  (
                f"{len(duplicate_title_pages)} pages share duplicate titles. "
                f"Google must choose which version to rank, splitting your authority. "
                f"Each page should have a unique, keyword-targeted title tag."
            ),
        })

    # ── Pattern 4: Missing H1 tags ────────────────────────────────
    missing_h1_pages = [
        p for p in pages if p.h1_count == 0
    ]
    if missing_h1_pages:
        pct = round(len(missing_h1_pages) / total * 100)
        opportunities.append({
            "id":              "missing_h1",
            "title":           "Pages missing H1 heading tags",
            "impact":          "medium",
            "effort":          "low",
            "affected_pages":  len(missing_h1_pages),
            "total_pages":     total,
            "percentage":      pct,
            "weight":          IMPACT_WEIGHTS["missing_h1"],
            "recommendation":  (
                f"{len(missing_h1_pages)} pages have no H1 tag. "
                f"H1 tags are a primary on-page signal for search engines. "
                f"Each page should have exactly one H1 aligned with its target keyword."
            ),
        })

    # ── Pattern 5: Slow response times ───────────────────────────
    slow_pages = [
        p for p in pages
        if p.response_time_ms is not None and p.response_time_ms >= 2000
    ]
    if slow_pages:
        avg_slow = round(
            sum(p.response_time_ms for p in slow_pages) / len(slow_pages)
        )
        pct = round(len(slow_pages) / total * 100)
        opportunities.append({
            "id":              "slow_response",
            "title":           "Slow page response times hurting Core Web Vitals",
            "impact":          "high" if pct >= 30 else "medium",
            "effort":          "high",
            "affected_pages":  len(slow_pages),
            "total_pages":     total,
            "percentage":      pct,
            "weight":          IMPACT_WEIGHTS["slow_response"],
            "recommendation":  (
                f"{len(slow_pages)} pages average {avg_slow}ms response time. "
                f"Google's Core Web Vitals threshold is under 800ms. "
                f"Investigate server response time, caching, and asset optimisation."
            ),
        })

    # ── Pattern 6: Images missing alt text ───────────────────────
    alt_missing_pages = [
        p for p in pages
        if p.images_without_alt is not None and p.images_without_alt > 0
    ]
    if alt_missing_pages:
        total_missing_alt = sum(p.images_without_alt for p in alt_missing_pages)
        pct = round(len(alt_missing_pages) / total * 100)
        opportunities.append({
            "id":              "missing_alt_text",
            "title":           "Images missing alt text across site",
            "impact":          "medium",
            "effort":          "low",
            "affected_pages":  len(alt_missing_pages),
            "total_pages":     total,
            "percentage":      pct,
            "weight":          IMPACT_WEIGHTS["missing_alt_text"],
            "recommendation":  (
                f"{total_missing_alt} images across {len(alt_missing_pages)} pages "
                f"are missing alt text. Alt text improves accessibility and provides "
                f"additional keyword signals for image search."
            ),
        })

    # ── Pattern 7: Poor average readability ──────────────────────
    pages_with_readability = [
        p for p in pages
        if p.readability_score is not None
    ]
    if pages_with_readability:
        avg_readability = round(
            sum(p.readability_score for p in pages_with_readability)
            / len(pages_with_readability),
            1
        )
        if avg_readability < 50:
            opportunities.append({
                "id":              "poor_readability",
                "title":           "Below-average readability across site content",
                "impact":          "medium",
                "effort":          "high",
                "affected_pages":  len(pages_with_readability),
                "total_pages":     total,
                "percentage":      100,
                "weight":          IMPACT_WEIGHTS["poor_readability"],
                "recommendation":  (
                    f"Average Flesch readability score is {avg_readability}/100 "
                    f"(below 50 indicates content that is difficult to read). "
                    f"Shorter sentences and simpler vocabulary improve both "
                    f"user engagement and search performance."
                ),
            })

    # ── Add signals from AI-classified pages ─────────────────────
    if classified_pages:
        _enrich_with_ai_signals(opportunities, classified_pages, total)

    # ── Rank by weight, return top 5 grouped by impact ───────────
    opportunities.sort(key=lambda x: x["weight"], reverse=True)

    # Group into high/medium/low
    high   = [o for o in opportunities if o["impact"] == "high"]
    medium = [o for o in opportunities if o["impact"] == "medium"]
    low    = [o for o in opportunities if o["impact"] == "low"]

    # Take top 5 across groups — prioritise high impact
    selected = []
    for group in [high, medium, low]:
        for item in group:
            if len(selected) < 5:
                # Add rank position
                item["rank"] = len(selected) + 1
                # Remove internal weight field before returning
                item.pop("weight", None)
                selected.append(item)

    return selected


def _enrich_with_ai_signals(
    opportunities: list,
    classified_pages: list,
    total_pages: int
) -> None:
    """
    Use AI-classified page data to enrich opportunity signals.
    Modifies opportunities list in place.

    Adds context from quality band distribution and dominant intent
    that raw page metrics can't detect on their own.
    """

    if not classified_pages:
        return

    # Quality band distribution
    bands = [p.quality_band for p in classified_pages if p.quality_band]
    poor_count = bands.count("Poor")
    needs_work_count = bands.count("Needs Work")

    # Add quality distribution context to thin_content if it exists
    thin_opp = next(
        (o for o in opportunities if o["id"] == "thin_content"), None
    )
    if thin_opp and poor_count >= 2:
        thin_opp["recommendation"] += (
            f" AI analysis of sampled pages confirms {poor_count} of 5 "
            f"classified pages score 'Poor' — content depth is the "
            f"primary driver."
        )

    if thin_opp and needs_work_count >= 2:
        thin_opp["recommendation"] += (
            f" AI analysis of sampled pages confirms {needs_work_count} of 5 "
            f"classified pages score 'Needs Work' — content depth is the "
            f"primary driver."
        )

    # Dominant content type signal
    content_types = [
        p.ai_content_type for p in classified_pages
        if p.ai_content_type
    ]
    if content_types:
        dominant = max(set(content_types), key=content_types.count)
        dominant_count = content_types.count(dominant)

        if dominant_count >= 3:
            # Site is heavily skewed toward one content type
            # Only flag if it's a potential mismatch
            intents = [
                p.page_intent for p in classified_pages
                if p.page_intent
            ]
            if intents:
                dominant_intent = max(set(intents), key=intents.count)
                if dominant == "landing_page" and dominant_intent == "informational":
                    # Landing pages should be transactional — flag this
                    opportunities.append({
                        "id":             "intent_mismatch",
                        "title":          "Landing pages showing informational intent",
                        "impact":         "medium",
                        "effort":         "medium",
                        "affected_pages": dominant_count,
                        "total_pages":    total_pages,
                        "percentage":     round(dominant_count / 5 * 100),
                        "weight":         70,
                        "recommendation": (
                            f"{dominant_count} of 5 sampled pages are classified as "
                            f"landing pages but show informational rather than "
                            f"transactional intent. Landing pages should drive "
                            f"conversions — review CTAs and page copy alignment."
                        ),
                    })


def build_summary_context(
    pages: list,
    classified_pages: list,
    opportunities: list,
    domain: str,
) -> dict:
    """
    Build the structured context dict we pass to GPT for
    executive summary generation. Doing the analysis here
    (not in the prompt) keeps the prompt small and focused.
    """

    total = len(pages)

    # Overall quality distribution
    bands = [p.quality_band for p in classified_pages if p.quality_band]
    band_counts = {
        "Poor":       bands.count("Poor"),
        "Needs Work": bands.count("Needs Work"),
        "Good":       bands.count("Good"),
        "Excellent":  bands.count("Excellent"),
    }

    # Average quality score
    scores = [p.quality_score for p in classified_pages if p.quality_score]
    avg_score = round(sum(scores) / len(scores)) if scores else 0

    # Average readability
    readability_scores = [
        p.readability_score for p in pages
        if p.readability_score is not None
    ]
    avg_readability = round(
        sum(readability_scores) / len(readability_scores), 1
    ) if readability_scores else 0

    # Top 3 opportunities for summary context
    top_3 = [o["title"] for o in opportunities[:3]]

    return {
        "domain":            domain,
        "total_pages":       total,
        "avg_quality_score": avg_score,
        "band_distribution": band_counts,
        "avg_readability":   avg_readability,
        "top_opportunities": top_3,
        "high_impact_count": sum(
            1 for o in opportunities if o["impact"] == "high"
        ),
    }