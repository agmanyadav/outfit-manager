"""
Smart outfit recommendation engine.
Uses rule-based logic with weather API integration.
"""
import requests
from django.conf import settings
from django.utils import timezone
from datetime import date


def get_weather(city='Mumbai'):
    """Fetch current weather data from OpenWeatherMap."""
    api_key = getattr(settings, 'WEATHER_API_KEY', '')
    if not api_key:
        return None
    try:
        url = f'https://api.openweathermap.org/data/2.5/weather?q={city}&appid={api_key}&units=metric'
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            return {
                'city': data['name'],
                'temperature': round(data['main']['temp']),
                'feels_like': round(data['main']['feels_like']),
                'description': data['weather'][0]['description'].capitalize(),
                'icon': data['weather'][0]['icon'],
                'humidity': data['main']['humidity'],
                'wind_speed': round(data['wind']['speed'], 1),
                'condition': data['weather'][0]['main'].lower(),
            }
    except Exception:
        pass
    return None


def get_current_season():
    month = date.today().month
    if month in [3, 4, 5]:
        return 'spring'
    elif month in [6, 7, 8]:
        return 'summer'
    elif month in [9, 10, 11]:
        return 'autumn'
    else:
        return 'winter'


def temperature_to_season(temp):
    if temp is None:
        return get_current_season()
    if temp >= 30:
        return 'summer'
    elif temp >= 20:
        return 'spring'
    elif temp >= 10:
        return 'autumn'
    else:
        return 'winter'


def get_weather_appropriate_items(user_items, weather):
    """Filter items appropriate for the weather condition."""
    if not weather:
        return user_items

    temp = weather.get('temperature')
    condition = weather.get('condition', '')
    season = temperature_to_season(temp)

    # Filter by season
    appropriate = user_items.filter(
        status='available'
    ).filter(
        season__in=[season, 'all']
    )

    # For rain/cold: prefer jackets, boots
    if condition in ['rain', 'drizzle', 'thunderstorm']:
        # In recommendations, prefer waterproof/covered items
        pass

    return appropriate


STYLE_PALETTES = {
    'classic': ['white', 'navy', 'black', 'beige', 'cream'],
    'casual_chic': ['white', 'blue', 'beige', 'pink', 'tan', 'gray'],
    'minimalist': ['white', 'black', 'gray', 'beige', 'cream', 'khaki'],
    'streetwear': ['black', 'gray', 'white', 'blue', 'olive', 'red'],
    'formal': ['navy', 'black', 'white', 'gray', 'maroon'],
    'bohemian': ['cream', 'tan', 'olive', 'pink', 'brown', 'yellow'],
    'sporty': ['black', 'gray', 'navy', 'white', 'teal'],
}

LOOK_TYPE_OCCASIONS = {
    'formal': ['formal', 'business', 'wedding'],
    'smart_casual': ['business', 'casual', 'date', 'college'],
    'casual': ['casual', 'home', 'outdoor', 'beach', 'college', 'travel'],
}


