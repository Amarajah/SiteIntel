"""
OpenAI classification service.

Sends page data to GPT-4o-mini and returns structured classification results.
Each page is classified independently in its own API call — this gives
better results than batch prompting and keeps token usage predictable.
"""

import os
import json
import logging
from datetime import datetime, timezone
from typing import Optional

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

CLASSIFICATION_MODEL = "gpt-4o-mini"

# Maps internal issue keys to human-readable labels for the prompt
ISSUE_DESCRIPTIONS = {
    "missing_meta_description": "no meta description",
    "duplicate_title":          "duplicate page title",
    "duplicate_meta_description": "duplicate meta description",
    "thin_content":             "very thin content (under 150 words)",
    "low_word_count":           "low word count (150-299 words)",
    "missing_h1":               "no H1 heading tag",
    "multiple_h1_tags":         "multiple H1 tags on one page",
    "poor_readability":         "poor readability score",
    "slow_response_time":       "slow page load time",
    "images_missing_alt_text":  "images missing alt text",
}


def build_prompt(page, scored_page) -> str:
    """
    Build the classification prompt for a single page.
    Includes the page's 14 signal fields + pre-computed SEO issues
    so GPT has concrete evidence to reason from.
    """

    issues_text = ", ".join(
        ISSUE_DESCRIPTIONS.get(i, i) for i in scored_page.reasons
    ) or "none detected"

    return f"""You are an expert SEO analyst. Classify the following web page based on the data provided.
Be specific and evidence-based in your reasoning — reference the actual numbers from the page data.

PAGE DATA:
- URL: {page.url}
- Title: {page.title or "MISSING"}
- Title length: {page.title_length} characters
- Meta description: {page.meta_description or "MISSING"}
- Meta description length: {page.meta_description_length} characters
- Word count: {page.word_count}
- Sentence count: {page.sentence_count}
- Readability score: {page.readability_score} (Flesch scale: 0=hardest, 100=easiest)
- H1 tags: {page.h1_count}
- H2 tags: {page.h2_count}
- Images total: {page.image_count}
- Images missing alt text: {page.images_without_alt}
- Response time: {page.response_time_ms}ms
- Duplicate title: {page.is_duplicate_title}
- Duplicate meta: {page.is_duplicate_description}
- Pre-computed SEO issues: {issues_text}
- Pre-computed quality score: {scored_page.score}/100

Respond ONLY with a valid JSON object in exactly this format (no markdown, no explanation outside JSON):

{{
  "ai_content_type": "<one of: blog_post, product_page, landing_page, about, other>",
  "content_depth": "<one of: thin, moderate, substantial>",
  "page_intent": "<one of: informational, transactional, navigational>",
  "seo_issues": ["<issue_key_1>", "<issue_key_2>"],
  "quality_score": <integer 0-100>,
  "quality_band": "<one of: Poor, Needs Work, Good, Excellent>",
  "summary": "<2-3 sentence paragraph explaining what this page is, what SEO problems it has, and why it received this quality score. Be specific — reference the actual word count, readability score, and other numbers.>",
  "recommendations": [
    "<specific actionable recommendation 1>",
    "<specific actionable recommendation 2>",
    "<specific actionable recommendation 3>"
  ]
}}

IMPORTANT: For quality_band, use these exact rules based on quality_score:
- Score 90-100 → Excellent
- Score 75-89 → Good  
- Score 50-74 → Needs Work
- Score 0-49 → Poor

For seo_issues, use only these exact keys where applicable:
missing_meta, duplicate_title, duplicate_meta, low_word_count, thin_content,
missing_h1, multiple_h1, missing_alt_text, slow_response, poor_readability"""


def parse_classification_response(response_text: str) -> Optional[dict]:
    """
    Parse GPT's JSON response safely.
    GPT occasionally wraps JSON in markdown code fences — strip those first.
    """
    # Strip markdown fences if present
    text = response_text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove first line (```json) and last line (```)
        text = "\n".join(lines[1:-1])

    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse GPT response as JSON: {e}")
        logger.error(f"Raw response: {response_text[:500]}")
        return None


def classify_page(page, scored_page) -> Optional[dict]:
    """
    Classify a single page using GPT-4o-mini.
    Returns a dict with all AI classification fields,
    or None if classification fails.
    """
    try:
        prompt = build_prompt(page, scored_page)

        response = client.chat.completions.create(
            model=CLASSIFICATION_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an SEO expert who provides accurate, evidence-based "
                        "page classifications. Always respond with valid JSON only."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            temperature=0.2,     # Low temperature = consistent, factual outputs
            max_tokens=600,      # Enough for full JSON response, not wasteful
            response_format={"type": "json_object"},  # Force JSON output
        )

        raw = response.choices[0].message.content
        result = parse_classification_response(raw)

        if not result:
            return None

        # Combine summary + recommendations into ai_summary field
        summary_text       = result.get("summary", "")
        recommendations    = result.get("recommendations", [])
        rec_text           = "\n".join(f"• {r}" for r in recommendations)
        full_summary       = f"{summary_text}\n\n{rec_text}" if rec_text else summary_text

        return {
            "ai_content_type":      result.get("ai_content_type"),
            "content_depth":        result.get("content_depth"),
            "page_intent":          result.get("page_intent"),
            "seo_issues":           result.get("seo_issues", []),
            "quality_score":        result.get("quality_score"),
            "quality_band":         result.get("quality_band"),
            "ai_summary":           full_summary,
            "classified_at":        datetime.now(timezone.utc),
            "classification_model": CLASSIFICATION_MODEL,
        }

    except Exception as e:
        logger.error(f"OpenAI classification failed for page {page.id}: {e}")
        return None