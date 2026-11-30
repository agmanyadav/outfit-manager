"""
Wardrobe-specific views: clothing CRUD, outfits, recommendations, AI, calendar.
"""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.db.models import Q, Count, Sum, Avg
from django.core.paginator import Paginator
from django.utils import timezone
from datetime import date, timedelta, datetime
import json
import calendar as cal_module
import csv
import os

from .models import (
    ClothingItem, Outfit, OutfitItem, OutfitCalendar, WearHistory,
    LaundryRecord, Wishlist, ShoppingBudget, TravelPlan, PackingItem,
    CapsuleWardrobe, Notification, RecentlyViewed, Category, Subcategory,
    OutfitRating
)
from .forms import (
    ClothingItemForm, OutfitForm, OutfitCalendarForm, WishlistForm,
    ShoppingBudgetForm, TravelPlanForm, PackingItemForm, LaundryRecordForm,
    CapsuleWardrobeForm, RecommendationFilterForm, AIChatForm, AIStyleSuggestionForm,
    OutfitMatcherClassificationForm, validate_uploaded_image
)
from .utils.color_detection import detect_dominant_colors, get_complementary_colors, optimize_image_file
from .utils.recommendations import recommend_outfits, get_weather, get_occasion_recommendations, get_current_season
from .utils.ai_assistant import ai_fashion_response, generate_style_suggestions
from .utils.clothing_analyzer import analyze_clothing_image, apply_analysis_to_item
from .utils.outfit_matcher import match_outfits_for_user, score_outfit_combination


# ============================================================
# WARDROBE - CLOTHING ITEMS
# ============================================================
@login_required
def wardrobe(request):
    items = ClothingItem.objects.filter(user=request.user).select_related('category', 'subcategory')

    # Search
    search_q = request.GET.get('q', '').strip()
    if search_q:
        items = items.filter(
            Q(name__icontains=search_q) |
            Q(brand__icontains=search_q) |
            Q(color__icontains=search_q) |
            Q(tags__icontains=search_q) |
            Q(description__icontains=search_q)
        )

    # Filters
    category_filter = request.GET.get('category', '')
    color_filter = request.GET.get('color', '')
    season_filter = request.GET.get('season', '')
    occasion_filter = request.GET.get('occasion', '')
    status_filter = request.GET.get('status', '') or request.GET.get('filter', '')
    sort_by = request.GET.get('sort', '-created_at')

    if category_filter:
        items = items.filter(category__slug=category_filter)
    if color_filter:
        items = items.filter(color__icontains=color_filter)
    if season_filter:
        items = items.filter(season=season_filter)
    if occasion_filter:
        items = items.filter(occasion=occasion_filter)
    if status_filter == 'unused':
        thirty_days_ago = date.today() - timedelta(days=30)
        items = items.filter(Q(last_worn__lt=thirty_days_ago) | Q(last_worn__isnull=True))
    elif status_filter:
        items = items.filter(status=status_filter)

    # Sort
    valid_sorts = {
        '-created_at': '-created_at',
        'created_at': 'created_at',
        'name': 'name',
        '-name': '-name',
        'category': 'category__name',
        '-category': '-category__name',
        'color': 'color',
        '-color': '-color',
        '-purchase_price': '-purchase_price',
        'purchase_price': 'purchase_price',
        '-times_worn': '-times_worn',
        'times_worn': 'times_worn',
    }
    items = items.order_by(valid_sorts.get(sort_by, '-created_at'))

    # Pagination
    paginator = Paginator(items, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    categories = Category.objects.filter(is_active=True)
    seasons = ClothingItem.SEASON_CHOICES
    occasions = ClothingItem.OCCASION_CHOICES
    statuses = ClothingItem.STATUS_CHOICES
    distinct_colors = (
        ClothingItem.objects.filter(user=request.user)
        .exclude(color='')
        .values_list('color', flat=True)
        .distinct()
        .order_by('color')
    )

    return render(request, 'wardrobe/wardrobe.html', {
        'page_obj': page_obj,
        'categories': categories,
        'seasons': seasons,
        'occasions': occasions,
        'statuses': statuses,
        'distinct_colors': distinct_colors,
        'search_q': search_q,
        'category_filter': category_filter,
        'color_filter': color_filter,
        'season_filter': season_filter,
        'occasion_filter': occasion_filter,
        'status_filter': status_filter,
        'sort_by': sort_by,
        'total_count': items.count(),
    })


@login_required
def add_clothing(request):
    if request.method == 'POST':
        form = ClothingItemForm(request.POST, request.FILES)
        if form.is_valid():
            item = form.save(commit=False)
            item.user = request.user
            item.save()

            # Optimize image and run AI/local clothing analysis
            if item.image:
                try:
                    optimize_image_file(item.image.path)
                    analysis = analyze_clothing_image(item.image.path, filename=item.image.name)
                    apply_analysis_to_item(item, analysis, set_category_if_empty=True)
                except Exception:
                    pass

            messages.success(request, f'"{item.name}" added to your wardrobe! 👗')
            return redirect('clothing_detail', pk=item.pk)
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = ClothingItemForm()

    categories = Category.objects.filter(is_active=True)
    subcategories = Subcategory.objects.all()
    return render(request, 'wardrobe/add_clothing.html', {
        'form': form,
        'categories': categories,
        'subcategories': subcategories,
    })


@login_required
def clothing_detail(request, pk):
    item = get_object_or_404(ClothingItem, pk=pk, user=request.user)

    # Track recently viewed
    RecentlyViewed.objects.update_or_create(
        user=request.user,
        clothing_item=item,
        defaults={'viewed_at': timezone.now()}
    )
    # Keep only last 20 recently viewed
    old_views = RecentlyViewed.objects.filter(user=request.user).order_by('-viewed_at')[20:]
    RecentlyViewed.objects.filter(id__in=old_views).delete()

    # Get complementary colors
    complementary = []
    if item.color:
        complementary = get_complementary_colors(item.color)

    # Get wear history
    wear_history = WearHistory.objects.filter(clothing_item=item).order_by('-worn_date')[:10]

    # Get outfits this item appears in
    outfits_with_item = item.outfits.filter(user=request.user)[:5]

    # Laundry records
    laundry_records = LaundryRecord.objects.filter(clothing_item=item).order_by('-added_date')[:5]

    return render(request, 'wardrobe/clothing_detail.html', {
        'item': item,
        'complementary': complementary,
        'wear_history': wear_history,
        'outfits_with_item': outfits_with_item,
        'laundry_records': laundry_records,
    })


@login_required
def clothing_detail_json(request, pk):
    """JSON payload for quick-view modal in the virtual wardrobe gallery."""
    item = get_object_or_404(ClothingItem, pk=pk, user=request.user)
    RecentlyViewed.objects.update_or_create(
        user=request.user,
        clothing_item=item,
        defaults={'viewed_at': timezone.now()}
    )
    return JsonResponse({
        'id': item.pk,
        'name': item.name,
        'category': item.category.name if item.category else 'Uncategorized',
        'brand': item.brand or '-',
        'color': item.color or '-',
        'color_hex': item.color_hex or '',
        'season': item.get_season_display(),
        'occasion': item.get_occasion_display(),
        'size': item.custom_size or item.size or '-',
        'condition': item.get_condition_display(),
        'status': item.get_status_display(),
        'status_code': item.status,
        'times_worn': item.times_worn,
        'purchase_price': str(item.purchase_price) if item.purchase_price is not None else '',
        'cost_per_wear': item.cost_per_wear,
        'description': item.description or '',
        'image_url': item.get_image_url(),
        'is_favorite': item.is_favorite,
        'detail_url': f'/wardrobe/{item.pk}/',
        'edit_url': f'/wardrobe/{item.pk}/edit/',
        'delete_url': f'/wardrobe/{item.pk}/delete/',
        'mark_worn_url': f'/wardrobe/{item.pk}/mark-worn/',
    })


@login_required
def edit_clothing(request, pk):
    item = get_object_or_404(ClothingItem, pk=pk, user=request.user)

    if request.method == 'POST':
        form = ClothingItemForm(request.POST, request.FILES, instance=item)
        if form.is_valid():
            updated_item = form.save()
            # Optimize and re-analyze if image changed
            if 'image' in request.FILES and updated_item.image:
                try:
                    optimize_image_file(updated_item.image.path)
                    analysis = analyze_clothing_image(updated_item.image.path, filename=updated_item.image.name)
                    apply_analysis_to_item(updated_item, analysis, set_category_if_empty=False)
                except Exception:
                    pass
            messages.success(request, f'"{item.name}" updated successfully! ✅')
            return redirect('clothing_detail', pk=item.pk)
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = ClothingItemForm(instance=item)

    return render(request, 'wardrobe/edit_clothing.html', {
        'form': form,
        'item': item,
        'categories': Category.objects.filter(is_active=True),
        'subcategories': Subcategory.objects.all(),
    })


@login_required
def delete_clothing(request, pk):
    item = get_object_or_404(ClothingItem, pk=pk, user=request.user)
    if request.method == 'POST':
        name = item.name
        item.delete()
        messages.success(request, f'"{name}" has been removed from your wardrobe.')
        return redirect('wardrobe')
    return render(request, 'wardrobe/confirm_delete.html', {'item': item, 'type': 'clothing'})


@login_required
def toggle_favorite_clothing(request, pk):
    item = get_object_or_404(ClothingItem, pk=pk, user=request.user)
    item.is_favorite = not item.is_favorite
    item.save()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'is_favorite': item.is_favorite})
    messages.success(request, f'{"Added to" if item.is_favorite else "Removed from"} favorites!')
    return redirect(request.META.get('HTTP_REFERER') or 'clothing_detail', pk=pk)


