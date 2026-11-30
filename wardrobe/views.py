"""
Main views for OUTFIT Smart Clothes Manager.
Covers: Auth, Dashboard, Landing
"""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth.forms import PasswordResetForm
from django.conf import settings
from django.db.models import Count, Sum, Avg, Q
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.http import JsonResponse, HttpResponse
from datetime import date, timedelta
from .models import (
    UserProfile, ClothingItem, Outfit, OutfitCalendar, Notification,
    WearHistory, Wishlist, ShoppingBudget, LaundryRecord, TravelPlan,
    CapsuleWardrobe, RecentlyViewed, Category, FeedbackMessage
)
from .forms import (
    CustomUserCreationForm, CustomLoginForm, UserProfileForm, SettingsForm,
    RecommendationFilterForm, AIChatForm, FeedbackForm
)
from .utils.color_detection import optimize_image_file
from django.db.models.signals import post_save
from django.dispatch import receiver


# ============================================================
# SIGNAL: Auto-create UserProfile
# ============================================================
@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.get_or_create(user=instance)


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    try:
        instance.profile.save()
    except UserProfile.DoesNotExist:
        UserProfile.objects.create(user=instance)


# ============================================================
# LANDING
# ============================================================
def landing(request):
    feature_bullets = [
        "AI Assistant",
        "16 Modules",
        "Outfit Calendar",
        "Smart Picks",
    ]
    features = [
        ("👗", "Digital Wardrobe", "Add, organize, and browse your clothing with beautiful image galleries"),
        ("✨", "Outfit Creator", "Combine items into outfits with compatibility scoring and ratings"),
        ("🌤️", "Weather-Based Picks", "Smart recommendations based on current weather and temperature"),
        ("🤖", "AI Fashion Chat", "Ask your AI stylist anything about your wardrobe and get instant advice"),
        ("📅", "Outfit Calendar", "Plan and schedule outfits for any day, week or month ahead"),
        ("🧺", "Laundry Manager", "Track clean vs dirty clothes, get reminders, never wear dirty clothes"),
        ("✈️", "Travel Planner", "Auto-generate packing lists for any trip type and destination"),
        ("💰", "Cost Per Wear", "Calculate true value of every piece – see your best and worst investments"),
        ("📊", "Analytics & Insights", "Beautiful charts showing wardrobe utilization, spending, and trends"),
    ]
    return render(request, 'landing.html', {'features': features, 'feature_bullets': feature_bullets})


def about_page(request):
    return render(request, 'about.html')


def contact_page(request):
    if request.method == 'POST':
        form = FeedbackForm(request.POST)
        if form.is_valid():
            feedback = form.save(commit=False)
            if request.user.is_authenticated:
                feedback.user = request.user
            feedback.save()
            messages.success(request, 'Thank you for your feedback! Your message has been saved.')
            return redirect('contact')
        messages.error(request, 'Please correct the errors below.')
    else:
        initial = {}
        if request.user.is_authenticated:
            initial = {
                'name': request.user.get_full_name() or request.user.username,
                'email': request.user.email,
            }
        form = FeedbackForm(initial=initial)
    return render(request, 'contact.html', {'form': form})


