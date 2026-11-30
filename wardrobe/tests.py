from io import BytesIO
from datetime import date, timedelta
import json
import os
import tempfile

from PIL import Image
from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import (
    Category, Subcategory, ClothingItem, Outfit, OutfitItem,
    OutfitCalendar, WearHistory, Wishlist, ShoppingBudget,
    TravelPlan, CapsuleWardrobe, Notification, UserProfile, FeedbackMessage
)


def create_test_image(name='shirt.png', color=(30, 80, 180), fmt='PNG', content_type='image/png'):
    buf = BytesIO()
    img = Image.new('RGB', (80, 80), color=color)
    img.save(buf, format=fmt)
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type=content_type)


_TEST_MEDIA_DIR = tempfile.TemporaryDirectory()


@override_settings(MEDIA_ROOT=_TEST_MEDIA_DIR.name)
class SmartWardrobeFullSuiteTests(TestCase):
    def setUp(self):
        self.cat_tops = Category.objects.create(name='Tops', slug='tops', order=1)
        self.cat_bottoms = Category.objects.create(name='Bottoms', slug='bottoms', order=2)
        self.cat_shoes = Category.objects.create(name='Footwear', slug='footwear', order=3)
        self.sub_shirts = Subcategory.objects.create(category=self.cat_tops, name='Shirts', slug='shirts')

        self.user = User.objects.create_user(
            username='alice', email='alice@example.com', password='StrongPass123!',
            first_name='Alice', last_name='Style'
        )
        self.other_user = User.objects.create_user(
            username='bob', email='bob@example.com', password='StrongPass123!'
        )

        self.top = ClothingItem.objects.create(
            user=self.user, name='White Linen Shirt', category=self.cat_tops,
            subcategory=self.sub_shirts, color='white', brand='Zara',
            season='summer', occasion='casual', status='available', purchase_price=1500
        )
        self.bottom = ClothingItem.objects.create(
            user=self.user, name='Navy Chinos', category=self.cat_bottoms,
            color='navy', brand='Uniqlo', season='all', occasion='casual',
            status='available', purchase_price=2200
        )
        self.shoe = ClothingItem.objects.create(
            user=self.user, name='White Sneakers', category=self.cat_shoes,
            color='white', season='all', occasion='casual', status='available'
        )
        self.dirty_item = ClothingItem.objects.create(
            user=self.user, name='Dirty Gym Tee', category=self.cat_tops,
            color='gray', season='summer', occasion='casual', status='dirty'
        )
        self.other_item = ClothingItem.objects.create(
            user=self.other_user, name='Bob Private Jacket', category=self.cat_tops,
            color='black', status='available'
        )

    def test_landing_and_auth_flows(self):
        resp = self.client.get(reverse('landing'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'How OUTFIT Works')

        # Register new user
        reg_resp = self.client.post(reverse('register'), {
            'first_name': 'Clara',
            'last_name': 'Vogue',
            'username': 'clara',
            'email': 'clara@example.com',
            'password1': 'ComplexPass99!',
            'password2': 'ComplexPass99!',
        })
        self.assertRedirects(reg_resp, reverse('dashboard'))
        self.assertTrue(User.objects.filter(username='clara').exists())

        # Logout and login with email
        logout_resp = self.client.get(reverse('logout'))
        self.assertRedirects(logout_resp, reverse('landing'))

        login_resp = self.client.post(reverse('login'), {
            'username': 'alice@example.com',
            'password': 'StrongPass123!',
            'remember_me': '1',
        })
        self.assertRedirects(login_resp, reverse('dashboard'))

    def test_dashboard_profile_and_settings(self):
        self.client.force_login(self.user)
        dash = self.client.get(reverse('dashboard'))
        self.assertEqual(dash.status_code, 200)
        self.assertContains(dash, 'White Linen Shirt')
        self.assertContains(dash, 'Recent Activities')

        # Profile update
        prof_resp = self.client.post(reverse('user_profile'), {
            'first_name': 'AliceUpdated',
            'last_name': 'Style',
            'email': 'alice@example.com',
            'location': 'Bengaluru',
            'monthly_budget': '4000.00',
            'currency': 'INR',
            'style_preferences': 'minimalist, classic',
        })
        self.assertRedirects(prof_resp, reverse('user_profile'))
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'AliceUpdated')

        # AJAX theme toggle
        theme_resp = self.client.post(reverse('settings'), {'theme': 'dark'})
        self.assertEqual(theme_resp.status_code, 200)
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.theme, 'dark')

    def test_wardrobe_crud_image_upload_filter_sort_and_isolation(self):
        self.client.force_login(self.user)

        # Add item with valid image
        add_resp = self.client.post(reverse('add_clothing'), {
            'name': 'Blue Denim Shirt',
            'category': self.cat_tops.pk,
            'subcategory': self.sub_shirts.pk,
            'color': '',
            'season': 'spring',
            'occasion': 'casual',
            'condition': 'good',
            'status': 'available',
            'image': create_test_image('denim.png', (30, 90, 200)),
        })
        new_item = ClothingItem.objects.get(name='Blue Denim Shirt', user=self.user)
        self.assertRedirects(add_resp, reverse('clothing_detail', args=[new_item.pk]))
        self.assertTrue(bool(new_item.color_hex))

        # Invalid image upload rejected
        bad_file = SimpleUploadedFile('not_image.txt', b'hello world', content_type='text/plain')
        bad_resp = self.client.post(reverse('add_clothing'), {
            'name': 'Invalid Upload',
            'category': self.cat_tops.pk,
            'season': 'all',
            'occasion': 'casual',
            'condition': 'good',
            'status': 'available',
            'image': bad_file,
        })
        self.assertEqual(bad_resp.status_code, 200)
        self.assertFalse(ClothingItem.objects.filter(name='Invalid Upload').exists())

        # Search, filter, and sort by category and color
        for sort_key in ['category', 'color', '-created_at']:
            r = self.client.get(reverse('wardrobe'), {'q': 'Navy', 'sort': sort_key})
            self.assertEqual(r.status_code, 200)
            self.assertContains(r, 'Navy Chinos')
            self.assertNotContains(r, 'Bob Private Jacket')

        # Edit and mark worn
        edit_resp = self.client.post(reverse('edit_clothing', args=[new_item.pk]), {
            'name': 'Blue Denim Overshirt',
            'category': self.cat_tops.pk,
            'color': 'blue',
            'season': 'spring',
            'occasion': 'casual',
            'condition': 'excellent',
            'status': 'available',
        })
        self.assertRedirects(edit_resp, reverse('clothing_detail', args=[new_item.pk]))
        worn_resp = self.client.post(reverse('mark_worn', args=[new_item.pk]), {'occasion': 'Work'})
        self.assertRedirects(worn_resp, reverse('clothing_detail', args=[new_item.pk]))
        new_item.refresh_from_db()
        self.assertEqual(new_item.times_worn, 1)

        # User isolation: cannot access Bob's item
        self.assertEqual(self.client.get(reverse('clothing_detail', args=[self.other_item.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('delete_clothing', args=[self.other_item.pk])).status_code, 404)

        # Delete own item
        del_resp = self.client.post(reverse('delete_clothing', args=[new_item.pk]))
        self.assertRedirects(del_resp, reverse('wardrobe'))
        self.assertFalse(ClothingItem.objects.filter(pk=new_item.pk).exists())

    def test_outfits_favorites_recommendations_and_ai(self):
        self.client.force_login(self.user)

        # Create outfit
        create_resp = self.client.post(reverse('create_outfit'), {
            'name': 'Smart Casual Friday',
            'occasion': 'casual',
            'season': 'summer',
            'description': 'Clean linen & chinos',
            'items': [self.top.pk, self.bottom.pk, self.shoe.pk],
            'is_favorite': 'on',
        })
        outfit = Outfit.objects.get(name='Smart Casual Friday', user=self.user)
        self.assertRedirects(create_resp, reverse('outfit_detail', args=[outfit.pk]))
        self.assertEqual(outfit.items.count(), 3)
        self.assertGreaterEqual(outfit.compatibility_score, 70)

        # Mark outfit worn
        self.client.post(reverse('mark_outfit_worn', args=[outfit.pk]))
        outfit.refresh_from_db()
        self.assertEqual(outfit.times_worn, 1)

        # Favorites page
        self.client.get(reverse('toggle_favorite_clothing', args=[self.top.pk]))
        fav_resp = self.client.get(reverse('favorites'))
        self.assertEqual(fav_resp.status_code, 200)
        self.assertContains(fav_resp, 'Smart Casual Friday')
        self.assertContains(fav_resp, 'White Linen Shirt')

        # Smart recommendations (must not include dirty_item)
        rec_resp = self.client.get(reverse('recommendations'), {'occasion': 'casual', 'season': 'summer'})
        self.assertEqual(rec_resp.status_code, 200)
        self.assertNotContains(rec_resp, 'Dirty Gym Tee')

        # Save dynamic recommendation
        save_rec_resp = self.client.post(reverse('save_recommended_outfit'), {
            'name': 'Saved Smart Combo',
            'occasion': 'casual',
            'season': 'summer',
            'item_ids': [self.top.pk, self.bottom.pk],
        })
        self.assertEqual(save_rec_resp.status_code, 302)
        self.assertTrue(Outfit.objects.filter(name='Saved Smart Combo', user=self.user).exists())

        # AI Style Assistant page & Chat API (rule-based, no API key needed)
        ai_page = self.client.get(reverse('ai_assistant'), {
            'occasion': 'casual', 'season': 'summer', 'style': 'minimalist'
        })
        self.assertEqual(ai_page.status_code, 200)
        self.assertContains(ai_page, 'Style Look Generator')

        chat_resp = self.client.post(
            reverse('ai_chat_api'),
            data=json.dumps({'message': 'What should I wear today?'}),
            content_type='application/json'
        )
        self.assertEqual(chat_resp.status_code, 200)
        self.assertIn('response', chat_resp.json())

    def test_calendar_and_all_planning_pages(self):
        self.client.force_login(self.user)
        outfit = Outfit.objects.create(user=self.user, name='Weekend Look', occasion='casual')
        other_outfit = Outfit.objects.create(user=self.other_user, name='Bob Secret Outfit', occasion='casual')

        # Ensure other user's outfit is not in schedule_outfit form choices
        sched_get = self.client.get(reverse('schedule_outfit'))
        self.assertEqual(sched_get.status_code, 200)
        self.assertNotContains(sched_get, 'Bob Secret Outfit')

        target_date = (date.today() + timedelta(days=2)).strftime('%Y-%m-%d')
        sched_post = self.client.post(reverse('schedule_outfit'), {
            'outfit': outfit.pk,
            'date': target_date,
            'occasion': 'Brunch',
            'notes': 'Patio meetup',
        })
        self.assertRedirects(sched_post, reverse('outfit_calendar'))
        entry = OutfitCalendar.objects.get(user=self.user, occasion='Brunch')

        # Edit calendar entry & toggle worn
        self.client.post(reverse('edit_calendar_entry', args=[entry.pk]), {
            'outfit': outfit.pk,
            'date': target_date,
            'occasion': 'Updated Brunch',
        })
        entry.refresh_from_db()
        self.assertEqual(entry.occasion, 'Updated Brunch')
        self.client.post(reverse('toggle_calendar_worn', args=[entry.pk]))
        entry.refresh_from_db()
        self.assertTrue(entry.is_worn)

        cal_resp = self.client.get(reverse('outfit_calendar'))
        self.assertEqual(cal_resp.status_code, 200)
        self.assertContains(cal_resp, 'Updated Brunch')

        # Delete calendar entry
        self.client.post(reverse('delete_calendar_entry', args=[entry.pk]))
        self.assertFalse(OutfitCalendar.objects.filter(pk=entry.pk).exists())

        # Check all remaining pages render cleanly
        for url_name in [
            'laundry_manager', 'wishlist', 'add_wishlist', 'shopping_budget',
            'travel_planner', 'capsule_wardrobe', 'create_capsule',
            'sustainability', 'analytics', 'notifications', 'my_outfits',
            'user_profile', 'settings', 'export_wardrobe_csv'
        ]:
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200, f'Failed loading {url_name}')

    @override_settings(DEBUG=False, ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'])
    def test_custom_404_page(self):
        resp = self.client.get('/nonexistent-wardrobe-page-xyz/')
        self.assertEqual(resp.status_code, 404)
        self.assertContains(resp, 'Page Not Found', status_code=404)

    def test_presentation_pages_sharing_quickview_and_upgraded_engines(self):
        # About & Contact/Feedback pages
        self.assertEqual(self.client.get(reverse('about')).status_code, 200)
        self.assertEqual(self.client.get(reverse('contact')).status_code, 200)
        fb_resp = self.client.post(reverse('contact'), {
            'name': 'Demo Reviewer',
            'email': 'reviewer@example.com',
            'subject': 'Great UI',
            'message': 'Impressive fashion-tech dashboard!',
        })
        self.assertRedirects(fb_resp, reverse('contact'))
        self.assertTrue(FeedbackMessage.objects.filter(subject='Great UI').exists())

        self.client.force_login(self.user)

        # Quick-view JSON + isolation
        qv_ok = self.client.get(reverse('clothing_detail_json', args=[self.top.pk]))
        self.assertEqual(qv_ok.status_code, 200)
        self.assertEqual(qv_ok.json()['name'], 'White Linen Shirt')
        self.assertEqual(self.client.get(reverse('clothing_detail_json', args=[self.other_item.pk])).status_code, 404)

        # Outfit Studio & Public Outfit Sharing
        outfit = Outfit.objects.create(user=self.user, name='Presentation Look', occasion='business')
        OutfitItem.objects.create(outfit=outfit, clothing_item=self.top)
        OutfitItem.objects.create(outfit=outfit, clothing_item=self.bottom)
        self.client.logout()
        share_resp = self.client.get(reverse('shared_outfit', args=[outfit.share_token]))
        self.assertEqual(share_resp.status_code, 200)
        self.assertContains(share_resp, 'Presentation Look')
        self.assertContains(share_resp, 'White Linen Shirt')

        # Re-login and test advanced recommendations & all 5 AI chat prompt styles
        self.client.force_login(self.user)
        rec_adv = self.client.get(reverse('recommendations'), {
            'occasion': 'casual',
            'season': 'summer',
            'preferred_color': 'white',
            'style': 'minimalist',
            'look_type': 'casual',
        })
        self.assertEqual(rec_adv.status_code, 200)
        self.assertContains(rec_adv, 'Why This Works')

        for prompt in [
            'What should I wear for a college presentation?',
            'Suggest a casual weekend outfit.',
            'Which colors match my navy chinos?',
            'Suggest a formal outfit from my wardrobe.',
            'What clothes should I pack for winter?',
        ]:
            chat = self.client.post(
                reverse('ai_chat_api'),
                data=json.dumps({'message': prompt}),
                content_type='application/json'
            )
            self.assertEqual(chat.status_code, 200)
            self.assertTrue(len(chat.json().get('response', '')) > 20)

        # Calendar JSON events feed + Travel weather + Laundry unavailable
        OutfitCalendar.objects.create(user=self.user, outfit=outfit, date=date.today(), occasion='Demo')
        events_resp = self.client.get(reverse('calendar_events_json'))
        self.assertEqual(events_resp.status_code, 200)
        self.assertEqual(len(events_resp.json()), 1)

        travel_resp = self.client.post(reverse('travel_planner'), {
            'destination': 'Manali',
            'start_date': date.today().strftime('%Y-%m-%d'),
            'end_date': (date.today() + timedelta(days=3)).strftime('%Y-%m-%d'),
            'trip_type': 'adventure',
            'weather': 'cold',
        })
        self.assertEqual(travel_resp.status_code, 302)
        self.assertTrue(TravelPlan.objects.filter(destination='Manali', weather='cold').exists())

        self.client.post(reverse('laundry_manager'), {
            'item_id': self.top.pk,
            'action': 'mark_unavailable',
        })
        self.top.refresh_from_db()
        self.assertEqual(self.top.status, 'dry_cleaning')

    def test_image_upload_storage_serving_and_display(self):
        self.client.force_login(self.user)

        # Upload JPEG with spaces and '#' in filename
        jpeg_file = create_test_image(
            name='Summer Shirt #1 (Blue).jpg',
            color=(40, 100, 210),
            fmt='JPEG',
            content_type='image/jpeg',
        )
        add_resp = self.client.post(reverse('add_clothing'), {
            'name': 'Uploaded Blue Shirt',
            'category': self.cat_tops.pk,
            'color': 'blue',
            'season': 'summer',
            'occasion': 'casual',
            'condition': 'good',
            'status': 'available',
            'image': jpeg_file,
        })
        uploaded_item = ClothingItem.objects.get(name='Uploaded Blue Shirt', user=self.user)
        self.assertRedirects(add_resp, reverse('clothing_detail', args=[uploaded_item.pk]))

        # Stored in MEDIA_ROOT/clothing/<user_id>/ with safe filename
        self.assertTrue(bool(uploaded_item.image.name))
        self.assertNotIn('#', uploaded_item.image.name)
        self.assertNotIn(' ', uploaded_item.image.name)
        self.assertTrue(os.path.exists(uploaded_item.image.path))
        self.assertTrue(uploaded_item.image.url.startswith('/media/clothing/'))
        self.assertEqual(uploaded_item.get_image_url(), uploaded_item.image.url)

        # Verify image renders on dashboard, wardrobe, detail, outfit creator, and outfit detail
        outfit = Outfit.objects.create(user=self.user, name='Media Check Look', occasion='casual')
        OutfitItem.objects.create(outfit=outfit, clothing_item=uploaded_item)

        for view_name, args in [
            ('dashboard', []),
            ('wardrobe', []),
            ('clothing_detail', [uploaded_item.pk]),
            ('create_outfit', []),
            ('outfit_detail', [outfit.pk]),
        ]:
            page = self.client.get(reverse(view_name, args=args))
            self.assertEqual(page.status_code, 200)
            self.assertContains(page, uploaded_item.image.url)

        # Verify editing details without re-uploading keeps the existing image
        self.client.post(reverse('edit_clothing', args=[uploaded_item.pk]), {
            'name': 'Uploaded Blue Shirt Updated',
            'category': self.cat_tops.pk,
            'color': 'blue',
            'season': 'summer',
            'occasion': 'casual',
            'condition': 'excellent',
            'status': 'available',
        })
        uploaded_item.refresh_from_db()
        self.assertTrue(os.path.exists(uploaded_item.image.path))

        # Verify HTTP serving of uploaded media under DEBUG=True and DEBUG=False
        with override_settings(DEBUG=True):
            media_resp = self.client.get(uploaded_item.image.url)
            self.assertEqual(media_resp.status_code, 200)
            if hasattr(media_resp, 'close'):
                media_resp.close()

        # Verify fallback when item has no image
        self.assertEqual(self.top.get_image_url(), '/static/images/no_image.png')

    def test_ai_outfit_matcher_end_to_end(self):
        self.client.force_login(self.user)

        # 1. Multi-image upload (JPEG, PNG, WEBP) with automatic Pillow analysis
        shirt_img = create_test_image('white_formal_shirt.jpg', (245, 245, 245), fmt='JPEG', content_type='image/jpeg')
        jeans_img = create_test_image('navy_denim_jeans.png', (20, 40, 120), fmt='PNG', content_type='image/png')
        shoes_img = create_test_image('brown_leather_loafers.webp', (130, 70, 30), fmt='WEBP', content_type='image/webp')

        up_resp = self.client.post(reverse('matcher_upload_images'), {
            'images': [shirt_img, jeans_img, shoes_img],
            'occasion': 'business',
            'style_tag': 'smart_casual',
        })
        self.assertRedirects(up_resp, reverse('ai_outfit_matcher'))

        shirt = ClothingItem.objects.get(name='White Formal Shirt', user=self.user)
        jeans = ClothingItem.objects.get(name='Navy Denim Jeans', user=self.user)
        shoes = ClothingItem.objects.get(name='Brown Leather Loafers', user=self.user)
        self.assertTrue(shirt.ai_analyzed)
        self.assertTrue(os.path.exists(shirt.image.path))
        self.assertTrue(os.path.exists(jeans.image.path))
        self.assertTrue(os.path.exists(shoes.image.path))

        # 2. Manual classification edit
        edit_resp = self.client.post(reverse('matcher_edit_classification', args=[shirt.pk]), {
            'name': 'White Formal Shirt',
            'category': self.cat_tops.pk,
            'color': 'white',
            'secondary_color': '',
            'pattern': 'solid',
            'style_tag': 'formal',
            'season': 'all',
            'occasion': 'business',
            'status': 'available',
        })
        self.assertRedirects(edit_resp, reverse('ai_outfit_matcher'))
        shirt.refresh_from_db()
        self.assertEqual(shirt.style_tag, 'formal')

        # 3. Smart Outfit Matching page (anchor on uploaded shirt, exclude dirty/other-user items)
        matcher_resp = self.client.get(reverse('ai_outfit_matcher'), {
            'top': shirt.pk,
            'occasion': 'business',
            'style': 'formal',
        })
        self.assertEqual(matcher_resp.status_code, 200)
        self.assertContains(matcher_resp, shirt.image.url)
        self.assertContains(matcher_resp, 'Why These Items Match')
        self.assertNotContains(matcher_resp, 'Bob Private Jacket')
        best_items = matcher_resp.context['best_match']['items']
        self.assertNotIn(self.dirty_item, best_items)
        self.assertNotIn(self.other_item, best_items)
        for alt in matcher_resp.context['alternatives']:
            self.assertNotIn(self.dirty_item, alt['items'])
            self.assertNotIn(self.other_item, alt['items'])
        for bucket_items in matcher_resp.context['buckets'].values():
            self.assertNotIn(self.dirty_item, bucket_items)

        # 4. Visual Outfit Builder live score API
        score_resp = self.client.post(
            reverse('matcher_score_api'),
            data=json.dumps({'item_ids': [shirt.pk, jeans.pk, shoes.pk], 'occasion': 'business', 'style': 'smart_casual'}),
            content_type='application/json'
        )
        self.assertEqual(score_resp.status_code, 200)
        score_json = score_resp.json()
        self.assertGreaterEqual(score_json['score'], 70)
        self.assertIn('breakdown', score_json)
        self.assertEqual(len(score_json['explanations']), 4)

        # 5. Save & Favorite matched outfit
        save_resp = self.client.post(reverse('matcher_save_outfit'), {
            'name': 'AI Presentation Combo',
            'occasion': 'business',
            'style': 'smart_casual',
            'action': 'favorite',
            'item_ids': [shirt.pk, jeans.pk, shoes.pk],
        })
        saved_outfit = Outfit.objects.get(name='AI Presentation Combo', user=self.user)
        self.assertRedirects(save_resp, reverse('outfit_detail', args=[saved_outfit.pk]))
        self.assertTrue(saved_outfit.is_favorite)
        self.assertEqual(saved_outfit.items.count(), 3)