@login_required
def mark_worn(request, pk):
    """Mark a clothing item as worn today."""
    item = get_object_or_404(ClothingItem, pk=pk, user=request.user)
    if request.method == 'POST':
        item.times_worn += 1
        item.last_worn = date.today()
        item.save()

        WearHistory.objects.create(
            user=request.user,
            clothing_item=item,
            worn_date=date.today(),
            occasion=request.POST.get('occasion', ''),
            notes=request.POST.get('notes', ''),
        )
        messages.success(request, f'Marked "{item.name}" as worn today!')
    return redirect('clothing_detail', pk=pk)


@login_required
def export_wardrobe_csv(request):
    """Export wardrobe to CSV."""
    items = ClothingItem.objects.filter(user=request.user)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="my_wardrobe.csv"'

    writer = csv.writer(response)
    writer.writerow(['Name', 'Category', 'Color', 'Brand', 'Size', 'Price', 'Season',
                     'Occasion', 'Condition', 'Status', 'Times Worn', 'Purchase Date'])

    for item in items:
        writer.writerow([
            item.name,
            item.category.name if item.category else '',
            item.color,
            item.brand,
            item.size,
            item.purchase_price or '',
            item.get_season_display(),
            item.get_occasion_display(),
            item.get_condition_display(),
            item.get_status_display(),
            item.times_worn,
            item.purchase_date or '',
        ])
    return response


# ============================================================
# OUTFITS
# ============================================================
@login_required
def my_outfits(request):
    outfits = Outfit.objects.filter(user=request.user)

    # Filters
    occasion_filter = request.GET.get('occasion', '')
    season_filter = request.GET.get('season', '')
    fav_filter = request.GET.get('favorites', '')
    sort_by = request.GET.get('sort', '-created_at')

    if occasion_filter:
        outfits = outfits.filter(occasion=occasion_filter)
    if season_filter:
        outfits = outfits.filter(season=season_filter)
    if fav_filter:
        outfits = outfits.filter(is_favorite=True)

    valid_sorts = ['-created_at', 'created_at', 'name', '-rating', '-times_worn']
    if sort_by in valid_sorts:
        outfits = outfits.order_by(sort_by)

    paginator = Paginator(outfits, 9)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'wardrobe/my_outfits.html', {
        'page_obj': page_obj,
        'occasion_filter': occasion_filter,
        'season_filter': season_filter,
        'fav_filter': fav_filter,
        'sort_by': sort_by,
        'occasions': Outfit.OCCASION_CHOICES,
        'seasons': ClothingItem.SEASON_CHOICES,
    })


def _split_studio_items(clothing_items):
    """Group available clothing items into studio slots: tops, bottoms, shoes, accessories, and other."""
    buckets = {'tops': [], 'bottoms': [], 'shoes': [], 'accessories': [], 'other': []}
    for item in clothing_items:
        cat_slug = (item.category.slug if item.category else '').lower()
        cat_name = (item.category.name if item.category else '').lower()
        if cat_slug == 'tops' or 'top' in cat_name:
            buckets['tops'].append(item)
        elif cat_slug == 'bottoms' or 'bottom' in cat_name:
            buckets['bottoms'].append(item)
        elif cat_slug in ('footwear', 'shoes') or 'shoe' in cat_name or 'foot' in cat_name:
            buckets['shoes'].append(item)
        elif cat_slug == 'accessories' or 'accessor' in cat_name:
            buckets['accessories'].append(item)
        else:
            buckets['other'].append(item)
    return buckets