# ============================================================
# AUTH VIEWS
# ============================================================
def register(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            UserProfile.objects.get_or_create(user=user)
            login(request, user)
            messages.success(request, f'Welcome to OUTFIT, {user.first_name or user.username}! 🎉 Start building your wardrobe.')
            return redirect('dashboard')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = CustomUserCreationForm()
    return render(request, 'auth/register.html', {'form': form})


def user_login(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = CustomLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            if not request.POST.get('remember_me'):
                request.session.set_expiry(0)
            else:
                request.session.set_expiry(getattr(settings, 'SESSION_COOKIE_AGE', 86400 * 7))
            messages.success(request, f'Welcome back, {user.first_name or user.username}! 👋')
            next_url = request.POST.get('next') or request.GET.get('next') or ''
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)
            return redirect('dashboard')
        else:
            messages.error(request, 'Invalid username or password.')
    else:
        form = CustomLoginForm()
    return render(request, 'auth/login.html', {'form': form})


@login_required
def user_logout(request):
    logout(request)
    messages.info(request, 'You have been logged out. See you soon! 👗')
    return redirect('landing')


def forgot_password(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        if email:
            users = User.objects.filter(email=email)
            if users.exists():
                # Send password reset email
                form = PasswordResetForm({'email': email})
                if form.is_valid():
                    form.save(
                        request=request,
                        use_https=request.is_secure(),
                        email_template_name='auth/password_reset_email.html',
                        subject_template_name='auth/password_reset_subject.txt',
                    )
                messages.success(request, 'If that email exists, password reset instructions have been sent.')
            else:
                messages.error(request, 'No account found with that email address.')
        return redirect('forgot_password')
    return render(request, 'auth/forgot_password.html')


# ============================================================
# DASHBOARD
# ============================================================
@login_required
def dashboard(request):
    user = request.user
    today = date.today()

    # Core stats
    total_items = ClothingItem.objects.filter(user=user).count()
    total_outfits = Outfit.objects.filter(user=user).count()
    favorite_outfits = Outfit.objects.filter(user=user, is_favorite=True).count()
    dirty_items = ClothingItem.objects.filter(user=user, status='dirty').count()

    # Recent items
    recent_items = ClothingItem.objects.filter(user=user).select_related('category').order_by('-created_at')[:8]
    recent_outfits = Outfit.objects.filter(user=user).order_by('-created_at')[:6]

    # Today's calendar outfit
    todays_outfit = OutfitCalendar.objects.filter(user=user, date=today).select_related('outfit').first()

    # Upcoming calendar events (next 7 days)
    upcoming = OutfitCalendar.objects.filter(
        user=user,
        date__gte=today,
        date__lte=today + timedelta(days=7)
    ).select_related('outfit').order_by('date')[:5]

    # Notifications
    unread_notifications = Notification.objects.filter(user=user, is_read=False).count()

    # Wardrobe value
    total_value = ClothingItem.objects.filter(user=user).aggregate(
        total=Sum('purchase_price')
    )['total'] or 0

    # Category breakdown
    categories = ClothingItem.objects.filter(user=user).values(
        'category__name'
    ).annotate(count=Count('id')).order_by('-count')[:6]

    # Unused items (not worn in 30+ days)
    thirty_days_ago = today - timedelta(days=30)
    unused_items = ClothingItem.objects.filter(
        user=user,
        status='available'
    ).filter(
        Q(last_worn__lt=thirty_days_ago) | Q(last_worn__isnull=True)
    ).count()

    # Shopping budget for current month
    current_budget = ShoppingBudget.objects.filter(
        user=user, month=today.month, year=today.year
    ).first()

    # Most worn items
    most_worn = ClothingItem.objects.filter(user=user).order_by('-times_worn')[:5]

    # Favorite clothing items count & recently viewed
    favorite_items_count = ClothingItem.objects.filter(user=user, is_favorite=True).count()
    recently_viewed = RecentlyViewed.objects.filter(user=user).select_related('clothing_item', 'clothing_item__category')[:6]
    recent_wears = WearHistory.objects.filter(user=user).select_related('clothing_item', 'outfit')[:6]

    # Recent activities feed
    recent_activities = []
    for item in recent_items[:4]:
        recent_activities.append({
            'icon': 'bi-plus-circle-fill',
            'color': 'primary',
            'title': f'Added "{item.name}"',
            'meta': item.category.name if item.category else 'Wardrobe',
            'timestamp': item.created_at,
            'url': f'/wardrobe/{item.pk}/',
        })
    for outfit in recent_outfits[:3]:
        recent_activities.append({
            'icon': 'bi-stars',
            'color': 'secondary',
            'title': f'Created outfit "{outfit.name}"',
            'meta': outfit.get_occasion_display(),
            'timestamp': outfit.created_at,
            'url': f'/outfits/{outfit.pk}/',
        })
    for wear in recent_wears[:3]:
        recent_activities.append({
            'icon': 'bi-check2-circle',
            'color': 'success',
            'title': f'Wore "{wear.clothing_item.name}"',
            'meta': wear.worn_date.strftime('%b %d, %Y'),
            'timestamp': timezone.make_aware(timezone.datetime.combine(wear.worn_date, timezone.datetime.min.time())) if timezone.is_naive(timezone.datetime.combine(wear.worn_date, timezone.datetime.min.time())) else timezone.datetime.combine(wear.worn_date, timezone.datetime.min.time()),
            'url': f'/wardrobe/{wear.clothing_item.pk}/',
        })
    recent_activities.sort(key=lambda a: a['timestamp'], reverse=True)
    recent_activities = recent_activities[:8]

    # Weekly outfit activity (last 7 days)
    weekly_activity = []
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        wears_count = WearHistory.objects.filter(user=user, worn_date=day).count()
        planned_count = OutfitCalendar.objects.filter(user=user, date=day).count()
        weekly_activity.append({
            'day': day.strftime('%a'),
            'wears': wears_count,
            'planned': planned_count,
        })

    # Seasonal distribution
    season_labels = dict(ClothingItem.SEASON_CHOICES)
    season_raw = ClothingItem.objects.filter(user=user).values('season').annotate(count=Count('id'))
    season_stats = [
        {'season': season_labels.get(row['season'], row['season']), 'count': row['count']}
        for row in season_raw
    ]

    # Generate notifications if needed
    _generate_auto_notifications(user, dirty_items, unused_items, current_budget, today=today)

    context = {
        'total_items': total_items,
        'total_outfits': total_outfits,
        'favorite_outfits': favorite_outfits,
        'favorite_items_count': favorite_items_count,
        'dirty_items': dirty_items,
        'recent_items': recent_items,
        'recent_outfits': recent_outfits,
        'recently_viewed': recently_viewed,
        'recent_wears': recent_wears,
        'recent_activities': recent_activities,
        'todays_outfit': todays_outfit,
        'upcoming_outfits': upcoming,
        'unread_notifications': unread_notifications,
        'total_value': total_value,
        'categories': list(categories),
        'weekly_activity': weekly_activity,
        'season_stats': season_stats,
        'show_onboarding': total_items == 0 or total_outfits == 0,
        'unused_items': unused_items,
        'current_budget': current_budget,
        'most_worn': most_worn,
        'today': today,
    }
    return render(request, 'wardrobe/dashboard.html', context)


def _generate_auto_notifications(user, dirty_items, unused_items, budget, today=None):
    """Generate automatic notifications based on wardrobe state."""
    today = today or date.today()

    # Upcoming outfit reminder (today or tomorrow)
    upcoming_cal = OutfitCalendar.objects.filter(
        user=user,
        date__in=[today, today + timedelta(days=1)],
        is_worn=False
    ).select_related('outfit').first()
    if upcoming_cal:
        outfit_label = upcoming_cal.outfit.name if upcoming_cal.outfit else (upcoming_cal.occasion or 'Planned Look')
        Notification.objects.get_or_create(
            user=user,
            notification_type='outfit_reminder',
            is_read=False,
            defaults={
                'title': f'Upcoming Outfit: {outfit_label}',
                'message': f'Scheduled for {upcoming_cal.date.strftime("%b %d, %Y")}.',
                'link': '/calendar/',
            }
        )

    # Laundry notification
    if dirty_items > 3:
        Notification.objects.get_or_create(
            user=user,
            notification_type='laundry',
            is_read=False,
            defaults={
                'title': f'Laundry Reminder 🧺',
                'message': f'You have {dirty_items} items that need washing.',
                'link': '/laundry/',
            }
        )

    # Unused clothes notification
    if unused_items > 5:
        Notification.objects.get_or_create(
            user=user,
            notification_type='unused_clothes',
            is_read=False,
            defaults={
                'title': 'Clothes You Haven\'t Worn 👗',
                'message': f'{unused_items} items haven\'t been worn in 30+ days. Consider donating them!',
                'link': '/wardrobe/?filter=unused',
            }
        )

    # Budget warning
    if budget and budget.utilization_percent > 80:
        Notification.objects.get_or_create(
            user=user,
            notification_type='budget_warning',
            is_read=False,
            defaults={
                'title': 'Budget Alert 💸',
                'message': f'You\'ve used {budget.utilization_percent}% of your monthly shopping budget!',
                'link': '/budget/',
            }
        )


# ============================================================
# PROFILE
# ============================================================
@login_required
def user_profile(request):
    profile, created = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = UserProfileForm(request.POST, request.FILES, instance=profile, user=request.user)
        if form.is_valid():
            # Update User model fields
            request.user.first_name = form.cleaned_data.get('first_name', '')
            request.user.last_name = form.cleaned_data.get('last_name', '')
            request.user.email = form.cleaned_data.get('email', '')
            request.user.save()
            saved_profile = form.save()
            if 'profile_picture' in request.FILES and saved_profile.profile_picture:
                optimize_image_file(saved_profile.profile_picture.path, max_size=(600, 600))
            messages.success(request, 'Profile updated successfully! ✅')
            return redirect('user_profile')
        else:
            messages.error(request, 'Please correct the errors.')
    else:
        form = UserProfileForm(instance=profile, user=request.user, initial={
            'first_name': request.user.first_name,
            'last_name': request.user.last_name,
            'email': request.user.email,
        })

    # Profile stats
    stats = {
        'total_items': ClothingItem.objects.filter(user=request.user).count(),
        'total_outfits': Outfit.objects.filter(user=request.user).count(),
        'times_worn': WearHistory.objects.filter(user=request.user).count(),
        'total_value': ClothingItem.objects.filter(user=request.user).aggregate(
            total=Sum('purchase_price')
        )['total'] or 0,
    }

    return render(request, 'wardrobe/profile.html', {'form': form, 'profile': profile, 'stats': stats})


# ============================================================
# SETTINGS
# ============================================================
@login_required
def settings_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        if 'theme' in request.POST and 'monthly_budget' not in request.POST and 'currency' not in request.POST:
            theme = request.POST.get('theme')
            if theme in ['light', 'dark']:
                profile.theme = theme
                profile.save()
                return JsonResponse({'status': 'ok', 'theme': theme})
            return JsonResponse({'status': 'error'}, status=400)

        form = SettingsForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Settings saved successfully! ✅')
            return redirect('settings')
    else:
        form = SettingsForm(instance=profile)

    return render(request, 'wardrobe/settings.html', {'form': form, 'profile': profile})


# ============================================================
# NOTIFICATIONS
# ============================================================
@login_required
def notifications(request):
    all_notifications = Notification.objects.filter(user=request.user).order_by('-created_at')
    # Mark all as read
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)

    return render(request, 'wardrobe/notifications.html', {
        'notifications': all_notifications,
    })


@login_required
def mark_notification_read(request, pk):
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    notif.is_read = True
    notif.save()
    return JsonResponse({'status': 'ok'})


@login_required
def clear_all_notifications(request):
    if request.method == 'POST':
        Notification.objects.filter(user=request.user).delete()
        messages.success(request, 'All notifications cleared.')
    return redirect('notifications')


# ============================================================
# ANALYTICS
# ============================================================
@login_required
def analytics(request):
    user = request.user
    today = date.today()

    # Base queryset
    items = ClothingItem.objects.filter(user=user)
    outfits = Outfit.objects.filter(user=user)
    wear_history = WearHistory.objects.filter(user=user)

    # Summary stats
    total_items = items.count()
    total_outfits = outfits.count()
    total_value = items.aggregate(total=Sum('purchase_price'))['total'] or 0
    avg_times_worn = items.aggregate(avg=Avg('times_worn'))['avg'] or 0

    # Category distribution
    category_data = items.values('category__name').annotate(
        count=Count('id')
    ).order_by('-count')[:8]

    # Occasion distribution
    occasion_data = items.values('occasion').annotate(
        count=Count('id')
    ).order_by('-count')

    # Season distribution
    season_data = items.values('season').annotate(count=Count('id'))

    # Most worn items
    most_worn = items.order_by('-times_worn')[:10]

    # Least worn items
    least_worn = items.filter(status='available').order_by('times_worn')[:10]

    # Unused in last 30 days
    thirty_days_ago = today - timedelta(days=30)
    unused_count = items.filter(
        Q(last_worn__lt=thirty_days_ago) | Q(last_worn__isnull=True)
    ).count()

    # Wardrobe utilization
    worn_ever = items.filter(times_worn__gt=0).count()
    utilization_pct = round((worn_ever / total_items * 100) if total_items > 0 else 0, 1)

    # Cost per wear analysis
    cpw_items = []
    for item in items.filter(purchase_price__isnull=False, times_worn__gt=0):
        cpw_items.append({
            'name': item.name,
            'cpw': item.cost_per_wear,
            'price': float(item.purchase_price),
            'worn': item.times_worn,
        })
    cpw_items.sort(key=lambda x: x['cpw'])

    # Monthly wear history (last 6 months)
    monthly_data = []
    for i in range(5, -1, -1):
        month_date = today - timedelta(days=30 * i)
        count = wear_history.filter(
            worn_date__year=month_date.year,
            worn_date__month=month_date.month
        ).count()
        monthly_data.append({
            'month': month_date.strftime('%b %Y'),
            'count': count,
        })

    # Shopping expenditure by month
    shopping_data = []
    for i in range(5, -1, -1):
        month_date = today - timedelta(days=30 * i)
        spent = items.filter(
            purchase_date__year=month_date.year,
            purchase_date__month=month_date.month
        ).aggregate(total=Sum('purchase_price'))['total'] or 0
        shopping_data.append({
            'month': month_date.strftime('%b %Y'),
            'spent': float(spent),
        })

    # Status distribution
    status_data = items.values('status').annotate(count=Count('id'))

    # Brand analysis
    brand_data = items.exclude(brand='').values('brand').annotate(
        count=Count('id')
    ).order_by('-count')[:8]

    # Popular colors analysis
    color_data = list(
        items.exclude(color='').values('color').annotate(count=Count('id')).order_by('-count')[:8]
    )

    # Seasonal data with display labels
    season_map = dict(ClothingItem.SEASON_CHOICES)
    season_chart_data = [
        {'season': season_map.get(s['season'], s['season']), 'count': s['count']}
        for s in season_data
    ]

    # Outfit creation trend (last 6 months)
    outfit_trend = []
    for i in range(5, -1, -1):
        month_date = today - timedelta(days=30 * i)
        o_count = outfits.filter(
            created_at__year=month_date.year,
            created_at__month=month_date.month
        ).count()
        outfit_trend.append({
            'month': month_date.strftime('%b %Y'),
            'count': o_count,
        })

    # Recent usage history
    recent_wear_history = wear_history.select_related('clothing_item', 'outfit')[:10]

    # Actionable smart insights
    smart_insights = []
    if unused_count > 0:
        smart_insights.append({
            'icon': 'bi-lightbulb-fill',
            'tone': 'warning',
            'text': f'You have {unused_count} item(s) unused in the last 30 days — consider styling them in a new outfit or donating unused pieces.',
        })
    if total_items >= 4 and total_outfits < 3:
        smart_insights.append({
            'icon': 'bi-magic',
            'tone': 'primary',
            'text': 'Try creating more combinations with your existing clothes in the Outfit Studio to unlock higher wardrobe utilization.',
        })
    casual_count = outfits.filter(occasion__in=['casual', 'home', 'college', 'outdoor']).count()
    formal_count = outfits.filter(occasion__in=['formal', 'business', 'wedding']).count()
    if casual_count > formal_count and total_outfits > 0:
        smart_insights.append({
            'icon': 'bi-briefcase-fill',
            'tone': 'info',
            'text': f'Your wardrobe has more casual outfits ({casual_count}) than formal outfits ({formal_count}). Consider building a presentation or office look.',
        })
    laundry_count = items.filter(status='dirty').count()
    if laundry_count > 0:
        smart_insights.append({
            'icon': 'bi-droplet-fill',
            'tone': 'danger',
            'text': f'You currently have {laundry_count} item(s) in laundry. They are automatically excluded from smart outfit recommendations.',
        })
    if not smart_insights:
        smart_insights.append({
            'icon': 'bi-award-fill',
            'tone': 'success',
            'text': 'Your wardrobe is well balanced and actively utilized!',
        })

    context = {
        'total_items': total_items,
        'total_outfits': total_outfits,
        'total_value': total_value,
        'avg_times_worn': round(avg_times_worn, 1),
        'category_data': list(category_data),
        'occasion_data': list(occasion_data),
        'season_data': season_chart_data,
        'color_data': color_data,
        'outfit_trend': outfit_trend,
        'recent_wear_history': recent_wear_history,
        'smart_insights': smart_insights,
        'most_worn': most_worn,
        'least_worn': least_worn,
        'unused_count': unused_count,
        'utilization_pct': utilization_pct,
        'cpw_items': cpw_items[:10],
        'monthly_data': monthly_data,
        'shopping_data': shopping_data,
        'status_data': list(status_data),
        'brand_data': list(brand_data),
        'favorite_outfits': outfits.filter(is_favorite=True).count(),
    }
    return render(request, 'wardrobe/analytics.html', context)
