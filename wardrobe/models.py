from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from django.utils.text import slugify
import os
import uuid


def _safe_upload_name(filename):
    base, ext = os.path.splitext(os.path.basename(filename))
    safe_base = slugify(base)[:50] or 'image'
    safe_ext = ext.lstrip('.').lower() or 'jpg'
    return safe_base, safe_ext


def user_profile_pic_path(instance, filename):
    safe_base, safe_ext = _safe_upload_name(filename)
    return f'profiles/{instance.user.id}/{safe_base}_{uuid.uuid4().hex[:8]}.{safe_ext}'


def clothing_image_path(instance, filename):
    safe_base, safe_ext = _safe_upload_name(filename)
    return f'clothing/{instance.user.id}/{safe_base}_{uuid.uuid4().hex[:8]}.{safe_ext}'


def outfit_image_path(instance, filename):
    safe_base, safe_ext = _safe_upload_name(filename)
    return f'outfits/{instance.user.id}/{safe_base}_{uuid.uuid4().hex[:8]}.{safe_ext}'


class UserProfile(models.Model):
    GENDER_CHOICES = [
        ('M', 'Male'),
        ('F', 'Female'),
        ('NB', 'Non-Binary'),
        ('O', 'Other'),
        ('P', 'Prefer not to say'),
    ]
    THEME_CHOICES = [
        ('light', 'Light'),
        ('dark', 'Dark'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    profile_picture = models.ImageField(upload_to=user_profile_pic_path, blank=True, null=True)
    bio = models.TextField(blank=True)
    gender = models.CharField(max_length=5, choices=GENDER_CHOICES, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    location = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    style_preferences = models.TextField(blank=True, help_text='Comma-separated style preferences')
    theme = models.CharField(max_length=10, choices=THEME_CHOICES, default='light')
    monthly_budget = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    currency = models.CharField(max_length=5, default='INR')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username}'s Profile"

    def get_profile_picture_url(self):
        if self.profile_picture and self.profile_picture.name:
            try:
                if self.profile_picture.storage.exists(self.profile_picture.name):
                    return self.profile_picture.url
            except Exception:
                pass
        return '/static/images/default_avatar.png'


class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    icon = models.CharField(max_length=50, blank=True, help_text='Bootstrap icon class')
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    order = models.IntegerField(default=0)

    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ['order', 'name']

    def __str__(self):
        return self.name


class Subcategory(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='subcategories')
    name = models.CharField(max_length=100)
    slug = models.SlugField()

    class Meta:
        verbose_name_plural = 'Subcategories'
        unique_together = ['category', 'slug']

    def __str__(self):
        return f"{self.category.name} > {self.name}"


class ClothingItem(models.Model):
    SEASON_CHOICES = [
        ('spring', 'Spring'),
        ('summer', 'Summer'),
        ('autumn', 'Autumn'),
        ('winter', 'Winter'),
        ('all', 'All Seasons'),
    ]
    OCCASION_CHOICES = [
        ('casual', 'Casual'),
        ('formal', 'Formal'),
        ('business', 'Business'),
        ('party', 'Party'),
        ('wedding', 'Wedding'),
        ('outdoor', 'Outdoor'),
        ('sports', 'Sports/Athletic'),
        ('beach', 'Beach'),
        ('home', 'Home/Lounge'),
        ('date', 'Date Night'),
        ('college', 'College'),
        ('travel', 'Travel'),
    ]
    CONDITION_CHOICES = [
        ('new', 'New'),
        ('excellent', 'Excellent'),
        ('good', 'Good'),
        ('fair', 'Fair'),
        ('poor', 'Poor'),
    ]
    SIZE_CHOICES = [
        ('XS', 'XS'),
        ('S', 'S'),
        ('M', 'M'),
        ('L', 'L'),
        ('XL', 'XL'),
        ('XXL', 'XXL'),
        ('XXXL', 'XXXL'),
        ('28', '28'),
        ('30', '30'),
        ('32', '32'),
        ('34', '34'),
        ('36', '36'),
        ('38', '38'),
        ('40', '40'),
        ('custom', 'Custom/Other'),
    ]
    STATUS_CHOICES = [
        ('available', 'Available'),
        ('dirty', 'Dirty/Needs Wash'),
        ('dry_cleaning', 'At Dry Cleaning'),
        ('donated', 'Donated'),
        ('for_sale', 'For Sale'),
        ('damaged', 'Damaged'),
    ]
    PATTERN_CHOICES = [
        ('solid', 'Solid'),
        ('striped', 'Striped'),
        ('checked', 'Checked / Plaid'),
        ('floral', 'Floral'),
        ('printed', 'Printed / Graphic'),
        ('textured', 'Textured / Knit'),
        ('denim', 'Denim'),
        ('other', 'Other'),
    ]
    STYLE_CHOICES = [
        ('casual', 'Casual'),
        ('smart_casual', 'Smart Casual'),
        ('formal', 'Formal'),
        ('party', 'Party'),
        ('ethnic', 'Ethnic'),
        ('streetwear', 'Streetwear'),
        ('sporty', 'Sporty / Athleisure'),
        ('bohemian', 'Bohemian'),
        ('classic', 'Classic'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='clothing_items')
    name = models.CharField(max_length=200)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, related_name='clothing_items')
    subcategory = models.ForeignKey(Subcategory, on_delete=models.SET_NULL, null=True, blank=True)
    image = models.ImageField(upload_to=clothing_image_path, blank=True, null=True)
    color = models.CharField(max_length=50, blank=True)
    color_hex = models.CharField(max_length=7, blank=True, help_text='Auto-detected hex color')
    secondary_color = models.CharField(max_length=50, blank=True)
    brand = models.CharField(max_length=100, blank=True)
    size = models.CharField(max_length=20, choices=SIZE_CHOICES, blank=True)
    custom_size = models.CharField(max_length=50, blank=True)
    purchase_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    purchase_date = models.DateField(null=True, blank=True)
    season = models.CharField(max_length=10, choices=SEASON_CHOICES, default='all')
    occasion = models.CharField(max_length=20, choices=OCCASION_CHOICES, default='casual')
    material = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    washing_instructions = models.TextField(blank=True)
    condition = models.CharField(max_length=20, choices=CONDITION_CHOICES, default='good')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='available')
    pattern = models.CharField(max_length=20, choices=PATTERN_CHOICES, default='solid', blank=True)
    style_tag = models.CharField(max_length=20, choices=STYLE_CHOICES, default='casual', blank=True)
    ai_analyzed = models.BooleanField(default=False)
    ai_analysis_notes = models.TextField(blank=True)
    times_worn = models.IntegerField(default=0)
    last_worn = models.DateField(null=True, blank=True)
    is_favorite = models.BooleanField(default=False)
    tags = models.CharField(max_length=255, blank=True, help_text='Comma-separated tags')
    for_donation = models.BooleanField(default=False)
    donation_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} ({self.user.username})"

    @property
    def cost_per_wear(self):
        if self.purchase_price and self.times_worn > 0:
            return round(float(self.purchase_price) / self.times_worn, 2)
        return None

    @property
    def is_available(self):
        return self.status == 'available'

    @property
    def days_since_worn(self):
        if self.last_worn:
            return (timezone.now().date() - self.last_worn).days
        return None

    def get_image_url(self):
        if self.image and self.image.name:
            try:
                if self.image.storage.exists(self.image.name):
                    return self.image.url
            except Exception:
                pass
        return '/static/images/no_image.png'


