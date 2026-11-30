"""
AI Fashion Assistant utility.
Uses OpenAI API with rule-based fallback.
"""
from django.conf import settings


def get_wardrobe_context(user):
    """Build a text summary of the user's wardrobe for AI context."""
    from wardrobe.models import ClothingItem, Outfit

    items = ClothingItem.objects.filter(user=user, status='available').select_related('category')[:50]
    outfits = Outfit.objects.filter(user=user)[:10]

    item_summary = []
    for item in items:
        desc = f"{item.name}"
        if item.color:
            desc += f" ({item.color})"
        if item.category:
            desc += f" [{item.category.name}]"
        item_summary.append(desc)

    outfit_summary = [outfit.name for outfit in outfits]

    context = f"""User's Wardrobe:
Clothing Items ({len(item_summary)} available):
{', '.join(item_summary[:30])}

Saved Outfits:
{', '.join(outfit_summary) if outfit_summary else 'No saved outfits yet'}
"""
    return context


def ai_fashion_response(user, message):
    """
    Get AI fashion assistant response.
    Uses OpenAI if API key is configured, otherwise uses rule-based fallback.
    """
    api_key = getattr(settings, 'OPENAI_API_KEY', '')

    if api_key:
        return openai_response(user, message, api_key)
    else:
        return rule_based_response(user, message)


def openai_response(user, message, api_key):
    """Get response from OpenAI API."""
    try:
        import openai
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        wardrobe_context = get_wardrobe_context(user)

        system_prompt = f"""You are OUTFIT AI, a personal fashion assistant. You help users style outfits from their wardrobe.
Be helpful, friendly, and give practical fashion advice.

{wardrobe_context}

Always suggest outfits using items from the user's actual wardrobe when possible.
Keep responses concise and actionable."""

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": message}
            ],
            max_tokens=500,
            temperature=0.7
        )
        return response.choices[0].message.content
    except Exception as e:
        return rule_based_response(user, message)