@login_required
def create_outfit(request):
    if request.method == 'POST':
        form = OutfitForm(request.POST, request.FILES)
        if form.is_valid():
            outfit = form.save(commit=False)
            outfit.user = request.user
            outfit.save()

            # Add selected items
            item_ids = request.POST.getlist('items')
            for order, item_id in enumerate(item_ids):
                try:
                    clothing_item = ClothingItem.objects.get(pk=item_id, user=request.user)
                    OutfitItem.objects.create(outfit=outfit, clothing_item=clothing_item, layer_order=order)
                except ClothingItem.DoesNotExist:
                    pass

            # Calculate compatibility score
            _calculate_outfit_compatibility(outfit)

            messages.success(request, f'Outfit "{outfit.name}" created! 🎉')
            return redirect('outfit_detail', pk=outfit.pk)
        else:
            messages.error(request, 'Please correct the errors.')
    else:
        form = OutfitForm()

    # Get user's clothing items
    clothing_items = ClothingItem.objects.filter(
        user=request.user, status='available'
    ).select_related('category')

    categories = Category.objects.filter(is_active=True)
    studio_buckets = _split_studio_items(clothing_items)
    return render(request, 'wardrobe/create_outfit.html', {
        'form': form,
        'clothing_items': clothing_items,
        'studio_buckets': studio_buckets,
        'categories': categories,
    })


def _calculate_outfit_compatibility(outfit):
    """Calculate and update outfit compatibility score."""
    from .utils.color_detection import calculate_color_compatibility
    items = list(outfit.items.all())
    if len(items) < 2:
        outfit.compatibility_score = 70
        outfit.save()
        return

    scores = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            score = calculate_color_compatibility(
                items[i].color or 'unknown',
                items[j].color or 'unknown'
            )
            scores.append(score)

    outfit.compatibility_score = int(sum(scores) / len(scores)) if scores else 70
    outfit.save()


@login_required
def outfit_detail(request, pk):
    outfit = get_object_or_404(Outfit, pk=pk, user=request.user)
    outfit_items = OutfitItem.objects.filter(outfit=outfit).select_related('clothing_item')

    # Get rating
    user_rating = OutfitRating.objects.filter(user=request.user, outfit=outfit).first()

    return render(request, 'wardrobe/outfit_detail.html', {
        'outfit': outfit,
        'outfit_items': outfit_items,
        'user_rating': user_rating,
    })


@login_required
def edit_outfit(request, pk):
    outfit = get_object_or_404(Outfit, pk=pk, user=request.user)

    if request.method == 'POST':
        form = OutfitForm(request.POST, request.FILES, instance=outfit)
        if form.is_valid():
            outfit = form.save()
            # Update items
            OutfitItem.objects.filter(outfit=outfit).delete()
            item_ids = request.POST.getlist('items')
            for order, item_id in enumerate(item_ids):
                try:
                    clothing_item = ClothingItem.objects.get(pk=item_id, user=request.user)
                    OutfitItem.objects.create(outfit=outfit, clothing_item=clothing_item, layer_order=order)
                except ClothingItem.DoesNotExist:
                    pass

            _calculate_outfit_compatibility(outfit)
            messages.success(request, f'Outfit "{outfit.name}" updated! ✅')
            return redirect('outfit_detail', pk=outfit.pk)
    else:
        form = OutfitForm(instance=outfit)

    clothing_items = ClothingItem.objects.filter(user=request.user, status='available').select_related('category')
    selected_ids = list(outfit.items.values_list('id', flat=True))
    categories = Category.objects.filter(is_active=True)
    studio_buckets = _split_studio_items(clothing_items)

    return render(request, 'wardrobe/edit_outfit.html', {
        'form': form,
        'outfit': outfit,
        'clothing_items': clothing_items,
        'studio_buckets': studio_buckets,
        'selected_ids': selected_ids,
        'categories': categories,
    })


def shared_outfit(request, token):
    """Public read-only shareable lookbook page for an outfit."""
    outfit = get_object_or_404(Outfit, share_token=token, is_shared=True)
    outfit_items = OutfitItem.objects.filter(outfit=outfit).select_related('clothing_item', 'clothing_item__category')
    return render(request, 'wardrobe/shared_outfit.html', {
        'outfit': outfit,
        'outfit_items': outfit_items,
    })


@login_required
def mark_outfit_worn(request, pk):
    """Log wearing an entire outfit and all its items today."""
    outfit = get_object_or_404(Outfit, pk=pk, user=request.user)
    if request.method == 'POST':
        today = date.today()
        outfit.times_worn += 1
        outfit.last_worn = today
        outfit.save()
        for item in outfit.items.all():
            item.times_worn += 1
            item.last_worn = today
            item.save()
            WearHistory.objects.create(
                user=request.user,
                clothing_item=item,
                outfit=outfit,
                worn_date=today,
                occasion=outfit.get_occasion_display(),
            )
        messages.success(request, f'Logged "{outfit.name}" as worn today!')
    return redirect('outfit_detail', pk=pk)


@login_required
def delete_outfit(request, pk):
    outfit = get_object_or_404(Outfit, pk=pk, user=request.user)
    if request.method == 'POST':
        name = outfit.name
        outfit.delete()
        messages.success(request, f'Outfit "{name}" deleted.')
        return redirect('my_outfits')
    return render(request, 'wardrobe/confirm_delete.html', {'item': outfit, 'type': 'outfit'})


@login_required
def toggle_favorite_outfit(request, pk):
    outfit = get_object_or_404(Outfit, pk=pk, user=request.user)
    outfit.is_favorite = not outfit.is_favorite
    outfit.save()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'is_favorite': outfit.is_favorite})
    messages.success(request, f'{"Added to" if outfit.is_favorite else "Removed from"} favorites!')
    return redirect('outfit_detail', pk=pk)


@login_required
def rate_outfit(request, pk):
    outfit = get_object_or_404(Outfit, pk=pk, user=request.user)
    if request.method == 'POST':
        rating_value = int(request.POST.get('rating', 0))
        if 1 <= rating_value <= 5:
            OutfitRating.objects.update_or_create(
                user=request.user,
                outfit=outfit,
                defaults={'rating': rating_value, 'review': request.POST.get('review', '')}
            )
            outfit.rating = rating_value
            outfit.save()
            messages.success(request, f'Rated "{outfit.name}" {rating_value} stars! ⭐')
    return redirect('outfit_detail', pk=pk)


@login_required
def favorites(request):
    fav_outfits = Outfit.objects.filter(user=request.user, is_favorite=True)
    fav_clothes = ClothingItem.objects.filter(user=request.user, is_favorite=True)
    return render(request, 'wardrobe/favorites.html', {
        'fav_outfits': fav_outfits,
        'fav_clothes': fav_clothes,
    })


