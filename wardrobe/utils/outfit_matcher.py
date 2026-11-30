"""
Transparent Smart Outfit Matching Engine.
Matches actual user-owned, available clothing photographs across:
- Color compatibility (35 pts)
- Pattern balance (20 pts)
- Category completeness (20 pts)
- Occasion & style alignment (25 pts)
"""
from itertools import product
from .color_detection import calculate_color_compatibility


def classify_slot(item):
    """Classify a ClothingItem into top / bottom / dress / shoes / accessory / outerwear."""
    cat_slug = (item.category.slug if item.category else '').lower()
    cat_name = (item.category.name if item.category else '').lower()
    sub_name = (item.subcategory.name if item.subcategory else '').lower()
    item_name = (item.name or '').lower()

    if cat_slug == 'tops' or 'top' in cat_name or any(k in item_name or k in sub_name for k in ['shirt', 't-shirt', 'tee', 'blouse', 'sweater', 'hoodie', 'kurta']):
        return 'top'
    if cat_slug == 'bottoms' or 'bottom' in cat_name or any(k in item_name or k in sub_name for k in ['jean', 'trouser', 'pant', 'chino', 'skirt', 'short', 'jogger']):
        return 'bottom'
    if cat_slug in ('footwear', 'shoes') or 'shoe' in cat_name or 'foot' in cat_name or any(k in item_name or k in sub_name for k in ['sneaker', 'shoe', 'boot', 'heel', 'loafer', 'sandal']):
        return 'shoes'
    if cat_slug == 'accessories' or 'accessor' in cat_name or any(k in item_name or k in sub_name for k in ['watch', 'belt', 'bag', 'hat', 'scarf', 'sunglass', 'tie', 'jewelry']):
        return 'accessory'
    if cat_slug in ('dresses', 'ethnic-wear') or 'dress' in cat_name or 'dress' in item_name:
        return 'dress'
    if cat_slug == 'outerwear' or 'outerwear' in cat_name or any(k in item_name for k in ['jacket', 'blazer', 'coat']):
        return 'outerwear'
    return 'other'


def score_outfit_combination(items, target_occasion=None, target_style=None):
    """
    Calculate a transparent /100 match score and human-readable explanations.
    """
    items = [i for i in items if i is not None]
    if not items:
        return {'score': 0, 'breakdown': {'color': 0, 'pattern': 0, 'category': 0, 'occasion_style': 0}, 'explanations': []}

    # 1. Color Compatibility (max 35 pts)
    if len(items) == 1:
        color_pct = 75
    else:
        pair_scores = []
        for idx in range(len(items)):
            for jdx in range(idx + 1, len(items)):
                pair_scores.append(
                    calculate_color_compatibility(
                        items[idx].color or 'neutral',
                        items[jdx].color or 'neutral'
                    )
                )
        color_pct = sum(pair_scores) / len(pair_scores) if pair_scores else 75
    color_pts = round((color_pct / 100.0) * 35)

    # 2. Pattern Balance (max 20 pts)
    patterns = [(i.pattern or 'solid').lower() for i in items]
    busy_patterns = [p for p in patterns if p not in ('solid', 'denim', 'textured', '')]
    if len(busy_patterns) == 1 and len(items) >= 2:
        pattern_pts = 20
        pattern_reason = f"Balanced contrast: {busy_patterns[0]} piece anchored by solid/denim basics (20/20)"
    elif len(busy_patterns) == 0:
        pattern_pts = 18
        pattern_reason = "Clean solid/denim textures combine effortlessly without clashing (18/20)"
    else:
        pattern_pts = 10
        pattern_reason = "Multiple bold patterns combined — consider swapping one for a solid basic (10/20)"

    # 3. Category Completeness (max 20 pts)
    slots = {classify_slot(i) for i in items}
    if ('top' in slots and 'bottom' in slots and 'shoes' in slots) or ('dress' in slots and 'shoes' in slots):
        category_pts = 20
        category_reason = "Complete wearable silhouette with footwear included (20/20)"
    elif ('top' in slots and 'bottom' in slots) or 'dress' in slots:
        category_pts = 15
        category_reason = "Strong core pairing — add shoes to complete the full look (15/20)"
    else:
        category_pts = 10
        category_reason = "Partial pairing — combine a top, bottom, and shoes for higher completeness (10/20)"

    # 4. Occasion & Style Alignment (max 25 pts)
    occ_matches = 0
    style_matches = 0
    for item in items:
        if not target_occasion or item.occasion == target_occasion:
            occ_matches += 1
        elif target_occasion in ('business', 'formal') and item.occasion in ('business', 'formal'):
            occ_matches += 0.8
        elif target_occasion == 'casual' and item.occasion in ('casual', 'college', 'outdoor'):
            occ_matches += 0.8

        item_style = (item.style_tag or 'casual').lower()
        if not target_style or item_style == target_style:
            style_matches += 1
        elif target_style == 'smart_casual' and item_style in ('casual', 'formal', 'classic'):
            style_matches += 0.75

    occ_ratio = occ_matches / len(items)
    style_ratio = style_matches / len(items)
    occ_style_pts = round(occ_ratio * 13 + style_ratio * 12)

    total_score = max(1, min(100, color_pts + pattern_pts + category_pts + occ_style_pts))

    color_names = [f"{i.color.title()}" for i in items if i.color]
    color_label = ' + '.join(dict.fromkeys(color_names)) or 'Neutral Palette'
    explanations = [
        f"Color Harmony ({color_pts}/35): {color_label} scores {round(color_pct)}% color compatibility.",
        pattern_reason + ".",
        category_reason + ".",
        f"Occasion & Style Fit ({occ_style_pts}/25): Aligned for "
        + (target_occasion.title() if target_occasion else "versatile")
        + " occasion"
        + (f" in {target_style.replace('_', ' ').title()} style." if target_style else "."),
    ]

    return {
        'score': total_score,
        'breakdown': {
            'color': color_pts,
            'pattern': pattern_pts,
            'category': category_pts,
            'occasion_style': occ_style_pts,
        },
        'explanations': explanations,
    }