def recommend_outfits(user, occasion=None, season=None, preferred_color=None, style=None, look_type=None, weather=None, limit=6):
    """
    Main recommendation function.
    Returns list of outfit recommendations using only available wardrobe items,
    including color, occasion, seasonal, and style explanations.
    """
    from wardrobe.models import ClothingItem, Outfit

    available_items = ClothingItem.objects.filter(
        user=user,
        status='available',
    ).select_related('category')

    effective_season = season
    if not effective_season and weather:
        effective_season = temperature_to_season(weather.get('temperature'))

    if occasion:
        occasion_filtered = available_items.filter(occasion=occasion)
        if occasion_filtered.exists():
            available_items = occasion_filtered
    elif look_type and look_type in LOOK_TYPE_OCCASIONS:
        look_filtered = available_items.filter(occasion__in=LOOK_TYPE_OCCASIONS[look_type])
        if look_filtered.exists():
            available_items = look_filtered

    if effective_season and effective_season != 'all':
        season_filtered = available_items.filter(season__in=[effective_season, 'all'])
        if season_filtered.exists():
            available_items = season_filtered

    preferred_color_clean = (preferred_color or '').strip().lower()

    # Try existing saved outfits whose items are ALL available
    existing_outfits = Outfit.objects.filter(user=user).prefetch_related('items')
    if occasion:
        existing_outfits = existing_outfits.filter(occasion=occasion)
    elif look_type and look_type in LOOK_TYPE_OCCASIONS:
        existing_outfits = existing_outfits.filter(occasion__in=LOOK_TYPE_OCCASIONS[look_type])
    if effective_season and effective_season != 'all':
        existing_outfits = existing_outfits.filter(season__in=[effective_season, 'all'])

    valid_outfits = []
    for outfit in existing_outfits[:20]:
        items = list(outfit.items.all())
        if items and all(item.status == 'available' for item in items):
            score = outfit.compatibility_score or 72
            reasons = [f"All {len(items)} pieces are clean & available"]
            if outfit.rating:
                score = (score + outfit.rating * 20) // 2
                reasons.append(f"Rated {outfit.rating}/5 in your wardrobe")
            if preferred_color_clean and any(preferred_color_clean in (i.color or '').lower() for i in items):
                score += 8
                reasons.append(f"Features your preferred {preferred_color_clean.title()} tone")
            if effective_season and effective_season != 'all':
                reasons.append(f"Suitable for {effective_season.title()}")
            if outfit.last_worn:
                days_since = (date.today() - outfit.last_worn).days
                if days_since < 7:
                    score -= 12
            valid_outfits.append({
                'outfit': outfit,
                'items': items,
                'score': max(45, min(100, score)),
                'type': 'saved',
                'occasion': outfit.get_occasion_display(),
                'season': outfit.get_season_display(),
                'description': outfit.description or f"Saved look with {len(items)} coordinated pieces.",
                'reasons': reasons[:3],
            })

    valid_outfits.sort(key=lambda x: x['score'], reverse=True)

    # Generate dynamic combinations from available wardrobe items
    if len(valid_outfits) < limit:
        dynamic = generate_dynamic_recommendations(
            user,
            available_items,
            occasion=occasion,
            season=effective_season,
            preferred_color=preferred_color_clean,
            style=style,
            look_type=look_type,
            weather=weather,
        )
        valid_outfits.extend(dynamic)

    return valid_outfits[:limit]