# ============================================================
# RECOMMENDATIONS
# ============================================================
@login_required
def recommendations(request):
    form = RecommendationFilterForm(request.GET or None)
    weather = None
    occasion = ''
    season = ''
    preferred_color = ''
    style = ''
    look_type = ''
    city = ''

    if request.GET and form.is_valid():
        occasion = form.cleaned_data.get('occasion', '')
        season = form.cleaned_data.get('season', '')
        preferred_color = form.cleaned_data.get('preferred_color', '').strip()
        style = form.cleaned_data.get('style', '')
        look_type = form.cleaned_data.get('look_type', '')
        city = form.cleaned_data.get('city', '').strip()
        if city:
            weather = get_weather(city)
    else:
        season = get_current_season()

    recs = recommend_outfits(
        request.user,
        occasion=occasion or None,
        season=season or None,
        preferred_color=preferred_color or None,
        style=style or None,
        look_type=look_type or None,
        weather=weather,
        limit=6
    )

    # Also get some occasion-based items (available only)
    occasion_items = {}
    for occ_key, occ_label in ClothingItem.OCCASION_CHOICES[:6]:
        items = ClothingItem.objects.filter(user=request.user, occasion=occ_key, status='available')[:4]
        if items.exists():
            occasion_items[occ_label] = items

    return render(request, 'wardrobe/recommendations.html', {
        'form': form,
        'weather': weather,
        'recommendations': recs,
        'occasion': occasion,
        'season': season,
        'preferred_color': preferred_color,
        'style': style,
        'look_type': look_type,
        'city': city,
        'occasion_items': occasion_items,
        'current_season': get_current_season(),
    })


@login_required
def save_recommended_outfit(request):
    """Save a dynamically recommended outfit combination to the user's outfits."""
    if request.method == 'POST':
        name = request.POST.get('name', '').strip() or 'Smart Recommended Look'
        occasion = request.POST.get('occasion', 'casual')
        season = request.POST.get('season', 'all')
        description = request.POST.get('description', '')
        item_ids = request.POST.getlist('item_ids')
        valid_items = list(ClothingItem.objects.filter(pk__in=item_ids, user=request.user, status='available'))
        if valid_items:
            outfit = Outfit.objects.create(
                user=request.user,
                name=name[:200],
                occasion=occasion if occasion in dict(Outfit.OCCASION_CHOICES) else 'casual',
                season=season if season in dict(ClothingItem.SEASON_CHOICES) else 'all',
                description=description,
            )
            for order, ci in enumerate(valid_items):
                OutfitItem.objects.create(outfit=outfit, clothing_item=ci, layer_order=order)
            _calculate_outfit_compatibility(outfit)
            messages.success(request, f'Saved "{outfit.name}" to My Outfits!')
            return redirect('outfit_detail', pk=outfit.pk)
        messages.error(request, 'Could not save recommended outfit — no valid items found.')
    return redirect('recommendations')


# ============================================================
# AI ASSISTANT
# ============================================================
@login_required
def ai_assistant(request):
    form = AIChatForm()
    style_form = AIStyleSuggestionForm(request.GET or None)
    has_items = ClothingItem.objects.filter(user=request.user).exists()

    occasion = 'casual'
    season = get_current_season()
    style = 'casual_chic'
    if style_form.is_bound and style_form.is_valid():
        occasion = style_form.cleaned_data['occasion']
        season = style_form.cleaned_data['season']
        style = style_form.cleaned_data['style']
    else:
        style_form = AIStyleSuggestionForm(initial={'occasion': occasion, 'season': season, 'style': style})

    style_result = generate_style_suggestions(request.user, occasion=occasion, season=season, style=style)

    return render(request, 'wardrobe/ai_assistant.html', {
        'form': form,
        'style_form': style_form,
        'style_result': style_result,
        'has_items': has_items,
        'selected_occasion': occasion,
        'selected_season': season,
        'selected_style': style,
    })


@login_required
def ai_chat_api(request):
    """AJAX endpoint for AI chat."""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            message = data.get('message', '').strip()
            if not message:
                return JsonResponse({'error': 'Empty message'}, status=400)

            response = ai_fashion_response(request.user, message)
            return JsonResponse({'response': response})
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)
    return JsonResponse({'error': 'Method not allowed'}, status=405)


# ============================================================
# OUTFIT CALENDAR
# ============================================================
@login_required
def outfit_calendar(request):
    today = date.today()
    try:
        year = int(request.GET.get('year', today.year))
        month = int(request.GET.get('month', today.month))
        if not (1 <= month <= 12):
            month = today.month
        if not (1970 <= year <= 2100):
            year = today.year
    except (TypeError, ValueError):
        year, month = today.year, today.month

    # Build calendar grid
    cal = cal_module.monthcalendar(year, month)
    month_name = cal_module.month_name[month]

    # Get calendar entries for this month
    entries = OutfitCalendar.objects.filter(
        user=request.user,
        date__year=year,
        date__month=month
    ).select_related('outfit')

    entries_dict = {entry.date.day: entry for entry in entries}

    calendar_weeks = []
    for week in cal:
        week_cells = []
        for day in week:
            if day == 0:
                week_cells.append({'day': 0, 'entry': None, 'date_str': '', 'is_today': False})
            else:
                cell_date = date(year, month, day)
                week_cells.append({
                    'day': day,
                    'entry': entries_dict.get(day),
                    'date_str': cell_date.strftime('%Y-%m-%d'),
                    'is_today': cell_date == today,
                })
        calendar_weeks.append(week_cells)

    # Navigation
    if month == 1:
        prev_year, prev_month = year - 1, 12
    else:
        prev_year, prev_month = year, month - 1

    if month == 12:
        next_year, next_month = year + 1, 1
    else:
        next_year, next_month = year, month + 1

    # Upcoming outfits
    upcoming = OutfitCalendar.objects.filter(
        user=request.user,
        date__gte=today
    ).select_related('outfit').order_by('date')[:10]

    return render(request, 'wardrobe/calendar.html', {
        'calendar': cal,
        'calendar_weeks': calendar_weeks,
        'month_name': month_name,
        'year': year,
        'month': month,
        'today': today,
        'entries_dict': entries_dict,
        'prev_year': prev_year,
        'prev_month': prev_month,
        'next_year': next_year,
        'next_month': next_month,
        'upcoming': upcoming,
    })


