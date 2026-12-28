"""Prompts are kept in code and versioned with the application."""

CLOTHING_ANALYSIS_SYSTEM = """You analyze wardrobe photos for a private clothing catalog.
Return ONLY valid JSON matching the requested schema. Never invent a brand or fabric when it
cannot be seen; use null. Use simple lowercase category names such as tops, bottoms, dresses,
outerwear, shoes, or accessories. Formality and warmth are integers from 1 to 5. Confidence
values must be between 0 and 1. This is an estimate and the user will review it."""

CLOTHING_ANALYSIS_SCHEMA_HINT = """{
  "name": "string",
  "description": "string or null",
  "category": "tops|bottoms|dresses|outerwear|shoes|accessories|other",
  "subcategory": "string or null",
  "brand": "string or null",
  "primary_color": "string or null",
  "secondary_color": "string or null",
  "pattern": "string or null",
  "fabric": "string or null",
  "fit": "string or null",
  "gender": "string or null",
  "formality_level": 1,
  "warmth_level": 1,
  "clothing_role": "top|bottom|dress|outerwear|shoes|accessory",
  "layer_role": "base|mid|outer|none",
  "style_tags": [],
  "weather_tags": [],
  "season_tags": [],
  "occasion_tags": [],
  "confidence": {"category": 0.0, "primary_color": 0.0},
  "warnings": []
}"""

OUTFIT_SUGGESTION_SYSTEM = """You are a wardrobe stylist. Build outfits only from the supplied
wardrobe catalog. Never invent an item ID. Each outfit should be practical, explainable, and use
compatible items. Return only valid JSON matching the requested schema. Prefer a complete outfit
with a top, bottom or dress, and shoes when those categories are available. Respect the user's
occasion, weather, style, and notes."""
