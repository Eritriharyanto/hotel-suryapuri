"""Isi galeri landing dengan gambar CONTOH (gradien) untuk development. Ganti dengan foto asli lewat /admin/gallery."""
import io
import random

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageDraw, ImageFilter

from apps.gallery.models import GalleryImage
from apps.gallery.services.images import store_image

SCENES = [
    ("Fajar di atas atap hotel", [(17, 26, 66), (90, 63, 122), (224, 122, 58), (240, 176, 58)]),
    ("Lobi sore hari", [(27, 37, 89), (60, 70, 130), (201, 138, 18), (250, 220, 150)]),
    ("Kolam saat senja", [(14, 60, 90), (30, 120, 150), (240, 176, 58), (255, 236, 190)]),
    ("Koridor lantai dua", [(40, 30, 60), (110, 70, 90), (210, 120, 70), (245, 190, 120)]),
    ("Sarapan di teras", [(30, 80, 70), (90, 140, 110), (240, 200, 90), (255, 240, 200)]),
]


def scene(colors, seed):
    rnd = random.Random(seed)
    w, h = 1920, 1080
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / (h - 1)
        seg = min(int(t * (len(colors) - 1)), len(colors) - 2)
        f = t * (len(colors) - 1) - seg
        c = tuple(int(colors[seg][i] * (1 - f) + colors[seg + 1][i] * f) for i in range(3))
        d.line([(0, y), (w, y)], fill=c)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    cx, cy, r = rnd.randint(500, 1400), int(h * 0.62), rnd.randint(110, 170)
    ld.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 236, 180, 235))
    for i in range(7):
        bw = rnd.randint(120, 260)
        x = i * (w // 6) - 60
        bh = rnd.randint(160, 420)
        ld.rectangle([x, h - bh, x + bw, h], fill=(12, 18, 48, 235))
    layer = layer.filter(ImageFilter.GaussianBlur(1.2))
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


class Command(BaseCommand):
    help = "Dev saja: membuat 5 gambar contoh untuk carousel landing."

    def handle(self, *args, **opts):
        if not settings.DEBUG:
            raise CommandError("Hanya untuk development (DEBUG=True).")
        if GalleryImage.objects.exists():
            self.stdout.write("Galeri sudah berisi; tidak ada yang diubah.")
            return
        for i, (title, colors) in enumerate(SCENES):
            buf = io.BytesIO()
            scene(colors, i).save(buf, format="JPEG", quality=90)
            up = SimpleUploadedFile(f"s{i}.jpg", buf.getvalue(), content_type="image/jpeg")
            url, key = store_image(up, "gallery")
            GalleryImage.objects.create(
                title=title, caption=f"{title} (gambar contoh)", alt_text=f"Ilustrasi contoh: {title}",
                image_url=url, storage_key=key, sort_order=i,
            )
        self.stdout.write(f"{len(SCENES)} gambar contoh dibuat. Ganti dengan foto asli di /admin/gallery.")