def generate_dynamic_recommendations(user, available_items, occasion=None, season=None,
                                     preferred_color=None, style=None, look_type=None, weather=None):
    """Generate outfit recommendations by combining available wardrobe items across categories and colors."""
    from django.db.models import Q
    from wardrobe.utils.color_detection import calculate_color_compatibility

    recommendations = []

    tops = available_items.filter(
        Q(category__slug__in=['tops', 'shirts', 'blouses', 't-shirts', 'sweaters']) |
        Q(category__name__icontains='top') |
        Q(name__icontains='shirt') | Q(name__icontains='blouse') |
        Q(name__icontains='sweater') | Q(name__icontains='hoodie')
    ).distinct()

    bottoms = available_items.filter(
        Q(category__slug__in=['bottoms', 'pants', 'jeans', 'skirts', 'shorts']) |
        Q(category__name__icontains='bottom') |
        Q(name__icontains='pant') | Q(name__icontains='jean') |
        Q(name__icontains='chino') | Q(name__icontains='skirt') | Q(name__icontains='trouser')
    ).distinct()

    dresses = available_items.filter(
        Q(category__slug__in=['dresses', 'ethnic-wear']) |
        Q(category__name__icontains='dress') |
        Q(name__icontains='dress')
    ).distinct()

    shoes = available_items.filter(
        Q(category__slug__in=['shoes', 'footwear', 'sneakers', 'boots']) |
        Q(category__name__icontains='footwear') | Q(category__name__icontains='shoe') |
        Q(name__icontains='sneaker') | Q(name__icontains='shoe') | Q(name__icontains='boot')
    ).distinct()

    outerwear = available_items.filter(
        Q(category__slug__in=['outerwear', 'jackets', 'coats']) |
        Q(category__name__icontains='outerwear') |
        Q(name__icontains='jacket') | Q(name__icontains='blazer') | Q(name__icontains='coat')
    ).distinct()

    accessories = available_items.filter(
        Q(category__slug__in=['accessories']) |
        Q(category__name__icontains='accessor')
    ).distinct()

    top_list = list(tops[:6])
    bottom_list = list(bottoms[:6])
    dress_list = list(dresses[:4])
    shoe_list = list(shoes[:4])
    outer_list = list(outerwear[:3])
    acc_list = list(accessories[:3])

    style_colors = STYLE_PALETTES.get(style, []) if style else []
    pref_color = (preferred_color or '').strip().lower()

    def score_and_explain(combo_items, base_compat):
        score = base_compat
        reasons = [f"Color harmony score: {base_compat}%"]
        colors_present = [(i.color or '').lower() for i in combo_items]
        if pref_color and any(pref_color in c for c in colors_present):
            score += 10
            reasons.append(f"Highlights your preferred {pref_color.title()} color")
        if style_colors and any(any(sc in c for sc in style_colors) for c in colors_present):
            score += 6
            reasons.append(f"Fits {style.replace('_', ' ').title()} palette")
        if occasion:
            reasons.append(f"Curated for {occasion.title()} occasion")
        elif look_type:
            reasons.append(f"Tailored for a {look_type.replace('_', ' ').title()} look")
        if season and season != 'all':
            reasons.append(f"Balanced for {season.title()} weather")
        return min(100, score), reasons[:3]

    for top in top_list:
        for bottom in bottom_list:
            if top.pk == bottom.pk:
                continue
            compat = calculate_color_compatibility(
                top.color or 'neutral',
                bottom.color or 'neutral'
            )
            combo_items = [top, bottom]
            best_shoe = None
            if shoe_list:
                best_shoe = max(
                    shoe_list,
                    key=lambda s: calculate_color_compatibility(bottom.color or 'neutral', s.color or 'neutral')
                )
                combo_items.append(best_shoe)

            if outer_list and (season in ['autumn', 'winter'] or look_type == 'formal' or (weather and weather.get('temperature', 25) < 20)):
                best_outer = max(
                    outer_list,
                    key=lambda o: calculate_color_compatibility(top.color or 'neutral', o.color or 'neutral')
                )
                if best_outer not in combo_items:
                    combo_items.append(best_outer)

            if acc_list and acc_list[0] not in combo_items:
                combo_items.append(acc_list[0])

            final_score, reasons = score_and_explain(combo_items, compat)
            color_note = f"{(top.color or 'Classic').title()} + {(bottom.color or 'Neutral').title()}"
            recommendations.append({
                'type': 'dynamic',
                'items': combo_items,
                'item_ids': [i.pk for i in combo_items],
                'score': final_score,
                'occasion': occasion or top.occasion or 'casual',
                'season': season or top.season or 'all',
                'description': f"Pair {top.name} with {bottom.name}" + (f" and {best_shoe.name}" if best_shoe else "") + f" ({color_note}).",
                'reasons': reasons,
            })

    for dress in dress_list:
        combo_items = [dress]
        compat = 88
        if shoe_list:
            best_shoe = max(
                shoe_list,
                key=lambda s: calculate_color_compatibility(dress.color or 'neutral', s.color or 'neutral')
            )
            combo_items.append(best_shoe)
            compat = calculate_color_compatibility(dress.color or 'neutral', best_shoe.color or 'neutral')
        if acc_list and acc_list[0] not in combo_items:
            combo_items.append(acc_list[0])
        if outer_list and season in ['autumn', 'winter']:
            combo_items.append(outer_list[0])
        final_score, reasons = score_and_explain(combo_items, compat)
        recommendations.append({
            'type': 'dynamic',
            'items': combo_items,
            'item_ids': [i.pk for i in combo_items],
            'score': final_score,
            'occasion': occasion or dress.occasion or 'casual',
            'season': season or dress.season or 'all',
            'description': f"One-piece styling around {dress.name}" + (f" finished with {combo_items[1].name}." if len(combo_items) > 1 else "."),
            'reasons': reasons,
        })

    # Deduplicate by sorted item_ids and promote outfit variety
    seen = set()
    unique_recs = []
    recommendations.sort(key=lambda x: x['score'], reverse=True)
    for rec in recommendations:
        key = tuple(sorted(rec['item_ids']))
        if key not in seen:
            seen.add(key)
            unique_recs.append(rec)

    return unique_recs[:6]


def get_occasion_recommendations(user, occasion):
    """Get recommendations for a specific occasion."""
    from wardrobe.models import ClothingItem

    # Occasion-specific clothing preferences
    occasion_preferences = {
        'formal': {'seasons': ['all'], 'avoid': ['beach', 'sports']},
        'casual': {'seasons': ['all'], 'avoid': []},
        'business': {'seasons': ['all'], 'avoid': ['beach', 'sports', 'party']},
        'party': {'seasons': ['all'], 'avoid': ['business', 'sports']},
        'wedding': {'seasons': ['all'], 'avoid': ['casual', 'sports', 'beach']},
        'sports': {'seasons': ['summer', 'spring'], 'avoid': ['formal', 'business', 'wedding']},
        'beach': {'seasons': ['summer'], 'avoid': ['formal', 'business', 'wedding']},
    }

    items = ClothingItem.objects.filter(
        user=user,
        status='available',
        occasion=occasion
    ).order_by('-times_worn')

    return items
