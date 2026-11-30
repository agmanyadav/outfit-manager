"""
Color detection utility using Pillow.
Analyzes clothing images to detect dominant colors.
"""
from PIL import Image, ImageOps
import colorsys
import io
import os


def optimize_image_file(image_path, max_size=(1200, 1200), quality=85):
    """Resize and compress uploaded garment/outfit images in place to improve page performance."""
    if not image_path or not os.path.exists(image_path):
        return
    try:
        with Image.open(image_path) as img:
            img = ImageOps.exif_transpose(img)
            ext = os.path.splitext(image_path)[1].lower()
            img.thumbnail(max_size, Image.Resampling.LANCZOS)
            if ext in ['.jpg', '.jpeg']:
                if img.mode in ('RGBA', 'P'):
                    img = img.convert('RGB')
                img.save(image_path, format='JPEG', quality=quality, optimize=True)
            elif ext == '.webp':
                img.save(image_path, format='WEBP', quality=quality, optimize=True)
            elif ext == '.png':
                img.save(image_path, format='PNG', optimize=True)
    except Exception:
        pass


COLOR_NAMES = {
    'red': (220, 50, 50),
    'dark red': (139, 0, 0),
    'pink': (255, 182, 193),
    'hot pink': (255, 105, 180),
    'orange': (255, 140, 0),
    'yellow': (255, 215, 0),
    'gold': (218, 165, 32),
    'green': (34, 139, 34),
    'dark green': (0, 100, 0),
    'olive': (107, 142, 35),
    'teal': (0, 128, 128),
    'cyan': (0, 188, 212),
    'blue': (30, 100, 200),
    'navy': (0, 0, 128),
    'sky blue': (135, 206, 235),
    'purple': (128, 0, 128),
    'lavender': (230, 190, 255),
    'violet': (138, 43, 226),
    'brown': (139, 69, 19),
    'tan': (210, 180, 140),
    'beige': (245, 245, 220),
    'cream': (255, 253, 208),
    'white': (255, 255, 255),
    'light gray': (211, 211, 211),
    'gray': (128, 128, 128),
    'dark gray': (64, 64, 64),
    'black': (20, 20, 20),
    'maroon': (128, 0, 0),
    'coral': (255, 127, 80),
    'salmon': (250, 128, 114),
    'khaki': (189, 183, 107),
}

COMPLEMENTARY_COLORS = {
    'red': ['white', 'black', 'gray', 'navy', 'beige'],
    'dark red': ['white', 'cream', 'black', 'gold'],
    'pink': ['white', 'gray', 'black', 'navy', 'beige'],
    'orange': ['navy', 'white', 'black', 'teal'],
    'yellow': ['navy', 'white', 'black', 'gray', 'purple'],
    'green': ['white', 'black', 'khaki', 'brown', 'beige'],
    'dark green': ['white', 'cream', 'gold', 'beige'],
    'olive': ['white', 'black', 'brown', 'khaki'],
    'teal': ['white', 'black', 'orange', 'gold', 'coral'],
    'blue': ['white', 'gray', 'khaki', 'orange', 'brown'],
    'navy': ['white', 'cream', 'gold', 'red', 'khaki'],
    'purple': ['white', 'black', 'gold', 'yellow', 'green'],
    'brown': ['white', 'cream', 'beige', 'olive', 'teal'],
    'beige': ['brown', 'olive', 'navy', 'white', 'teal'],
    'white': ['navy', 'black', 'red', 'blue', 'green'],
    'gray': ['red', 'navy', 'white', 'black', 'pink'],
    'black': ['white', 'red', 'gold', 'pink', 'blue'],
}


def color_distance(c1, c2):
    return sum((a - b) ** 2 for a, b in zip(c1, c2)) ** 0.5


def rgb_to_hex(r, g, b):
    return '#{:02x}{:02x}{:02x}'.format(r, g, b)


def get_color_name(r, g, b):
    min_distance = float('inf')
    closest = 'unknown'
    for name, rgb in COLOR_NAMES.items():
        d = color_distance((r, g, b), rgb)
        if d < min_distance:
            min_distance = d
            closest = name
    return closest


def detect_dominant_colors(image_path, num_colors=3):
    """
    Detect dominant colors in an image.
    Returns list of (color_name, hex_code, percentage) tuples.
    """
    try:
        img = Image.open(image_path).convert('RGB')
        # Resize for faster processing
        img = img.resize((150, 150))

        # Get pixels
        pixels = list(img.getdata())

        # Simple k-means-like clustering using quantization
        img_quantized = img.quantize(colors=num_colors * 3)
        img_rgb = img_quantized.convert('RGB')

        # Count pixel frequencies using a simplified approach
        from collections import Counter
        # Cluster pixels by rounding to nearest 32
        rounded_pixels = [(r // 32 * 32, g // 32 * 32, b // 32 * 32) for r, g, b in pixels]
        # Filter out very light/white colors (background)
        filtered = [p for p in rounded_pixels if not (p[0] > 220 and p[1] > 220 and p[2] > 220)]
        if not filtered:
            filtered = rounded_pixels

        counter = Counter(filtered)
        total = len(filtered)
        top_colors = counter.most_common(num_colors)

        result = []
        for rgb, count in top_colors:
            r, g, b = rgb
            color_name = get_color_name(r, g, b)
            hex_code = rgb_to_hex(r, g, b)
            percentage = round((count / total) * 100, 1)
            result.append({
                'name': color_name,
                'hex': hex_code,
                'percentage': percentage,
            })
        return result
    except Exception as e:
        return [{'name': 'unknown', 'hex': '#808080', 'percentage': 100}]


def get_complementary_colors(color_name):
    """Get colors that complement the given color."""
    color_name = color_name.lower()
    for key in COMPLEMENTARY_COLORS:
        if key in color_name or color_name in key:
            return COMPLEMENTARY_COLORS[key]
    return ['white', 'black', 'gray']


def calculate_color_compatibility(color1, color2):
    """
    Calculate color compatibility score between two colors (0-100).
    """
    color1 = color1.lower()
    color2 = color2.lower()

    # Check complementary
    for key, complements in COMPLEMENTARY_COLORS.items():
        if key in color1 or color1 in key:
            if any(c in color2 or color2 in c for c in complements):
                return 90

    # Neutral colors go with everything
    neutrals = ['white', 'black', 'gray', 'beige', 'cream', 'navy']
    if any(n in color1 or color1 in n for n in neutrals):
        return 80
    if any(n in color2 or color2 in n for n in neutrals):
        return 80

    # Same color family
    if color1 == color2:
        return 70

    return 50