def rule_based_response(user, message):
    """Rule-based fashion assistant fallback grounded in the user's real wardrobe."""
    from wardrobe.models import ClothingItem, Outfit
    from wardrobe.utils.color_detection import COLOR_NAMES, get_complementary_colors, calculate_color_compatibility
    from wardrobe.utils.recommendations import generate_dynamic_recommendations, get_current_season

    message_lower = message.lower()

    items = list(ClothingItem.objects.filter(user=user, status='available').select_related('category'))

    if not items:
        return ("I'd love to help you style outfits, but your available wardrobe is currently empty! "
                "Add a few clean clothing items to your digital wardrobe, and I'll generate tailored outfit combinations for you.")

    def describe_items(item_list, max_items=5):
        return ', '.join([f"**{item.name}**{' (' + item.color + ')' if item.color else ''}" for item in item_list[:max_items]])

    # 1. Color matching queries ("Which colors match my black trousers?")
    if any(w in message_lower for w in ['which color', 'colors match', 'match my', 'goes with', 'pair with']):
        matched_item = next((i for i in items if i.name.lower() in message_lower), None)
        detected_color = next((c for c in COLOR_NAMES.keys() if c in message_lower), None)
        target_color = (matched_item.color if matched_item and matched_item.color else detected_color) or 'neutral'
        complements = get_complementary_colors(target_color)

        matching_wardrobe = [
            i for i in items
            if i != matched_item and i.color and any(c in i.color.lower() for c in complements)
        ]
        response = f"🎨 **Color Pairing Guide for {(matched_item.name if matched_item else target_color.title())}:**\n\n"
        response += f"Best matching colors: **{', '.join(c.title() for c in complements)}**.\n\n"
        if matching_wardrobe:
            response += f"From your wardrobe, try pairing with: {describe_items(matching_wardrobe, 6)}\n\n"
        response += "💡 **Tip:** Stick to 2 main tones plus 1 neutral anchor for a crisp, editorial look."
        return response

    # 2. Presentation / interview / college formal
    if any(w in message_lower for w in ['presentation', 'interview', 'viva', 'college', 'campus', 'university']):
        smart_items = [i for i in items if i.occasion in ['business', 'formal', 'college', 'casual']]
        recs = generate_dynamic_recommendations(user, ClothingItem.objects.filter(user=user, status='available', occasion__in=['business', 'formal', 'college', 'casual']))
        response = "🎓 **Presentation & Campus Outfit Recommendation:**\n\n"
        if recs:
            response += f"Recommended look: {describe_items(recs[0]['items'])}\n*Match Score: {recs[0]['score']}%*\n\n"
        elif smart_items:
            response += f"From your closet: {describe_items(smart_items)}\n\n"
        response += "✨ **Presentation Tip:** Choose structured, wrinkle-free pieces in calm neutrals (white, navy, charcoal, beige) and comfortable closed footwear."
        return response

    # 3. Winter / Summer / Seasonal packing
    if any(w in message_lower for w in ['pack', 'trip', 'travel', 'vacation', 'winter', 'summer']):
        target_season = 'winter' if 'winter' in message_lower else 'summer' if 'summer' in message_lower else None
        if target_season:
            pack_items = [i for i in items if i.season in [target_season, 'all']][:7]
            response = f"🧳 **{target_season.title()} Packing & Outfit Guide from Your Wardrobe:**\n\n"
        else:
            pack_items = [i for i in items if i.occasion in ['travel', 'casual']][:7] or items[:7]
            response = "✈️ **Travel Packing Suggestions from Your Wardrobe:**\n\n"
        if pack_items:
            response += f"Pack these available pieces: {describe_items(pack_items, 7)}\n\n"
        response += "💡 **Packing Rule:** Choose mix-and-match layers in a 3-color palette and use the **Travel Planner** to check items off."
        return response

    # 4. Formal / Wedding / Party
    if any(w in message_lower for w in ['wedding', 'formal', 'party', 'business', 'office', 'event']):
        occ = 'wedding' if 'wedding' in message_lower else 'business' if 'business' in message_lower else 'formal' if 'formal' in message_lower else 'party'
        formal_qs = ClothingItem.objects.filter(user=user, status='available', occasion__in=[occ, 'formal', 'business', 'party'])
        recs = generate_dynamic_recommendations(user, formal_qs, occasion=occ)
        response = f"👔 **{occ.title()} Outfit Suggestions from Your Wardrobe:**\n\n"
        if recs:
            for idx, r in enumerate(recs[:2], 1):
                response += f"**Option {idx}:** {describe_items(r['items'])} (*{r['score']}% match*)\n"
            response += "\n"
        else:
            formal_list = list(formal_qs[:6]) or items[:5]
            response += f"Available pieces: {describe_items(formal_list)}\n\n"
        response += "✨ **Tip:** Pair dark tailored bottoms with crisp light tops and polished shoes."
        return response

    # 5. Casual / Weekend / Today
    if any(w in message_lower for w in ['today', 'wear today', 'what should i wear', 'weekend', 'casual', 'suggest', 'outfit', 'combination']):
        season = get_current_season()
        qs = ClothingItem.objects.filter(user=user, status='available')
        if 'weekend' in message_lower or 'casual' in message_lower:
            casual_qs = qs.filter(occasion__in=['casual', 'outdoor', 'home'])
            if casual_qs.exists():
                qs = casual_qs
        recs = generate_dynamic_recommendations(user, qs, season=season)
        response = "🌟 **Curated Outfit Ideas from Your Wardrobe:**\n\n"
        if recs:
            for idx, r in enumerate(recs[:3], 1):
                response += f"**Look {idx}:** {describe_items(r['items'])} — *{r['score']}% compatibility*\n"
            response += "\n"
        else:
            response += f"Try styling: {describe_items(items[:5])}\n\n"
        response += "💫 Save your favorite combination in the **Outfit Studio** or schedule it on your **Calendar**!"
        return response

    # 6. Generic fallback referencing user's wardrobe count
    return (
        f"👋 **OUTFIT AI Fashion Assistant**\n\n"
        f"You currently have **{len(items)} clean, available pieces** ready to style. Try asking:\n"
        f"- **\"What should I wear for a college presentation?\"**\n"
        f"- **\"Suggest a casual weekend outfit\"**\n"
        f"- **\"Which colors match my black trousers?\"**\n"
        f"- **\"Suggest a formal outfit from my wardrobe\"**\n"
        f"- **\"What clothes should I pack for winter?\"**"
    )


