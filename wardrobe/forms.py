from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.core.exceptions import ValidationError
from django.conf import settings
from PIL import Image
from .models import (
    UserProfile, ClothingItem, Outfit, OutfitCalendar,
    Wishlist, ShoppingBudget, TravelPlan, PackingItem,
    LaundryRecord, CapsuleWardrobe, Category, Subcategory, FeedbackMessage
)
import os


def validate_uploaded_image(image):
    """Validate uploaded image size, content type, and Pillow readability."""
    if not image:
        return image
    if hasattr(image, 'size'):
        max_size = getattr(settings, 'MAX_UPLOAD_SIZE', 10 * 1024 * 1024)
        if image.size > max_size:
            raise ValidationError(f'Image size must not exceed {max_size // (1024 * 1024)}MB.')
    allowed_types = getattr(settings, 'ALLOWED_IMAGE_TYPES', [
        'image/jpeg', 'image/jpg', 'image/pjpeg', 'image/png', 'image/x-png',
        'image/webp', 'image/gif', 'image/bmp', 'image/avif'
    ])
    content_type = getattr(image, 'content_type', '') or ''
    if content_type and content_type != 'application/octet-stream' and content_type not in allowed_types:
        raise ValidationError('Only JPEG, PNG, WebP, GIF, BMP, and AVIF images are allowed.')
    try:
        image.seek(0)
        with Image.open(image) as img:
            img.verify()
        image.seek(0)
    except Exception:
        raise ValidationError('Please upload a valid image file.')
    return image


class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(required=True, widget=forms.EmailInput(attrs={
        'class': 'form-control',
        'placeholder': 'Enter your email'
    }))
    first_name = forms.CharField(max_length=50, required=True, widget=forms.TextInput(attrs={
        'class': 'form-control',
        'placeholder': 'First name'
    }))
    last_name = forms.CharField(max_length=50, required=False, widget=forms.TextInput(attrs={
        'class': 'form-control',
        'placeholder': 'Last name'
    }))

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'username', 'email', 'password1', 'password2']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Choose a username'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['password1'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Create password'})
        self.fields['password2'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Confirm password'})

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise ValidationError('This email is already registered.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.first_name = self.cleaned_data.get('first_name', '')
        user.last_name = self.cleaned_data.get('last_name', '')
        if commit:
            user.save()
        return user


class CustomLoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Username or email',
            'id': 'id_login_username'
        })
        self.fields['password'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Password',
            'id': 'id_login_password'
        })

    def clean(self):
        username = self.cleaned_data.get('username', '').strip()
        if '@' in username:
            matched_user = User.objects.filter(email__iexact=username).first()
            if matched_user:
                self.cleaned_data['username'] = matched_user.username
        return super().clean()


class UserProfileForm(forms.ModelForm):
    first_name = forms.CharField(max_length=50, required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    last_name = forms.CharField(max_length=50, required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    email = forms.EmailField(required=False, widget=forms.EmailInput(attrs={'class': 'form-control'}))

    class Meta:
        model = UserProfile
        fields = ['profile_picture', 'bio', 'gender', 'date_of_birth', 'location', 'phone',
                  'style_preferences', 'monthly_budget', 'currency']
        widgets = {
            'bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'gender': forms.Select(attrs={'class': 'form-select'}),
            'date_of_birth': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'location': forms.TextInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'style_preferences': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., casual, bohemian, minimalist'}),
            'monthly_budget': forms.NumberInput(attrs={'class': 'form-control'}),
            'currency': forms.TextInput(attrs={'class': 'form-control'}),
            'profile_picture': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip()
        if email and self.user:
            if User.objects.filter(email__iexact=email).exclude(pk=self.user.pk).exists():
                raise ValidationError('This email is already in use by another account.')
        return email

    def clean_profile_picture(self):
        picture = self.cleaned_data.get('profile_picture')
        if picture and hasattr(picture, 'file'):
            return validate_uploaded_image(picture)
        return picture


class ClothingItemForm(forms.ModelForm):
    class Meta:
        model = ClothingItem
        exclude = ['user', 'times_worn', 'last_worn', 'is_favorite', 'color_hex',
                   'for_donation', 'donation_date', 'ai_analyzed', 'ai_analysis_notes',
                   'created_at', 'updated_at']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Blue Denim Jacket'}),
            'category': forms.Select(attrs={'class': 'form-select', 'id': 'id_category'}),
            'subcategory': forms.Select(attrs={'class': 'form-select', 'id': 'id_subcategory'}),
            'image': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*', 'id': 'id_image_upload'}),
            'color': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Navy Blue'}),
            'secondary_color': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., White'}),
            'pattern': forms.Select(attrs={'class': 'form-select'}),
            'style_tag': forms.Select(attrs={'class': 'form-select'}),
            'brand': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Zara, H&M'}),
            'size': forms.Select(attrs={'class': 'form-select'}),
            'custom_size': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Custom size'}),
            'purchase_price': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '0.00', 'step': '0.01'}),
            'purchase_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'season': forms.Select(attrs={'class': 'form-select'}),
            'occasion': forms.Select(attrs={'class': 'form-select'}),
            'material': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Cotton, Polyester'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'washing_instructions': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'condition': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'tags': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., summer, office, trendy'}),
        }

    def clean_image(self):
        image = self.cleaned_data.get('image')
        if image and hasattr(image, 'file'):
            return validate_uploaded_image(image)
        return image