class Outfit(models.Model):
    OCCASION_CHOICES = ClothingItem.OCCASION_CHOICES
    RATING_CHOICES = [(i, str(i)) for i in range(1, 6)]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='outfits')
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    occasion = models.CharField(max_length=20, choices=OCCASION_CHOICES, default='casual')
    season = models.CharField(max_length=10, choices=ClothingItem.SEASON_CHOICES, default='all')
    cover_image = models.ImageField(upload_to=outfit_image_path, blank=True, null=True)
    items = models.ManyToManyField(ClothingItem, through='OutfitItem', related_name='outfits')
    is_favorite = models.BooleanField(default=False)
    rating = models.IntegerField(choices=RATING_CHOICES, null=True, blank=True,
                                  validators=[MinValueValidator(1), MaxValueValidator(5)])
    compatibility_score = models.IntegerField(default=0,
                                               validators=[MinValueValidator(0), MaxValueValidator(100)])
    tags = models.CharField(max_length=255, blank=True)
    times_worn = models.IntegerField(default=0)
    last_worn = models.DateField(null=True, blank=True)
    share_token = models.UUIDField(null=True, blank=True, editable=False, db_index=True)
    is_shared = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.share_token:
            self.share_token = uuid.uuid4()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.user.username})"

    def get_cover_image_url(self):
        if self.cover_image and self.cover_image.name:
            try:
                if self.cover_image.storage.exists(self.cover_image.name):
                    return self.cover_image.url
            except Exception:
                pass
        first_item = self.outfititem_set.select_related('clothing_item').first()
        if first_item and first_item.clothing_item.image:
            return first_item.clothing_item.get_image_url()
        return '/static/images/no_outfit.png'