STYLE_TIPS = {
    'classic': {
        'label': 'Classic & Timeless',
        'palette': ['white', 'navy', 'black', 'beige', 'cream'],
        'tip': 'Focus on clean tailoring, structured layers, and timeless neutral tones.',
    },
    'casual_chic': {
        'label': 'Casual Chic',
        'palette': ['white', 'blue', 'beige', 'pink', 'tan', 'gray'],
        'tip': 'Pair effortless basics with one elevated layer or polished footwear.',
    },
    'minimalist': {
        'label': 'Minimalist Neutral',
        'palette': ['white', 'black', 'gray', 'beige', 'cream', 'khaki'],
        'tip': 'Stick to a cohesive monochrome or two-tone neutral palette.',
    },
    'streetwear': {
        'label': 'Modern Streetwear',
        'palette': ['black', 'gray', 'white', 'blue', 'olive', 'red'],
        'tip': 'Balance relaxed proportions with crisp sneakers and statement outerwear.',
    },
    'formal': {
        'label': 'Sharp & Formal',
        'palette': ['navy', 'black', 'white', 'gray', 'maroon'],
        'tip': 'Keep silhouettes sharp and finish with leather accessories.',
    },
    'bohemian': {
        'label': 'Relaxed Bohemian',
        'palette': ['cream', 'tan', 'olive', 'pink', 'brown', 'yellow'],
        'tip': 'Embrace soft textures, warm earthy hues, and effortless layering.',
    },
    'sporty': {
        'label': 'Athleisure & Sporty',
        'palette': ['black', 'gray', 'navy', 'white', 'teal'],
        'tip': 'Combine breathable tops, comfortable bottoms, and clean sneakers.',
    },
}


def generate_style_suggestions(user, occasion='casual', season='all', style='casual_chic'):
    """
    Generate structured outfit suggestions using existing available wardrobe items.
    Uses rule-based style matching so it works reliably without any external API key.
    """
    from wardrobe.models import ClothingItem
    from wardrobe.utils.recommendations import generate_dynamic_recommendations

    available_items = ClothingItem.objects.filter(
        user=user,
        status='available'
    ).select_related('category')

    if not available_items.exists():
        return {
            'suggestions': [],
            'style_info': STYLE_TIPS.get(style, STYLE_TIPS['casual_chic']),
            'note': 'Add available items to your wardrobe to generate personalized style combinations.',
        }

    filtered = available_items
    if occasion:
        occ_qs = filtered.filter(occasion=occasion)
        if occ_qs.exists():
            filtered = occ_qs
    if season and season != 'all':
        sea_qs = filtered.filter(season__in=[season, 'all'])
        if sea_qs.exists():
            filtered = sea_qs

    recs = generate_dynamic_recommendations(user, filtered, occasion=occasion, season=season)
    if not recs:
        recs = generate_dynamic_recommendations(user, available_items, occasion=occasion, season=season)

    style_info = STYLE_TIPS.get(style, STYLE_TIPS['casual_chic'])
    preferred_colors = style_info['palette']

    for rec in recs:
        item_colors = [(i.color or '').lower() for i in rec['items']]
        style_bonus = sum(1 for c in item_colors if any(pc in c for pc in preferred_colors)) * 4
        rec['score'] = min(100, rec['score'] + style_bonus)
        rec['style_note'] = style_info['tip']

    recs.sort(key=lambda x: x['score'], reverse=True)
    return {
        'suggestions': recs[:4],
        'style_info': style_info,
        'note': f"Styled for {occasion.title()} in {season.title() if season != 'all' else 'All Seasons'} ({style_info['label']}).",
    }