def match_outfits_for_user(
    user,
    selected_top_id=None,
    selected_bottom_id=None,
    selected_shoe_id=None,
    selected_accessory_ids=None,
    occasion=None,
    preferred_style=None,
    limit=6,
):
    """
    Generate ranked outfit matches strictly from the user's own available wardrobe items.
    """
    from wardrobe.models import ClothingItem

    available = list(
        ClothingItem.objects.filter(user=user, status='available')
        .select_related('category', 'subcategory')
        .order_by('-created_at')
    )

    buckets = {'tops': [], 'bottoms': [], 'dresses': [], 'shoes': [], 'accessories': [], 'outerwear': []}
    by_id = {}
    for item in available:
        by_id[item.pk] = item
        slot = classify_slot(item)
        if slot == 'top':
            buckets['tops'].append(item)
        elif slot == 'bottom':
            buckets['bottoms'].append(item)
        elif slot == 'dress':
            buckets['dresses'].append(item)
        elif slot == 'shoes':
            buckets['shoes'].append(item)
        elif slot == 'accessory':
            buckets['accessories'].append(item)
        elif slot == 'outerwear':
            buckets['outerwear'].append(item)

    chosen_top = by_id.get(int(selected_top_id)) if selected_top_id else None
    chosen_bottom = by_id.get(int(selected_bottom_id)) if selected_bottom_id else None
    chosen_shoe = by_id.get(int(selected_shoe_id)) if selected_shoe_id else None
    chosen_accs = [by_id[int(aid)] for aid in (selected_accessory_ids or []) if str(aid).isdigit() and int(aid) in by_id]

    tops_pool = [chosen_top] if chosen_top else buckets['tops'][:6]
    bottoms_pool = [chosen_bottom] if chosen_bottom else buckets['bottoms'][:6]
    shoes_pool = [chosen_shoe] if chosen_shoe else (buckets['shoes'][:4] or [None])

    candidates = []
    for top, bottom, shoe in product(tops_pool, bottoms_pool, shoes_pool):
        if top.pk == bottom.pk:
            continue
        combo = [top, bottom]
        if shoe and shoe not in combo:
            combo.append(shoe)
        for acc in chosen_accs:
            if acc not in combo:
                combo.append(acc)
        if not chosen_accs and buckets['accessories']:
            best_acc = max(
                buckets['accessories'],
                key=lambda a: calculate_color_compatibility(top.color or 'neutral', a.color or 'neutral')
            )
            if best_acc not in combo:
                combo.append(best_acc)

        evaluation = score_outfit_combination(combo, target_occasion=occasion, target_style=preferred_style)
        candidates.append({
            'items': combo,
            'item_ids': [i.pk for i in combo],
            'score': evaluation['score'],
            'breakdown': evaluation['breakdown'],
            'explanations': evaluation['explanations'],
            'occasion': occasion or top.occasion or 'casual',
            'style': preferred_style or top.style_tag or 'casual',
        })

    # Also include dress-based options if no specific top/bottom was locked
    if not chosen_top and not chosen_bottom and buckets['dresses']:
        for dress in buckets['dresses'][:4]:
            for shoe in shoes_pool[:2]:
                combo = [dress]
                if shoe and shoe not in combo:
                    combo.append(shoe)
                for acc in chosen_accs:
                    if acc not in combo:
                        combo.append(acc)
                evaluation = score_outfit_combination(combo, target_occasion=occasion, target_style=preferred_style)
                candidates.append({
                    'items': combo,
                    'item_ids': [i.pk for i in combo],
                    'score': evaluation['score'],
                    'breakdown': evaluation['breakdown'],
                    'explanations': evaluation['explanations'],
                    'occasion': occasion or dress.occasion or 'casual',
                    'style': preferred_style or dress.style_tag or 'casual',
                })

    # Deduplicate and rank
    seen = set()
    ranked = []
    candidates.sort(key=lambda c: c['score'], reverse=True)
    for cand in candidates:
        key = tuple(sorted(cand['item_ids']))
        if key not in seen:
            seen.add(key)
            ranked.append(cand)

    return {
        'best_match': ranked[0] if ranked else None,
        'alternatives': ranked[1:limit],
        'all_matches': ranked[:limit],
        'buckets': buckets,
        'available_items': available,
    }
