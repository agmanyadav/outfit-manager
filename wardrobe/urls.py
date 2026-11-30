from django.urls import path, include
from django.contrib.auth import views as auth_views
from . import views
from . import wardrobe_views

urlpatterns = [
    # Landing & Presentation Pages
    path('', views.landing, name='landing'),
    path('about/', views.about_page, name='about'),
    path('contact/', views.contact_page, name='contact'),

    # Auth
    path('auth/register/', views.register, name='register'),
    path('auth/login/', views.user_login, name='login'),
    path('auth/logout/', views.user_logout, name='logout'),
    path('auth/forgot-password/', views.forgot_password, name='forgot_password'),
    path('auth/password-reset/', auth_views.PasswordResetView.as_view(
        template_name='auth/password_reset.html',
        email_template_name='auth/password_reset_email.html',
        subject_template_name='auth/password_reset_subject.txt',
    ), name='password_reset'),
    path('auth/password-reset/done/', auth_views.PasswordResetDoneView.as_view(
        template_name='auth/password_reset_done.html'
    ), name='password_reset_done'),
    path('auth/reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='auth/password_reset_confirm.html'
    ), name='password_reset_confirm'),
    path('auth/reset/done/', auth_views.PasswordResetCompleteView.as_view(
        template_name='auth/password_reset_complete.html'
    ), name='password_reset_complete'),

    # Dashboard
    path('dashboard/', views.dashboard, name='dashboard'),

    # Profile & Settings
    path('profile/', views.user_profile, name='user_profile'),
    path('settings/', views.settings_view, name='settings'),

    # Wardrobe
    path('wardrobe/', wardrobe_views.wardrobe, name='wardrobe'),
    path('wardrobe/add/', wardrobe_views.add_clothing, name='add_clothing'),
    path('wardrobe/<int:pk>/', wardrobe_views.clothing_detail, name='clothing_detail'),
    path('wardrobe/<int:pk>/json/', wardrobe_views.clothing_detail_json, name='clothing_detail_json'),
    path('wardrobe/<int:pk>/edit/', wardrobe_views.edit_clothing, name='edit_clothing'),
    path('wardrobe/<int:pk>/delete/', wardrobe_views.delete_clothing, name='delete_clothing'),
    path('wardrobe/<int:pk>/toggle-favorite/', wardrobe_views.toggle_favorite_clothing, name='toggle_favorite_clothing'),
    path('wardrobe/<int:pk>/mark-worn/', wardrobe_views.mark_worn, name='mark_worn'),
    path('wardrobe/export/csv/', wardrobe_views.export_wardrobe_csv, name='export_wardrobe_csv'),

    # Outfits
    path('outfits/', wardrobe_views.my_outfits, name='my_outfits'),
    path('outfits/create/', wardrobe_views.create_outfit, name='create_outfit'),
    path('outfits/<int:pk>/', wardrobe_views.outfit_detail, name='outfit_detail'),
    path('outfits/<int:pk>/edit/', wardrobe_views.edit_outfit, name='edit_outfit'),
    path('outfits/<int:pk>/delete/', wardrobe_views.delete_outfit, name='delete_outfit'),
    path('outfits/<int:pk>/toggle-favorite/', wardrobe_views.toggle_favorite_outfit, name='toggle_favorite_outfit'),
    path('outfits/<int:pk>/rate/', wardrobe_views.rate_outfit, name='rate_outfit'),
    path('outfits/<int:pk>/mark-worn/', wardrobe_views.mark_outfit_worn, name='mark_outfit_worn'),
    path('outfits/shared/<uuid:token>/', wardrobe_views.shared_outfit, name='shared_outfit'),

    # Favorites
    path('favorites/', wardrobe_views.favorites, name='favorites'),

    # Recommendations
    path('recommendations/', wardrobe_views.recommendations, name='recommendations'),
    path('recommendations/save/', wardrobe_views.save_recommended_outfit, name='save_recommended_outfit'),

    # AI Assistant & Virtual Outfit Matcher
    path('ai-assistant/', wardrobe_views.ai_assistant, name='ai_assistant'),
    path('ai-assistant/chat/', wardrobe_views.ai_chat_api, name='ai_chat_api'),
    path('ai-matcher/', wardrobe_views.ai_outfit_matcher, name='ai_outfit_matcher'),
    path('ai-matcher/upload/', wardrobe_views.matcher_upload_images, name='matcher_upload_images'),
    path('ai-matcher/item/<int:pk>/edit/', wardrobe_views.matcher_edit_classification, name='matcher_edit_classification'),
    path('ai-matcher/score/', wardrobe_views.matcher_score_api, name='matcher_score_api'),
    path('ai-matcher/save/', wardrobe_views.matcher_save_outfit, name='matcher_save_outfit'),

    # Calendar
    path('calendar/', wardrobe_views.outfit_calendar, name='outfit_calendar'),
    path('calendar/events/', wardrobe_views.calendar_events_json, name='calendar_events_json'),
    path('calendar/schedule/', wardrobe_views.schedule_outfit, name='schedule_outfit'),
    path('calendar/<int:pk>/edit/', wardrobe_views.edit_calendar_entry, name='edit_calendar_entry'),
    path('calendar/<int:pk>/toggle-worn/', wardrobe_views.toggle_calendar_worn, name='toggle_calendar_worn'),
    path('calendar/<int:pk>/delete/', wardrobe_views.delete_calendar_entry, name='delete_calendar_entry'),

    # Laundry
    path('laundry/', wardrobe_views.laundry_manager, name='laundry_manager'),

    # Wishlist
    path('wishlist/', wardrobe_views.wishlist, name='wishlist'),
    path('wishlist/add/', wardrobe_views.add_wishlist, name='add_wishlist'),
    path('wishlist/<int:pk>/edit/', wardrobe_views.edit_wishlist, name='edit_wishlist'),
    path('wishlist/<int:pk>/toggle-purchased/', wardrobe_views.toggle_purchased, name='toggle_purchased'),
    path('wishlist/<int:pk>/delete/', wardrobe_views.delete_wishlist, name='delete_wishlist'),

    # Shopping Budget
    path('budget/', wardrobe_views.shopping_budget, name='shopping_budget'),

    # Travel Planner
    path('travel/', wardrobe_views.travel_planner, name='travel_planner'),
    path('travel/<int:pk>/', wardrobe_views.travel_detail, name='travel_detail'),
    path('travel/<int:pk>/delete/', wardrobe_views.delete_travel_plan, name='delete_travel_plan'),

    # Capsule Wardrobe
    path('capsule/', wardrobe_views.capsule_wardrobe, name='capsule_wardrobe'),
    path('capsule/create/', wardrobe_views.create_capsule, name='create_capsule'),
    path('capsule/<int:pk>/', wardrobe_views.capsule_detail, name='capsule_detail'),
    path('capsule/<int:pk>/delete/', wardrobe_views.delete_capsule, name='delete_capsule'),

    # Sustainability
    path('sustainability/', wardrobe_views.sustainability, name='sustainability'),

    # Analytics
    path('analytics/', views.analytics, name='analytics'),

    # Notifications
    path('notifications/', views.notifications, name='notifications'),
    path('notifications/<int:pk>/read/', views.mark_notification_read, name='mark_notification_read'),
    path('notifications/clear/', views.clear_all_notifications, name='clear_all_notifications'),

    # AJAX
    path('ajax/subcategories/', wardrobe_views.get_subcategories, name='get_subcategories'),
]
