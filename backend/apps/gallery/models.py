from django.db import models


class GalleryImage(models.Model):
    """Foto/footage hotel untuk landing page (carousel). Berkas ada di storage, bukan di database."""

    title = models.CharField(max_length=120, blank=True)
    caption = models.CharField(max_length=240, blank=True)
    alt_text = models.CharField(max_length=200, blank=True)
    image_url = models.URLField(max_length=500)
    storage_key = models.CharField(max_length=255)
    sort_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "gallery_images"
        ordering = ["sort_order", "id"]