@login_required
def schedule_outfit(request):
    if request.method == 'POST':
        form = OutfitCalendarForm(request.POST, user=request.user)
        if form.is_valid():
            entry = form.save(commit=False)
            entry.user = request.user
            # Update or create for that date
            OutfitCalendar.objects.filter(user=request.user, date=entry.date).delete()
            entry.save()
            messages.success(request, f'Outfit scheduled for {entry.date.strftime("%B %d, %Y")}! 📅')
            return redirect('outfit_calendar')
    else:
        date_str = request.GET.get('date', '')
        existing = None
        initial = {}
        if date_str:
            try:
                parsed_date = datetime.strptime(date_str, '%Y-%m-%d').date()
                initial['date'] = parsed_date
                existing = OutfitCalendar.objects.filter(user=request.user, date=parsed_date).first()
            except ValueError:
                pass
        form = OutfitCalendarForm(instance=existing, initial=initial if not existing else None, user=request.user)

    outfits = Outfit.objects.filter(user=request.user)
    return render(request, 'wardrobe/schedule_outfit.html', {'form': form, 'outfits': outfits})


@login_required
def edit_calendar_entry(request, pk):
    entry = get_object_or_404(OutfitCalendar, pk=pk, user=request.user)
    if request.method == 'POST':
        form = OutfitCalendarForm(request.POST, instance=entry, user=request.user)
        if form.is_valid():
            updated = form.save(commit=False)
            updated.user = request.user
            # Ensure no duplicate date conflict for same user
            OutfitCalendar.objects.filter(user=request.user, date=updated.date).exclude(pk=entry.pk).delete()
            updated.save()
            messages.success(request, f'Updated schedule for {updated.date.strftime("%B %d, %Y")}!')
            return redirect('outfit_calendar')
    else:
        form = OutfitCalendarForm(instance=entry, user=request.user)
    outfits = Outfit.objects.filter(user=request.user)
    return render(request, 'wardrobe/schedule_outfit.html', {'form': form, 'outfits': outfits, 'entry': entry})


@login_required
def toggle_calendar_worn(request, pk):
    entry = get_object_or_404(OutfitCalendar, pk=pk, user=request.user)
    if request.method == 'POST':
        entry.is_worn = not entry.is_worn
        entry.save()
        messages.success(request, f'Marked {entry.date.strftime("%b %d")} as {"worn" if entry.is_worn else "planned"}.')
    return redirect('outfit_calendar')


@login_required
def delete_calendar_entry(request, pk):
    entry = get_object_or_404(OutfitCalendar, pk=pk, user=request.user)
    if request.method == 'POST':
        entry.delete()
        messages.success(request, 'Calendar entry removed.')
    return redirect('outfit_calendar')


@login_required
def calendar_events_json(request):
    """FullCalendar JSON feed of scheduled outfits."""
    entries = OutfitCalendar.objects.filter(user=request.user).select_related('outfit')
    events = []
    for entry in entries:
        title = entry.outfit.name if entry.outfit else (entry.occasion or 'Planned Outfit')
        if entry.occasion and entry.outfit:
            title = f"{entry.outfit.name} ({entry.occasion})"
        events.append({
            'id': entry.pk,
            'title': ('✓ ' if entry.is_worn else '') + title,
            'start': entry.date.isoformat(),
            'url': f'/calendar/{entry.pk}/edit/',
            'backgroundColor': '#4caf78' if entry.is_worn else '#c17f4a',
            'borderColor': '#4caf78' if entry.is_worn else '#a06535',
        })
    return JsonResponse(events, safe=False)


# ============================================================
# LAUNDRY MANAGER
# ============================================================
@login_required
def laundry_manager(request):
    dirty_items = ClothingItem.objects.filter(
        user=request.user, status__in=['dirty', 'dry_cleaning', 'damaged']
    )
    laundry_records = LaundryRecord.objects.filter(
        user=request.user
    ).select_related('clothing_item').order_by('-added_date')[:20]

    if request.method == 'POST':
        action = request.POST.get('action')
        item_id = request.POST.get('item_id')

        if action and item_id:
            try:
                item = ClothingItem.objects.get(pk=item_id, user=request.user)
                if action == 'mark_dirty':
                    item.status = 'dirty'
                    item.save()
                    LaundryRecord.objects.create(
                        user=request.user, clothing_item=item, status='dirty'
                    )
                    messages.success(request, f'"{item.name}" marked as in laundry.')
                elif action == 'mark_unavailable':
                    item.status = 'dry_cleaning'
                    item.save()
                    LaundryRecord.objects.create(
                        user=request.user, clothing_item=item, status='dry_cleaning'
                    )
                    messages.success(request, f'"{item.name}" marked as unavailable (dry cleaning).')
                elif action == 'mark_clean':
                    item.status = 'available'
                    item.save()
                    LaundryRecord.objects.filter(
                        clothing_item=item, status__in=['dirty', 'in_wash', 'dry_cleaning']
                    ).update(status='clean', cleaned_date=timezone.now())
                    messages.success(request, f'"{item.name}" marked as clean and available! ✅')
                elif action == 'in_wash':
                    item.status = 'dirty'
                    item.save()
                    LaundryRecord.objects.filter(
                        clothing_item=item, status='dirty'
                    ).update(status='in_wash')
                    messages.success(request, f'"{item.name}" marked as in wash.')
            except ClothingItem.DoesNotExist:
                pass
        return redirect('laundry_manager')

    # All available items for marking dirty
    available_items = ClothingItem.objects.filter(
        user=request.user, status='available'
    ).select_related('category')[:30]

    return render(request, 'wardrobe/laundry.html', {
        'dirty_items': dirty_items,
        'laundry_records': laundry_records,
        'available_items': available_items,
    })


# ============================================================
# WISHLIST
# ============================================================
@login_required
def wishlist(request):
    items = Wishlist.objects.filter(user=request.user).select_related('category')
    pending = items.filter(is_purchased=False)
    purchased = items.filter(is_purchased=True)

    return render(request, 'wardrobe/wishlist.html', {
        'pending': pending,
        'purchased': purchased,
        'total_pending_value': sum(float(i.estimated_price or 0) for i in pending),
    })


@login_required
def add_wishlist(request):
    if request.method == 'POST':
        form = WishlistForm(request.POST)
        if form.is_valid():
            item = form.save(commit=False)
            item.user = request.user
            item.save()
            messages.success(request, f'"{item.name}" added to wishlist! 💫')
            return redirect('wishlist')
    else:
        form = WishlistForm()
    return render(request, 'wardrobe/add_wishlist.html', {'form': form})


