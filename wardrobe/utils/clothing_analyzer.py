"""
AI Clothing Image Analyzer.
Uses OpenAI Vision API when OPENAI_API_KEY is configured, and falls back to
genuine Pillow pixel color/pattern extraction + rule-based classification.
"""
import base64
import json
import os
from collections import Counter
from django.conf import settings
from PIL import Image, ImageStat

from .color_detection import detect_dominant_colors


CATEGORY_KEYWORDS = [
    ('Tops', 'T-Shirts', ['tshirt', 't-shirt', 'tee', 'polo']),
    ('Tops', 'Shirts', ['shirt', 'oxford', 'blouse', 'button', 'kurta', 'top']),
    ('Tops', 'Hoodies', ['hoodie', 'sweatshirt', 'sweater', 'cardigan']),
    ('Bottoms', 'Jeans', ['jean', 'denim']),
    ('Bottoms', 'Trousers', ['trouser', 'chino', 'pant', 'slack', 'jogger', 'short', 'skirt']),
    ('Dresses', 'Casual Dress', ['dress', 'gown', 'sundress', 'maxi', 'midi', 'saree', 'lehenga']),
    ('Footwear', 'Sneakers', ['sneaker', 'shoe', 'loafer', 'boot', 'heel', 'sandal', 'oxford']),
    ('Accessories', 'Bags', ['watch', 'belt', 'bag', 'hat', 'cap', 'scarf', 'sunglass', 'tie', 'jewelry']),
    ('Outerwear', 'Jackets', ['jacket', 'blazer', 'coat', 'trench', 'windbreaker']),
]


def _estimate_pattern_from_image(image_path):
    """Estimate fabric pattern using Pillow color entropy and local contrast."""
    try:
        with Image.open(image_path) as img:
            rgb = img.convert('RGB').resize((96, 96))
            # Center crop to focus on the garment rather than outer background
            crop = rgb.crop((16, 16, 80, 80))
            stat = ImageStat.Stat(crop)
            avg_stddev = sum(stat.stddev) / 3.0

            # Quantize to count distinct palette buckets
            quantized = crop.quantize(colors=12)
            palette_counts = Counter(quantized.getdata())
            significant_buckets = sum(1 for _, cnt in palette_counts.items() if cnt > 120)

            # Check horizontal vs vertical stripe bias
            px = crop.load()
            w, h = crop.size
            row_diff = 0
            col_diff = 0
            for y in range(1, h):
                for x in range(1, w):
                    r1, g1, b1 = px[x, y]
                    r2, g2, b2 = px[x - 1, y]
                    r3, g3, b3 = px[x, y - 1]
                    row_diff += abs(r1 - r2) + abs(g1 - g2) + abs(b1 - b2)
                    col_diff += abs(r1 - r3) + abs(g1 - g3) + abs(b1 - b3)

            if avg_stddev < 18 and significant_buckets <= 2:
                return 'solid'
            if col_diff > row_diff * 1.35 or row_diff > col_diff * 1.35:
                return 'striped'
            if significant_buckets >= 6 and avg_stddev > 42:
                return 'printed'
            if avg_stddev > 30:
                return 'textured'
            return 'solid'
    except Exception:
        return 'solid'


def _openai_vision_analysis(image_path, api_key):
    """Analyze garment photo using OpenAI Vision if configured."""
    try:
        from openai import OpenAI

        ext = os.path.splitext(image_path)[1].lower().lstrip('.') or 'jpeg'
        if ext == 'jpg':
            ext = 'jpeg'
        with open(image_path, 'rb') as f:
            b64 = base64.b64encode(f.read()).decode('ascii')

        client = OpenAI(api_key=api_key)
        prompt = (
            "Analyze this clothing photograph and return ONLY valid JSON with keys: "
            "category (one of: Tops, Bottoms, Dresses, Outerwear, Footwear, Accessories), "
            "subcategory (e.g. Shirts, T-Shirts, Jeans, Trousers, Sneakers, Casual Dress, Bags), "
            "primary_color (lowercase color name), "
            "secondary_color (lowercase color name or empty string), "
            "pattern (one of: solid, striped, checked, floral, printed, textured, denim, other), "
            "style (one of: casual, smart_casual, formal, party, ethnic, streetwear, sporty, bohemian, classic), "
            "season (one of: spring, summer, autumn, winter, all), "
            "occasion (one of: casual, formal, business, party, wedding, outdoor, sports, beach, home, date, college, travel), "
            "notes (short 1-sentence garment description)."
        )

        resp = client.chat.completions.create(
            model='gpt-4o-mini',
            messages=[
                {
                    'role': 'user',
                    'content': [
                        {'type': 'text', 'text': prompt},
                        {'type': 'image_url', 'image_url': {'url': f'data:image/{ext};base64,{b64}'}},
                    ],
                }
            ],
            max_tokens=250,
            temperature=0.2,
            response_format={'type': 'json_object'},
        )
        data = json.loads(resp.choices[0].message.content)
        data['source'] = 'openai_vision'
        return data
    except Exception:
        return None