class OutfitItem(models.Model):
    outfit = models.ForeignKey(Outfit, on_delete=models.CASCADE)
    clothing_item = models.ForeignKey(ClothingItem, on_delete=models.CASCADE)
    layer_order = models.IntegerField(default=0)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['layer_order']

    def __str__(self):
        return f"{self.outfit.name} - {self.clothing_item.name}"


class OutfitCalendar(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='calendar_entries')
    outfit = models.ForeignKey(Outfit, on_delete=models.SET_NULL, null=True, blank=True)
    date = models.DateField()
    notes = models.TextField(blank=True)
    occasion = models.CharField(max_length=100, blank=True)
    is_special_occasion = models.BooleanField(default=False)
    is_worn = models.BooleanField(default=False)
    reminder = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['date']
        unique_together = ['user', 'date']

    def __str__(self):
        return f"{self.user.username} - {self.date}"


class WearHistory(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wear_history')
    clothing_item = models.ForeignKey(ClothingItem, on_delete=models.CASCADE, related_name='wear_history')
    outfit = models.ForeignKey(Outfit, on_delete=models.SET_NULL, null=True, blank=True)
    worn_date = models.DateField(default=timezone.now)
    occasion = models.CharField(max_length=50, blank=True)
    weather = models.CharField(max_length=100, blank=True)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['-worn_date']

    def __str__(self):
        return f"{self.clothing_item.name} worn on {self.worn_date}"


class LaundryRecord(models.Model):
    STATUS_CHOICES = [
        ('dirty', 'Dirty'),
        ('in_wash', 'In Wash'),
        ('drying', 'Drying'),
        ('clean', 'Clean'),
        ('dry_cleaning', 'Sent to Dry Cleaning'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='laundry_records')
    clothing_item = models.ForeignKey(ClothingItem, on_delete=models.CASCADE, related_name='laundry_records')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='dirty')
    added_date = models.DateTimeField(auto_now_add=True)
    cleaned_date = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['-added_date']

    def __str__(self):
        return f"{self.clothing_item.name} - {self.status}"


class Wishlist(models.Model):
    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wishlist')
    name = models.CharField(max_length=200)
    brand = models.CharField(max_length=100, blank=True)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True)
    estimated_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    actual_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    image_url = models.URLField(blank=True)
    product_url = models.URLField(blank=True)
    notes = models.TextField(blank=True)
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='medium')
    is_purchased = models.BooleanField(default=False)
    purchased_date = models.DateField(null=True, blank=True)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-added_at']

    def __str__(self):
        return f"{self.name} ({self.user.username})"