@login_required
def edit_wishlist(request, pk):
    item = get_object_or_404(Wishlist, pk=pk, user=request.user)
    if request.method == 'POST':
        form = WishlistForm(request.POST, instance=item)
        if form.is_valid():
            form.save()
            messages.success(request, f'Wishlist item updated!')
            return redirect('wishlist')
    else:
        form = WishlistForm(instance=item)
    return render(request, 'wardrobe/add_wishlist.html', {'form': form, 'item': item})


@login_required
def toggle_purchased(request, pk):
    item = get_object_or_404(Wishlist, pk=pk, user=request.user)
    item.is_purchased = not item.is_purchased
    if item.is_purchased:
        item.purchased_date = date.today()
        # Update budget if price known
        if item.actual_price or item.estimated_price:
            price = float(item.actual_price or item.estimated_price)
            today = date.today()
            budget = ShoppingBudget.objects.filter(
                user=request.user, month=today.month, year=today.year
            ).first()
            if budget:
                budget.spent_amount = float(budget.spent_amount) + price
                budget.save()
    item.save()
    messages.success(request, f'{"Marked as purchased" if item.is_purchased else "Moved back to wishlist"}!')
    return redirect('wishlist')


@login_required
def delete_wishlist(request, pk):
    item = get_object_or_404(Wishlist, pk=pk, user=request.user)
    if request.method == 'POST':
        item.delete()
        messages.success(request, 'Item removed from wishlist.')
    return redirect('wishlist')


# ============================================================
# SHOPPING BUDGET
# ============================================================
@login_required
def shopping_budget(request):
    today = date.today()
    budgets = ShoppingBudget.objects.filter(user=request.user).order_by('-year', '-month')

    # Current month budget
    current_budget = budgets.filter(month=today.month, year=today.year).first()

    # Monthly spending from actual purchases
    monthly_spending = ClothingItem.objects.filter(user=request.user).exclude(
        purchase_price__isnull=True
    ).values('purchase_date__year', 'purchase_date__month').annotate(
        total=Sum('purchase_price')
    ).order_by('-purchase_date__year', '-purchase_date__month')[:6]

    if request.method == 'POST':
        form = ShoppingBudgetForm(request.POST)
        if form.is_valid():
            budget, created = ShoppingBudget.objects.update_or_create(
                user=request.user,
                month=form.cleaned_data['month'],
                year=form.cleaned_data['year'],
                defaults={
                    'budget_amount': form.cleaned_data['budget_amount'],
                    'notes': form.cleaned_data.get('notes', ''),
                }
            )
            messages.success(request, f'Budget {"set" if created else "updated"} for {budget.month}/{budget.year}!')
            return redirect('shopping_budget')
    else:
        form = ShoppingBudgetForm(initial={'month': today.month, 'year': today.year})

    return render(request, 'wardrobe/budget.html', {
        'budgets': budgets,
        'current_budget': current_budget,
        'form': form,
        'monthly_spending': monthly_spending,
    })


# ============================================================
# TRAVEL PACKING ASSISTANT
# ============================================================
@login_required
def travel_planner(request):
    plans = TravelPlan.objects.filter(user=request.user, is_active=True)

    if request.method == 'POST':
        form = TravelPlanForm(request.POST)
        if form.is_valid():
            plan = form.save(commit=False)
            plan.user = request.user
            plan.save()
            # Auto-generate packing list
            _auto_generate_packing_list(plan, request.user)
            messages.success(request, f'Travel plan to {plan.destination} created! ✈️')
            return redirect('travel_detail', pk=plan.pk)
    else:
        form = TravelPlanForm()

    return render(request, 'wardrobe/travel.html', {'plans': plans, 'form': form})


def _auto_generate_packing_list(plan, user):
    """Auto-generate a packing list based on trip type, weather, and duration."""
    trip_type_items = {
        'business': ['Formal shirt', 'Formal pants', 'Blazer', 'Tie', 'Formal shoes', 'Casual outfit'],
        'leisure': ['T-shirts', 'Jeans', 'Casual shoes', 'Shorts', 'Casual tops'],
        'beach': ['Swimsuit', 'Beach cover-up', 'Flip flops', 'Shorts', 'Sunglasses'],
        'adventure': ['Hiking boots', 'Moisture-wicking shirt', 'Cargo pants', 'Jacket', 'Socks'],
        'wedding': ['Formal wear', 'Evening dress/suit', 'Formal shoes', 'Accessories'],
        'weekend': ['Casual tops', 'Jeans', 'Sneakers', 'Light jacket'],
        'backpacking': ['Versatile t-shirts', 'Convertible pants', 'Comfortable shoes', 'Rain jacket'],
    }
    weather_items = {
        'cold': ['Warm winter coat', 'Thermal innerwear', 'Wool scarf & gloves'],
        'warm': ['Sunglasses', 'Breathable cotton tees', 'Sun hat'],
        'rainy': ['Compact umbrella', 'Waterproof jacket', 'Quick-dry footwear'],
        'mixed': ['Light layering cardigan'],
    }

    essentials = ['Underwear', 'Socks', 'Pajamas', 'Basic toiletries outfit']
    type_specific = trip_type_items.get(plan.trip_type, ['Casual outfit']) + weather_items.get(getattr(plan, 'weather', 'mixed'), [])

    # Create items from user's clean available wardrobe first
    user_items_qs = ClothingItem.objects.filter(user=user, status='available')
    if getattr(plan, 'weather', '') == 'cold':
        seasonal = user_items_qs.filter(season__in=['winter', 'autumn', 'all'])
        if seasonal.exists():
            user_items_qs = seasonal
    elif getattr(plan, 'weather', '') == 'warm':
        seasonal = user_items_qs.filter(season__in=['summer', 'spring', 'all'])
        if seasonal.exists():
            user_items_qs = seasonal
    user_items = user_items_qs.order_by('-times_worn')[:plan.duration * 2]

    for item in user_items:
        PackingItem.objects.get_or_create(
            travel_plan=plan,
            clothing_item=item,
            defaults={'item_name': item.name}
        )

    # Add generic essential items
    for item_name in essentials + type_specific:
        PackingItem.objects.get_or_create(
            travel_plan=plan,
            item_name=item_name,
            defaults={'is_essential': True}
        )


