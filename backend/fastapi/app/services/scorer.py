"""
Page scoring algorithm.

Scores each page 0-100 based on SEO signals.
Lower score = more problems = more interesting to classify.

Used to select a representative sample of 5 pages:
  - 1 excellent  (score 71-100)
  - 2 mid        (score 41-70)
  - 2 poor       (score 0-40)

If a band has no pages, we fill from adjacent bands rather than
leaving slots empty. The user always gets 5 classified pages
(or all pages if fewer than 5 exist).
"""

from typing import List
from dataclasses import dataclass


@dataclass
class ScoredPage:
    page_id:    str
    score:      int
    band:       str   # "excellent" | "mid" | "poor"
    reasons:    List[str]


def score_page(page) -> ScoredPage:
    """
    Score a single page. Returns ScoredPage with score, band, and
    the specific reasons that contributed to the score.
    These reasons are passed to OpenAI so it can reference them
    in the classification rationale.
    """

    score   = 0
    reasons = []

    # ── +20: has meta description ─────────────────────────────────
    if page.meta_description and page.meta_description_length > 0:
        score += 20
    else:
        reasons.append("missing_meta_description")

    # ── +20: has H1 tag ───────────────────────────────────────────
    if page.h1_count == 1:
        score += 20
    elif page.h1_count == 0:
        reasons.append("missing_h1")
    else:
        # Multiple H1s is an SEO issue but less severe than none
        score += 10
        reasons.append("multiple_h1_tags")

    # ── +20: sufficient word count ────────────────────────────────
    if page.word_count and page.word_count >= 300:
        score += 20
    elif page.word_count and page.word_count >= 150:
        score += 10
        reasons.append("low_word_count")
    else:
        reasons.append("thin_content")

    # ── +20: unique title ─────────────────────────────────────────
    if not page.is_duplicate_title:
        score += 20
    else:
        reasons.append("duplicate_title")

    # ── +10: readable content ─────────────────────────────────────
    if page.readability_score and page.readability_score >= 50:
        score += 10
    elif page.readability_score and page.readability_score < 30:
        reasons.append("poor_readability")

    # ── +10: fast response ────────────────────────────────────────
    if page.response_time_ms and page.response_time_ms < 2000:
        score += 10
    elif page.response_time_ms and page.response_time_ms >= 3000:
        reasons.append("slow_response_time")

    # ── bonus deductions ──────────────────────────────────────────
    if page.is_duplicate_description:
        score = max(0, score - 10)
        reasons.append("duplicate_meta_description")

    if page.images_without_alt and page.images_without_alt > 0:
        reasons.append("images_missing_alt_text")

    # Cap score at 100
    score = min(100, max(0, score))

    # Determine band
    if score >= 71:
        band = "excellent"
    elif score >= 41:
        band = "mid"
    else:
        band = "poor"

    return ScoredPage(
        page_id=str(page.id),
        score=score,
        band=band,
        reasons=reasons,
    )


def select_pages_for_classification(pages: list, target: int = 5) -> list:
    """
    Select a representative sample of pages across quality bands.

    Target distribution:
      1 excellent (score 71-100)  — shows users what good looks like
      2 mid       (score 41-70)   — shows opportunity for improvement
      2 poor      (score 0-40)    — shows most critical issues

    Fallback: if a band is empty, fill slots from adjacent bands.
    Always returns `target` pages or fewer if the session has
    fewer total pages.

    Returns list of (page_object, ScoredPage) tuples.
    """

    if not pages:
        return []

    # Score all pages
    scored = [(page, score_page(page)) for page in pages]

    # Split into bands
    excellent = [(p, s) for p, s in scored if s.band == "excellent"]
    mid       = [(p, s) for p, s in scored if s.band == "mid"]
    poor      = [(p, s) for p, s in scored if s.band == "poor"]

    # Sort each band: best first within excellent, worst first within poor
    excellent.sort(key=lambda x: x[1].score, reverse=True)
    mid.sort(key=lambda x: x[1].score, reverse=True)
    poor.sort(key=lambda x: x[1].score)   # worst first

    # Build selection with target distribution: 1 excellent, 2 mid, 2 poor
    selected = []

    slots = [
        (excellent, 1),
        (mid,       2),
        (poor,      2),
    ]

    for band_list, quota in slots:
        selected.extend(band_list[:quota])

    # If we don't have enough pages across bands, fill remaining slots
    # from whatever is available (sorted by score to get variety)
    if len(selected) < min(target, len(pages)):
        selected_ids = {str(p.id) for p, _ in selected}
        remaining    = [(p, s) for p, s in scored if str(p.id) not in selected_ids]
        remaining.sort(key=lambda x: x[1].score, reverse=True)
        needed = min(target, len(pages)) - len(selected)
        selected.extend(remaining[:needed])

    return selected[:target]