def analyze_clothing_image(image_path, filename='', fallback_category=None):
    """
    Analyze a clothing photograph.
    Uses OpenAI Vision when configured with a valid key; otherwise performs
    real Pillow color/pattern extraction combined with rule-based inference.
    """
    colors = detect_dominant_colors(image_path, num_colors=3)
    primary_color = colors[0]['name'] if colors and colors[0]['name'] != 'unknown' else 'navy'
    color_hex = colors[0]['hex'] if colors else '#808080'
    secondary_color = colors[1]['name'] if len(colors) > 1 and colors[1]['name'] not in ('unknown', primary_color) else ''

    api_key = (getattr(settings, 'OPENAI_API_KEY', '') or '').strip()
    if api_key and api_key != 'your-openai-api-key':
        vision_data = _openai_vision_analysis(image_path, api_key)
        if vision_data:
            vision_data.setdefault('color_hex', color_hex)
            vision_data.setdefault('primary_color', primary_color)
            vision_data.setdefault('secondary_color', secondary_color)
            return vision_data

    # Local Pillow + rule-based fallback (transparent, never fake)
    pattern = _estimate_pattern_from_image(image_path)
    fname_lower = (filename or os.path.basename(image_path)).lower()

    inferred_cat = fallback_category or 'Tops'
    inferred_subcat = ''
    for cat_name, sub_name, keywords in CATEGORY_KEYWORDS:
        if any(kw in fname_lower for kw in keywords):
            inferred_cat = cat_name
            inferred_subcat = sub_name
            if 'jean' in fname_lower or 'denim' in fname_lower:
                pattern = 'denim'
            break

    # Infer style & occasion from category, pattern, and filename
    style = 'casual'
    occasion = 'casual'
    season = 'all'

    if any(w in fname_lower for w in ['formal', 'oxford', 'blazer', 'trouser', 'suit', 'heel', 'tie']):
        style = 'formal'
        occasion = 'business'
    elif any(w in fname_lower for w in ['kurta', 'saree', 'lehenga', 'ethnic', 'sherwani']):
        style = 'ethnic'
        occasion = 'wedding'
    elif any(w in fname_lower for w in ['party', 'gown', 'sequin']):
        style = 'party'
        occasion = 'party'
    elif any(w in fname_lower for w in ['hoodie', 'sneaker', 'jogger', 'sport', 'gym']):
        style = 'sporty'
        occasion = 'casual'
    elif inferred_cat == 'Tops' and pattern == 'solid' and primary_color in ('white', 'black', 'navy', 'beige'):
        style = 'smart_casual'
        occasion = 'casual'

    if any(w in fname_lower for w in ['winter', 'coat', 'sweater', 'hoodie', 'jacket', 'wool']):
        season = 'winter'
    elif any(w in fname_lower for w in ['summer', 'linen', 'tank', 'short', 'sundress']):
        season = 'summer'

    return {
        'category': inferred_cat,
        'subcategory': inferred_subcat,
        'primary_color': primary_color,
        'secondary_color': secondary_color,
        'color_hex': color_hex,
        'pattern': pattern,
        'style': style,
        'season': season,
        'occasion': occasion,
        'source': 'local_pillow_rules',
        'notes': (
            f"Analyzed locally via Pillow pixel extraction ({primary_color}"
            + (f" / {secondary_color}" if secondary_color else "")
            + f", {pattern} pattern) and rule-based classification. Edit any field if needed."
        ),
    }


def apply_analysis_to_item(item, analysis, set_category_if_empty=True):
    """Apply an analysis dictionary to a ClothingItem instance and save it."""
    from wardrobe.models import Category, Subcategory, ClothingItem

    if not item.color and analysis.get('primary_color'):
        item.color = analysis['primary_color']
    if analysis.get('color_hex'):
        item.color_hex = analysis['color_hex']
    if not item.secondary_color and analysis.get('secondary_color'):
        item.secondary_color = analysis['secondary_color']

    valid_patterns = dict(ClothingItem.PATTERN_CHOICES)
    if analysis.get('pattern') in valid_patterns:
        item.pattern = analysis['pattern']

    valid_styles = dict(ClothingItem.STYLE_CHOICES)
    if analysis.get('style') in valid_styles:
        item.style_tag = analysis['style']

    valid_seasons = dict(ClothingItem.SEASON_CHOICES)
    if analysis.get('season') in valid_seasons:
        item.season = analysis['season']

    valid_occasions = dict(ClothingItem.OCCASION_CHOICES)
    if analysis.get('occasion') in valid_occasions:
        item.occasion = analysis['occasion']

    if set_category_if_empty and not item.category and analysis.get('category'):
        cat = Category.objects.filter(name__iexact=analysis['category']).first()
        if cat:
            item.category = cat
            if analysis.get('subcategory') and not item.subcategory:
                sub = Subcategory.objects.filter(category=cat, name__iexact=analysis['subcategory']).first()
                if sub:
                    item.subcategory = sub

    item.ai_analyzed = True
    item.ai_analysis_notes = analysis.get('notes', '')
    item.save()
    return item