@login_required
def travel_detail(request, pk):
    plan = get_object_or_404(TravelPlan, pk=pk, user=request.user)
    packing_items = PackingItem.objects.filter(travel_plan=plan).select_related('clothing_item')

    if request.method == 'POST':
        item_id = request.POST.get('item_id')
        action = request.POST.get('action')
        if item_id and action:
            try:
                packing_item = PackingItem.objects.get(pk=item_id, travel_plan=plan)
                if action == 'toggle_packed':
                    packing_item.is_packed = not packing_item.is_packed
                    packing_item.save()
                elif action == 'delete':
                    packing_item.delete()
            except PackingItem.DoesNotExist:
                pass

        # Add custom item
        new_item = request.POST.get('new_item', '').strip()
        if new_item:
            PackingItem.objects.create(
                travel_plan=plan,
                item_name=new_item,
                is_essential=bool(request.POST.get('is_essential'))
            )
            messages.success(request, f'"{new_item}" added to packing list.')

        return redirect('travel_detail', pk=pk)

    packed_count = packing_items.filter(is_packed=True).count()
    total_count = packing_items.count()

    return render(request, 'wardrobe/travel_detail.html', {
        'plan': plan,
        'packing_items': packing_items,
        'packed_count': packed_count,
        'total_count': total_count,
        'progress': int((packed_count / total_count * 100) if total_count > 0 else 0),
    })


@login_required
def delete_travel_plan(request, pk):
    plan = get_object_or_404(TravelPlan, pk=pk, user=request.user)
    if request.method == 'POST':
        dest = plan.destination
        plan.delete()
        messages.success(request, f'Travel plan to {dest} deleted.')
    return redirect('travel_planner')


# ============================================================
# CAPSULE WARDROBE
# ============================================================
@login_required
def capsule_wardrobe(request):
    capsules = CapsuleWardrobe.objects.filter(user=request.user).prefetch_related('items')
    return render(request, 'wardrobe/capsule.html', {'capsules': capsules})


@login_required
def create_capsule(request):
    if request.method == 'POST':
        form = CapsuleWardrobeForm(request.POST)
        if form.is_valid():
            capsule = form.save(commit=False)
            capsule.user = request.user
            capsule.save()

            item_ids = request.POST.getlist('items')
            for item_id in item_ids:
                try:
                    item = ClothingItem.objects.get(pk=item_id, user=request.user)
                    capsule.items.add(item)
                except ClothingItem.DoesNotExist:
                    pass

            messages.success(request, f'Capsule wardrobe "{capsule.name}" created! 👗')
            return redirect('capsule_detail', pk=capsule.pk)
    else:
        form = CapsuleWardrobeForm()

    clothing_items = ClothingItem.objects.filter(user=request.user, status='available').select_related('category')
    return render(request, 'wardrobe/create_capsule.html', {
        'form': form,
        'clothing_items': clothing_items,
    })


@login_required
def capsule_detail(request, pk):
    capsule = get_object_or_404(CapsuleWardrobe, pk=pk, user=request.user)
    items = capsule.items.all()

    # Calculate possible outfit combinations
    tops = items.filter(category__name__icontains='top') | items.filter(name__icontains='shirt') | items.filter(name__icontains='blouse')
    bottoms = items.filter(category__name__icontains='bottom') | items.filter(name__icontains='pant') | items.filter(name__icontains='jean')
    combinations = tops.count() * max(bottoms.count(), 1)

    return render(request, 'wardrobe/capsule_detail.html', {
        'capsule': capsule,
        'items': items,
        'combinations': combinations,
    })


@login_required
def delete_capsule(request, pk):
    capsule = get_object_or_404(CapsuleWardrobe, pk=pk, user=request.user)
    if request.method == 'POST':
        capsule.delete()
        messages.success(request, 'Capsule wardrobe deleted.')
    return redirect('capsule_wardrobe')


# ============================================================
# SUSTAINABILITY
# ============================================================
@login_required
def sustainability(request):
    user = request.user
    today = date.today()
    three_months_ago = today - timedelta(days=90)

    # Identify unused items
    unused = ClothingItem.objects.filter(user=user).filter(
        Q(last_worn__lt=three_months_ago) | Q(last_worn__isnull=True, created_at__lt=timezone.now() - timedelta(days=90))
    ).order_by('last_worn')

    # Items marked for donation
    for_donation = ClothingItem.objects.filter(user=user, for_donation=True)
    donated = ClothingItem.objects.filter(user=user, status='donated')

    total_items = ClothingItem.objects.filter(user=user).count()
    worn_items = ClothingItem.objects.filter(user=user, times_worn__gt=0).count()

    if request.method == 'POST':
        item_id = request.POST.get('item_id')
        action = request.POST.get('action')
        if item_id and action:
            try:
                item = ClothingItem.objects.get(pk=item_id, user=user)
                if action == 'mark_donation':
                    item.for_donation = True
                    item.save()
                    messages.success(request, f'"{item.name}" marked for donation! 💚')
                elif action == 'mark_donated':
                    item.status = 'donated'
                    item.donation_date = today
                    item.save()
                    messages.success(request, f'"{item.name}" marked as donated! 🌱')
                elif action == 'unmark_donation':
                    item.for_donation = False
                    item.save()
            except ClothingItem.DoesNotExist:
                pass
        return redirect('sustainability')

    sustainability_score = round((worn_items / total_items * 100) if total_items > 0 else 0)

    return render(request, 'wardrobe/sustainability.html', {
        'unused': unused,
        'for_donation': for_donation,
        'donated': donated,
        'sustainability_score': sustainability_score,
        'worn_items': worn_items,
        'total_items': total_items,
    })


# ============================================================
# SUBCATEGORY AJAX
# ============================================================
@login_required
def get_subcategories(request):
    category_id = request.GET.get('category_id')
    subcategories = Subcategory.objects.filter(category_id=category_id).values('id', 'name')
    return JsonResponse({'subcategories': list(subcategories)})


# ============================================================
# AI-POWERED VIRTUAL OUTFIT MATCHER
# ============================================================
@login_required
def ai_outfit_matcher(request):
    selected_top = request.GET.get('top', '').strip()
    selected_bottom = request.GET.get('bottom', '').strip()
    selected_shoe = request.GET.get('shoes', '').strip()
    selected_accessories = request.GET.getlist('accessories')
    occasion = request.GET.get('occasion', '').strip()
    preferred_style = request.GET.get('style', '').strip()
    category_tab = request.GET.get('cat', '').strip()

    match_result = match_outfits_for_user(
        request.user,
        selected_top_id=selected_top or None,
        selected_bottom_id=selected_bottom or None,
        selected_shoe_id=selected_shoe or None,
        selected_accessory_ids=selected_accessories,
        occasion=occasion or None,
        preferred_style=preferred_style or None,
        limit=6,
    )

    all_user_items = ClothingItem.objects.filter(user=request.user).select_related('category', 'subcategory')
    if category_tab:
        gallery_items = all_user_items.filter(
            Q(category__slug=category_tab) | Q(subcategory__slug=category_tab)
        )
    else:
        gallery_items = all_user_items

    categories = Category.objects.filter(is_active=True)
    subcategories = Subcategory.objects.select_related('category').all()

    return render(request, 'wardrobe/ai_matcher.html', {
        'best_match': match_result['best_match'],
        'alternatives': match_result['alternatives'],
        'buckets': match_result['buckets'],
        'gallery_items': gallery_items[:36],
        'total_user_items': all_user_items.count(),
        'categories': categories,
        'subcategories': subcategories,
        'selected_top': selected_top,
        'selected_bottom': selected_bottom,
        'selected_shoe': selected_shoe,
        'selected_accessories': [str(a) for a in selected_accessories],
        'occasion': occasion,
        'preferred_style': preferred_style,
        'category_tab': category_tab,
        'occasion_choices': ClothingItem.OCCASION_CHOICES,
        'style_choices': ClothingItem.STYLE_CHOICES,
        'pattern_choices': ClothingItem.PATTERN_CHOICES,
        'season_choices': ClothingItem.SEASON_CHOICES,
        'status_choices': ClothingItem.STATUS_CHOICES,
    })