class OutfitForm(forms.ModelForm):
    class Meta:
        model = Outfit
        exclude = ['user', 'items', 'compatibility_score', 'times_worn', 'last_worn', 'created_at', 'updated_at']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Monday Office Look'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'occasion': forms.Select(attrs={'class': 'form-select'}),
            'season': forms.Select(attrs={'class': 'form-select'}),
            'cover_image': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'is_favorite': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'rating': forms.Select(attrs={'class': 'form-select'}),
            'tags': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., work, comfy'}),
        }

    def clean_cover_image(self):
        cover_image = self.cleaned_data.get('cover_image')
        if cover_image and hasattr(cover_image, 'file'):
            return validate_uploaded_image(cover_image)
        return cover_image


class OutfitCalendarForm(forms.ModelForm):
    class Meta:
        model = OutfitCalendar
        exclude = ['user', 'is_worn', 'created_at']
        widgets = {
            'outfit': forms.Select(attrs={'class': 'form-select'}),
            'date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'occasion': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Office, Party'}),
            'is_special_occasion': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'reminder': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields['outfit'].queryset = Outfit.objects.filter(user=user)


class WishlistForm(forms.ModelForm):
    class Meta:
        model = Wishlist
        exclude = ['user', 'is_purchased', 'purchased_date', 'added_at']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Item name'}),
            'brand': forms.TextInput(attrs={'class': 'form-control'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'estimated_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'actual_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'image_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://...'}),
            'product_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'Product link'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'priority': forms.Select(attrs={'class': 'form-select'}),
        }


class ShoppingBudgetForm(forms.ModelForm):
    class Meta:
        model = ShoppingBudget
        exclude = ['user', 'spent_amount', 'created_at', 'updated_at']
        widgets = {
            'month': forms.Select(
                choices=[(i, f'{i:02d} - ' + ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][i-1]) for i in range(1, 13)],
                attrs={'class': 'form-select'}
            ),
            'year': forms.NumberInput(attrs={'class': 'form-control'}),
            'budget_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }


class TravelPlanForm(forms.ModelForm):
    class Meta:
        model = TravelPlan
        exclude = ['user', 'is_active', 'created_at']
        widgets = {
            'destination': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Paris, France'}),
            'start_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'end_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'trip_type': forms.Select(attrs={'class': 'form-select'}),
            'weather': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class PackingItemForm(forms.ModelForm):
    class Meta:
        model = PackingItem
        exclude = ['travel_plan', 'added_at']
        widgets = {
            'clothing_item': forms.Select(attrs={'class': 'form-select'}),
            'item_name': forms.TextInput(attrs={'class': 'form-control'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
            'is_packed': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_essential': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'notes': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields['clothing_item'].queryset = ClothingItem.objects.filter(user=user)


class LaundryRecordForm(forms.ModelForm):
    class Meta:
        model = LaundryRecord
        exclude = ['user', 'added_date', 'cleaned_date']
        widgets = {
            'clothing_item': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields['clothing_item'].queryset = ClothingItem.objects.filter(user=user)


class CapsuleWardrobeForm(forms.ModelForm):
    class Meta:
        model = CapsuleWardrobe
        exclude = ['user', 'created_at', 'updated_at']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Summer Essentials'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'occasion': forms.Select(attrs={'class': 'form-select'}),
        }


class RecommendationFilterForm(forms.Form):
    OCCASION_CHOICES = [('', 'Any Occasion')] + list(ClothingItem.OCCASION_CHOICES)
    SEASON_CHOICES = [('', 'Current / Any Season')] + list(ClothingItem.SEASON_CHOICES)
    STYLE_CHOICES = [
        ('', 'Any Style'),
        ('classic', 'Classic & Timeless'),
        ('casual_chic', 'Casual Chic'),
        ('minimalist', 'Minimalist Neutral'),
        ('streetwear', 'Modern Streetwear'),
        ('formal', 'Sharp & Formal'),
        ('bohemian', 'Relaxed Bohemian'),
        ('sporty', 'Athleisure & Sporty'),
    ]
    LOOK_CHOICES = [
        ('', 'Any Look (Formal or Casual)'),
        ('casual', 'Casual Look'),
        ('smart_casual', 'Smart Casual Look'),
        ('formal', 'Formal / Business Look'),
    ]

    occasion = forms.ChoiceField(choices=OCCASION_CHOICES, required=False, widget=forms.Select(attrs={'class': 'form-select'}))
    season = forms.ChoiceField(choices=SEASON_CHOICES, required=False, widget=forms.Select(attrs={'class': 'form-select'}))
    preferred_color = forms.CharField(max_length=50, required=False, widget=forms.TextInput(attrs={
        'class': 'form-control',
        'placeholder': 'Preferred color (e.g., navy, black, white)'
    }))
    style = forms.ChoiceField(choices=STYLE_CHOICES, required=False, widget=forms.Select(attrs={'class': 'form-select'}))
    look_type = forms.ChoiceField(choices=LOOK_CHOICES, required=False, widget=forms.Select(attrs={'class': 'form-select'}))
    city = forms.CharField(max_length=100, required=False, widget=forms.TextInput(attrs={
        'class': 'form-control',
        'placeholder': 'City for weather (e.g., Mumbai)'
    }))


class OutfitMatcherClassificationForm(forms.ModelForm):
    class Meta:
        model = ClothingItem
        fields = ['name', 'category', 'subcategory', 'color', 'secondary_color',
                  'pattern', 'style_tag', 'season', 'occasion', 'status']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'subcategory': forms.Select(attrs={'class': 'form-select'}),
            'color': forms.TextInput(attrs={'class': 'form-control'}),
            'secondary_color': forms.TextInput(attrs={'class': 'form-control'}),
            'pattern': forms.Select(attrs={'class': 'form-select'}),
            'style_tag': forms.Select(attrs={'class': 'form-select'}),
            'season': forms.Select(attrs={'class': 'form-select'}),
            'occasion': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }


class FeedbackForm(forms.ModelForm):
    class Meta:
        model = FeedbackMessage
        fields = ['name', 'email', 'subject', 'message']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Your full name'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'you@example.com'}),
            'subject': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Topic or feedback subject'}),
            'message': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Share your feedback or question...'}),
        }


class AIStyleSuggestionForm(forms.Form):
    STYLE_CHOICES = [
        ('classic', 'Classic & Timeless'),
        ('casual_chic', 'Casual Chic'),
        ('minimalist', 'Minimalist Neutral'),
        ('streetwear', 'Modern Streetwear'),
        ('formal', 'Sharp & Formal'),
        ('bohemian', 'Relaxed Bohemian'),
        ('sporty', 'Athleisure & Sporty'),
    ]
    occasion = forms.ChoiceField(
        choices=ClothingItem.OCCASION_CHOICES,
        initial='casual',
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    season = forms.ChoiceField(
        choices=ClothingItem.SEASON_CHOICES,
        initial='all',
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    style = forms.ChoiceField(
        choices=STYLE_CHOICES,
        initial='casual_chic',
        widget=forms.Select(attrs={'class': 'form-select'})
    )


class AIChatForm(forms.Form):
    message = forms.CharField(
        max_length=500,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ask me anything about fashion...',
            'autocomplete': 'off',
            'id': 'ai_chat_input'
        })
    )


class SettingsForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ['theme', 'monthly_budget', 'currency']
        widgets = {
            'theme': forms.Select(attrs={'class': 'form-select'}),
            'monthly_budget': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'currency': forms.TextInput(attrs={'class': 'form-control', 'maxlength': '5'}),
        }
