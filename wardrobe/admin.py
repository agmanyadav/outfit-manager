from django.contrib import admin
from .models import (
    UserProfile, Category, Subcategory, ClothingItem, Outfit, OutfitItem,
    OutfitCalendar, WearHistory, LaundryRecord, Wishlist, ShoppingBudget,
    TravelPlan, PackingItem, Notification, OutfitRating, RecentlyViewed,
    CapsuleWardrobe, FeedbackMessage
)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'gender', 'location', 'theme', 'created_at']
    search_fields = ['user__username', 'user__email']
    list_filter = ['theme', 'gender']


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'is_active', 'order']
    prepopulated_fields = {'slug': ('name',)}
    list_filter = ['is_active']


@admin.register(Subcategory)
class SubcategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'slug']
    prepopulated_fields = {'slug': ('name',)}


class OutfitItemInline(admin.TabularInline):
    model = OutfitItem
    extra = 1


@admin.register(ClothingItem)
class ClothingItemAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'category', 'color', 'status', 'times_worn', 'created_at']
    list_filter = ['category', 'status', 'season', 'occasion', 'condition']
    search_fields = ['name', 'user__username', 'brand', 'color']
    date_hierarchy = 'created_at'


@admin.register(Outfit)
class OutfitAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'occasion', 'rating', 'is_favorite', 'times_worn']
    list_filter = ['occasion', 'season', 'is_favorite']
    search_fields = ['name', 'user__username']
    inlines = [OutfitItemInline]


@admin.register(OutfitCalendar)
class OutfitCalendarAdmin(admin.ModelAdmin):
    list_display = ['user', 'date', 'outfit', 'is_worn', 'is_special_occasion']
    list_filter = ['is_worn', 'is_special_occasion']
    date_hierarchy = 'date'


@admin.register(WearHistory)
class WearHistoryAdmin(admin.ModelAdmin):
    list_display = ['clothing_item', 'user', 'worn_date', 'occasion']
    list_filter = ['occasion']
    date_hierarchy = 'worn_date'


@admin.register(LaundryRecord)
class LaundryRecordAdmin(admin.ModelAdmin):
    list_display = ['clothing_item', 'user', 'status', 'added_date', 'cleaned_date']
    list_filter = ['status']


@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'brand', 'estimated_price', 'priority', 'is_purchased']
    list_filter = ['priority', 'is_purchased']


@admin.register(ShoppingBudget)
class ShoppingBudgetAdmin(admin.ModelAdmin):
    list_display = ['user', 'month', 'year', 'budget_amount', 'spent_amount']


@admin.register(TravelPlan)
class TravelPlanAdmin(admin.ModelAdmin):
    list_display = ['destination', 'user', 'start_date', 'end_date', 'trip_type']
    list_filter = ['trip_type']


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['title', 'user', 'notification_type', 'is_read', 'created_at']
    list_filter = ['notification_type', 'is_read']


@admin.register(CapsuleWardrobe)
class CapsuleWardrobeAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'occasion', 'created_at']


admin.site.register(OutfitItem)
admin.site.register(PackingItem)
admin.site.register(OutfitRating)
admin.site.register(RecentlyViewed)
admin.site.register(FeedbackMessage)
admin.site.site_header = "OUTFIT Admin"
admin.site.site_title = "OUTFIT Admin"
admin.site.index_title = "Smart Clothes Manager Administration"