@login_required
def matcher_upload_images(request):
    """Upload one or multiple clothing photographs, optimize them, and run AI/local classification."""
    if request.method != 'POST':
        return redirect('ai_outfit_matcher')

    files = request.FILES.getlist('images')
    if not files:
        messages.error(request, 'Please select at least one clothing image to upload.')
        return redirect('ai_outfit_matcher')

    category_id = request.POST.get('category') or None
    subcategory_id = request.POST.get('subcategory') or None
    default_occasion = request.POST.get('occasion') or 'casual'
    default_style = request.POST.get('style_tag') or ''

    selected_cat = Category.objects.filter(pk=category_id).first() if category_id else None
    selected_subcat = Subcategory.objects.filter(pk=subcategory_id).first() if subcategory_id else None

    uploaded_count = 0
    errors = []

    for f in files:
        try:
            validate_uploaded_image(f)
            base_name = os.path.splitext(f.name)[0].replace('_', ' ').replace('-', ' ').strip()
            clean_title = base_name.title()[:120] or 'Uploaded Garment'

            item = ClothingItem(
                user=request.user,
                name=clean_title,
                category=selected_cat,
                subcategory=selected_subcat,
                occasion=default_occasion,
                style_tag=default_style or 'casual',
                status='available',
                image=f,
            )
            item.save()

            if item.image:
                optimize_image_file(item.image.path)
                analysis = analyze_clothing_image(
                    item.image.path,
                    filename=f.name,
                    fallback_category=selected_cat.name if selected_cat else None,
                )
                if default_style:
                    analysis['style'] = default_style
                apply_analysis_to_item(item, analysis, set_category_if_empty=(selected_cat is None))
            uploaded_count += 1
        except Exception as exc:
            errors.append(f'{f.name}: {exc}')

    if uploaded_count:
        messages.success(request, f'Uploaded & analyzed {uploaded_count} clothing photograph(s)!')
    if errors:
        messages.error(request, 'Some files were skipped: ' + '; '.join(errors))
    return redirect('ai_outfit_matcher')


@login_required
def matcher_edit_classification(request, pk):
    """Allow users to manually edit AI classification fields or re-run analysis."""
    item = get_object_or_404(ClothingItem, pk=pk, user=request.user)
    if request.method == 'POST':
        if request.POST.get('action') == 'reanalyze' and item.image:
            try:
                analysis = analyze_clothing_image(item.image.path, filename=item.image.name)
                item.color = ''
                item.secondary_color = ''
                apply_analysis_to_item(item, analysis, set_category_if_empty=False)
                messages.success(request, f'Re-analyzed "{item.name}".')
            except Exception:
                messages.error(request, 'Could not re-analyze this image.')
            return redirect('ai_outfit_matcher')

        form = OutfitMatcherClassificationForm(request.POST, instance=item)
        if form.is_valid():
            updated = form.save(commit=False)
            updated.ai_analyzed = True
            updated.save()
            messages.success(request, f'Updated classification for "{updated.name}".')
        else:
            messages.error(request, 'Please check the classification fields.')
    return redirect('ai_outfit_matcher')


@login_required
def matcher_score_api(request):
    """Live JSON endpoint for the Visual Outfit Builder score & explanation."""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    try:
        payload = json.loads(request.body)
        raw_ids = payload.get('item_ids', [])
        item_ids = [int(i) for i in raw_ids if str(i).isdigit()]
        occasion = payload.get('occasion') or None
        style = payload.get('style') or None

        items = list(
            ClothingItem.objects.filter(pk__in=item_ids, user=request.user, status='available')
            .select_related('category', 'subcategory')
        )
        result = score_outfit_combination(items, target_occasion=occasion, target_style=style)
        return JsonResponse(result)
    except Exception as exc:
        return JsonResponse({'error': str(exc)}, status=400)


@login_required
def matcher_save_outfit(request):
    """Save an AI-matched or visually built outfit (optionally marking it as favorite)."""
    if request.method != 'POST':
        return redirect('ai_outfit_matcher')

    name = (request.POST.get('name') or '').strip() or 'AI Matched Look'
    occasion = request.POST.get('occasion') or 'casual'
    style = request.POST.get('style') or ''
    notes = request.POST.get('description') or ''
    is_favorite = request.POST.get('action') == 'favorite' or bool(request.POST.get('is_favorite'))
    item_ids = [int(i) for i in request.POST.getlist('item_ids') if str(i).isdigit()]

    valid_items = list(
        ClothingItem.objects.filter(pk__in=item_ids, user=request.user, status='available')
        .select_related('category', 'subcategory')
    )
    if not valid_items:
        messages.error(request, 'Select at least one available clothing item to save an outfit.')
        return redirect('ai_outfit_matcher')

    evaluation = score_outfit_combination(valid_items, target_occasion=occasion, target_style=style or None)
    outfit = Outfit.objects.create(
        user=request.user,
        name=name[:200],
        occasion=occasion if occasion in dict(Outfit.OCCASION_CHOICES) else 'casual',
        description=notes or ' • '.join(evaluation['explanations']),
        compatibility_score=evaluation['score'],
        is_favorite=is_favorite,
        tags=style,
    )
    for order, ci in enumerate(valid_items):
        OutfitItem.objects.create(outfit=outfit, clothing_item=ci, layer_order=order)

    messages.success(
        request,
        f'Saved "{outfit.name}" ({outfit.compatibility_score}/100)'
        + (' and added to Favorites!' if is_favorite else '!')
    )
    return redirect('outfit_detail', pk=outfit.pk)
