"""
Executive summary generator.

Takes pre-computed opportunity data and generates a professional
SEO executive summary using GPT-4o-mini.

One OpenAI call per crawl session — cheap and fast.
The analysis is already done by opportunity_detector.py so
GPT only needs to write the narrative.
"""

import logging
from openai import OpenAI
import os
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

SUMMARY_MODEL = "gpt-4o-mini"


def build_summary_prompt(context: dict) -> str:
    """
    Build the executive summary prompt.
    Passes pre-computed metrics so GPT writes narrative,
    not analysis — keeps token usage minimal.
    """

    top_opps = "\n".join(
        f"  - {opp}" for opp in context["top_opportunities"]
    ) or "  - No critical issues detected"

    band_dist = context["band_distribution"]

    return f"""You are a senior SEO consultant writing a technical briefing for an SEO professional.
Write a concise executive summary (3-4 sentences) for a site audit report.

AUDIT DATA:
- Domain: {context['domain']}
- Total pages crawled: {context['total_pages']}
- Average quality score: {context['avg_quality_score']}/100
- Quality distribution: {band_dist['Poor']} Poor, {band_dist['Needs Work']} Needs Work, {band_dist['Good']} Good, {band_dist['Excellent']} Excellent
- Average Flesch readability: {context['avg_readability']}/100
- High-impact issues found: {context['high_impact_count']}
- Top 3 priority issues:
{top_opps}

REQUIREMENTS:
- Write for an SEO professional — use technical terminology freely
- Reference the actual numbers from the audit data above
- Be direct and VERY specific — no generic filler phrases
- End with the single highest-leverage action they should take first
- Do NOT use bullet points — write in flowing prose only
- Maximum 4 sentences

Respond with the summary text only. No preamble, no labels."""


def generate_executive_summary(context: dict) -> str:
    """
    Generate executive summary using GPT-4o-mini.
    Returns the summary string, or a fallback if generation fails.
    """

    try:
        response = client.chat.completions.create(
            model=SUMMARY_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a senior SEO consultant. "
                        "Write concise, data-driven technical summaries. "
                        "Always reference specific numbers. Never use generic phrases."
                    ),
                },
                {
                    "role": "user",
                    "content": build_summary_prompt(context),
                },
            ],
            temperature=0.3,    # Slightly higher than classifier — allows for more natural language
            max_tokens=200,     # Executive summary should be concise
        )

        return response.choices[0].message.content.strip()

    except Exception as e:
        logger.error(f"Executive summary generation failed: {e}")

        # Fallback — rule-based summary if OpenAI fails
        return (
            f"Audit of {context['domain']} ({context['total_pages']} pages) "
            f"returned an average quality score of {context['avg_quality_score']}/100. "
            f"{context['high_impact_count']} high-impact issues were detected. "
            f"Priority action: {context['top_opportunities'][0] if context['top_opportunities'] else 'review site structure'}."
        )