class ShoppingBudget(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='budgets')
    month = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(12)])
    year = models.IntegerField()
    budget_amount = models.DecimalField(max_digits=10, decimal_places=2)
    spent_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['user', 'month', 'year']
        ordering = ['-year', '-month']

    def __str__(self):
        return f"{self.user.username} - {self.month}/{self.year}"

    @property
    def remaining(self):
        return float(self.budget_amount) - float(self.spent_amount)

    @property
    def utilization_percent(self):
        if self.budget_amount > 0:
            return round((float(self.spent_amount) / float(self.budget_amount)) * 100, 1)
        return 0


class TravelPlan(models.Model):
    TRIP_TYPE_CHOICES = [
        ('business', 'Business'),
        ('leisure', 'Leisure/Vacation'),
        ('beach', 'Beach/Resort'),
        ('adventure', 'Adventure/Hiking'),
        ('wedding', 'Wedding/Formal Event'),
        ('weekend', 'Weekend Getaway'),
        ('backpacking', 'Backpacking'),
    ]
    WEATHER_CHOICES = [
        ('mixed', 'Mixed / Moderate'),
        ('warm', 'Warm & Sunny'),
        ('cold', 'Cold / Winter'),
        ('rainy', 'Rainy / Monsoon'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='travel_plans')
    destination = models.CharField(max_length=200)
    start_date = models.DateField()
    end_date = models.DateField()
    trip_type = models.CharField(max_length=20, choices=TRIP_TYPE_CHOICES, default='leisure')
    weather = models.CharField(max_length=20, choices=WEATHER_CHOICES, default='mixed')
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-start_date']

    def __str__(self):
        return f"{self.destination} ({self.start_date} to {self.end_date})"

    @property
    def duration(self):
        return (self.end_date - self.start_date).days + 1


class PackingItem(models.Model):
    travel_plan = models.ForeignKey(TravelPlan, on_delete=models.CASCADE, related_name='packing_items')
    clothing_item = models.ForeignKey(ClothingItem, on_delete=models.SET_NULL, null=True, blank=True)
    item_name = models.CharField(max_length=200)
    quantity = models.IntegerField(default=1)
    is_packed = models.BooleanField(default=False)
    is_essential = models.BooleanField(default=False)
    notes = models.CharField(max_length=255, blank=True)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['is_packed', 'item_name']

    def __str__(self):
        return f"{self.item_name} for {self.travel_plan.destination}"


class Notification(models.Model):
    TYPE_CHOICES = [
        ('outfit_reminder', 'Outfit Reminder'),
        ('laundry', 'Laundry Reminder'),
        ('budget_warning', 'Budget Warning'),
        ('unused_clothes', 'Unused Clothes Alert'),
        ('travel', 'Travel Reminder'),
        ('general', 'General'),
        ('donation', 'Donation Suggestion'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=200)
    message = models.TextField()
    notification_type = models.CharField(max_length=30, choices=TYPE_CHOICES, default='general')
    is_read = models.BooleanField(default=False)
    link = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    scheduled_for = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({self.user.username})"


class OutfitRating(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='outfit_ratings')
    outfit = models.ForeignKey(Outfit, on_delete=models.CASCADE, related_name='ratings')
    rating = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    review = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['user', 'outfit']

    def __str__(self):
        return f"{self.outfit.name} - {self.rating}/5"


class RecentlyViewed(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='recently_viewed')
    clothing_item = models.ForeignKey(ClothingItem, on_delete=models.CASCADE)
    viewed_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-viewed_at']
        unique_together = ['user', 'clothing_item']

    def __str__(self):
        return f"{self.user.username} viewed {self.clothing_item.name}"


class CapsuleWardrobe(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='capsule_wardrobes')
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    items = models.ManyToManyField(ClothingItem, related_name='capsule_wardrobes', blank=True)
    occasion = models.CharField(max_length=20, choices=ClothingItem.OCCASION_CHOICES, default='casual')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} ({self.user.username})"

    @property
    def item_count(self):
        return self.items.count()


class FeedbackMessage(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='feedback_messages')
    name = models.CharField(max_length=120)
    email = models.EmailField()
    subject = models.CharField(max_length=200)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.subject} ({self.name})"
