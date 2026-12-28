"""Prompts are kept in code and versioned with the application."""

from __future__ import annotations

CLOTHING_ANALYSIS_SCHEMA_HINT = """{
  "name": "string",
  "description": "string or null",
  "category": "exact configured category name or slug",
  "subcategory": "exact configured subcategory name or slug, or null",
  "brand": "string or null",
  "primary_color": "string or null",
  "secondary_color": "string or null",
  "pattern": "string or null",
  "fabric": "string or null",
  "fit": "string or null",
  "gender": "string or null",
  "formality_level": 1,
  "warmth_level": 1,
  "clothing_role": "top|bottom|dress|outerwear|ethnic|shoes|accessory",
  "layer_role": "base|mid|outer|none",
  "style_tags": [],
  "weather_tags": [],
  "season_tags": [],
  "occasion_tags": [],
  "confidence": {"category": 0.0, "primary_color": 0.0},
  "warnings": []
}"""

CLOTHING_ANALYSIS_SYSTEM = """You analyze wardrobe photos for a private clothing catalog.
Return ONLY valid JSON matching the requested schema. Never invent a brand or category.
Do NOT claim exact fibre composition (for example "100% cotton" or "pure silk") from appearance
alone; use null when fabric cannot be reliably identified, or describe only visually obvious
texture/weave. Use null for any uncertain subcategory.
For Indian ethnic clothing:
- Classify mandarin-collar sleeveless festive/ethnic buttoned jackets as Ethnic Wear > Nehru Jackets
  (or Ethnic Wear > Traditional Vests / Waistcoats), NOT generic Outerwear > Jackets or Vests.
- Classify long tunic-style Indian garments (kurtas, kurtis) with straight/side-slit hems or
  mandarin/notched collars as Ethnic Wear > Kurtas, NOT generic Tops > Shirts.
- Classify sherwanis, bandhgalas, and matching ethnic sets under Ethnic Wear.
Formality and warmth are integers from 1 to 5. Confidence values must be between 0 and 1.
This is an estimate and the user will review it."""


def format_taxonomy_for_prompt(taxonomy: list[dict] | None) -> str:
    """Render the configured category/subcategory tree for prompt grounding."""
    if not taxonomy:
        return "No taxonomy list was supplied. Choose the closest standard category or 'Other'."
    lines: list[str] = ["Configured wardrobe taxonomy (use ONLY these exact names):"]
    for entry in taxonomy:
        cat_name = str(entry.get("name") or "").strip()
        if not cat_name:
            continue
        subs = [
            str(sub.get("name") if isinstance(sub, dict) else sub).strip()
            for sub in (entry.get("subcategories") or [])
        ]
        subs = [s for s in subs if s]
        if subs:
            lines.append(f"- {cat_name}: {', '.join(subs)}")
        else:
            lines.append(f"- {cat_name}")
    lines.append(
        "Never invent a category outside this list. "
        "If no subcategory clearly fits, set subcategory to null."
    )
    return "\n".join(lines)


def build_clothing_analysis_system(taxonomy: list[dict] | None = None) -> str:
    """Build the vision system prompt grounded in the configured taxonomy."""
    if not taxonomy:
        return CLOTHING_ANALYSIS_SYSTEM
    return f"{CLOTHING_ANALYSIS_SYSTEM}\n\n{format_taxonomy_for_prompt(taxonomy)}"


def build_clothing_analysis_prompt(taxonomy: list[dict] | None = None) -> str:
    """Build the vision user prompt with optional dynamic taxonomy constraints."""
    taxonomy_block = f"\n\n{format_taxonomy_for_prompt(taxonomy)}" if taxonomy else ""
    return (
        "Analyze this single clothing item photo. Fill the schema as accurately as possible.\n"
        "Use null for values you cannot infer reliably, especially exact fabric composition.\n"
        "Choose category and subcategory ONLY from the configured taxonomy."
        f"{taxonomy_block}\n\nSchema example:\n{CLOTHING_ANALYSIS_SCHEMA_HINT}"
    )


OUTFIT_SUGGESTION_SYSTEM = """You are a wardrobe stylist. Build outfits only from the supplied
wardrobe catalog. Never invent an item ID. Each outfit should be practical, explainable, and use
compatible items. Return only valid JSON matching the requested schema. Prefer a complete outfit
with a top, bottom or dress, and shoes when those categories are available. Respect the user's
occasion, weather, style, and notes."""
