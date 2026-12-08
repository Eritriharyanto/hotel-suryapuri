import io
import os

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.accounts.models import Role
from apps.accounts.tests.base import make_user
from apps.operations.models import AuditLog
from apps.rooms.models import RoomImage
from apps.reservations.tests.base import ResvTestCase

from ..models import GalleryImage


def png(size=(800, 600), fmt="PNG", name="foto.png", ctype="image/png"):
    buf = io.BytesIO()
    Image.new("RGB", size, (200, 120, 40)).save(buf, format=fmt)
    return SimpleUploadedFile(name, buf.getvalue(), content_type=ctype)


class GalleryTests(ResvTestCase):
    def setUp(self):
        super().setUp()
        self.admin = make_user("adm@example.com", role=Role.ADMIN)
        self.recep = make_user("rc@example.com", role=Role.RECEPTIONIST)

    def as_(self, user):
        self.client.cookies.clear()
        self.login(user.email)

    def up(self, f, **extra):
        return self.client.post("/api/admin/gallery/", {"image": f, "caption": "Lobby", **extra}, format="multipart")

    def test_only_admin_can_upload(self):
        self.assertEqual(self.up(png()).status_code, 401)
        for u in (self.user, self.recep):
            self.as_(u)
            self.assertEqual(self.up(png()).status_code, 403)
        self.assertFalse(GalleryImage.objects.exists())

    def test_upload_is_reencoded_to_webp_and_stored(self):
        self.as_(self.admin)
        resp = self.up(png(size=(3000, 2000)))
        self.assertEqual(resp.status_code, 201, resp.content)
        g = GalleryImage.objects.get()
        self.assertTrue(g.storage_key.startswith("gallery/") and g.storage_key.endswith(".webp"))
        self.assertTrue(g.image_url.startswith("http://media.test/gallery/"))
        path = os.path.join(settings.MEDIA_ROOT, g.storage_key)
        with Image.open(path) as im:
            self.assertEqual(im.format, "WEBP")
            self.assertLessEqual(max(im.size), 2400)
        self.assertTrue(AuditLog.objects.filter(action="gallery_image.upload").exists())

    def test_rejects_non_image_disguised_as_png(self):
        self.as_(self.admin)
        fake = SimpleUploadedFile("x.png", b"<?php echo 1; ?>" * 100, content_type="image/png")
        resp = self.up(fake)
        self.assertEqual(resp.status_code, 400)
        self.assertIn("image", resp.json()["details"])

    def test_rejects_svg_gif_and_too_small(self):
        self.as_(self.admin)
        svg = SimpleUploadedFile("a.svg", b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>", content_type="image/svg+xml")
        self.assertEqual(self.up(svg).status_code, 400)
        self.assertEqual(self.up(png(fmt="GIF", name="a.gif", ctype="image/gif")).status_code, 400)
        self.assertEqual(self.up(png(size=(100, 100))).status_code, 400)
        self.assertFalse(GalleryImage.objects.exists())

    def test_rejects_oversize(self):
        self.as_(self.admin)
        with self.settings(IMAGE_MAX_UPLOAD_BYTES=1000):
            self.assertEqual(self.up(png()).status_code, 400)

    def test_missing_file_rejected(self):
        self.as_(self.admin)
        self.assertEqual(self.client.post("/api/admin/gallery/", {"caption": "x"}, format="multipart").status_code, 400)

    def test_public_list_only_active_and_ordered(self):
        self.as_(self.admin)
        a = self.up(png(), sort_order=2).json()["id"]
        b = self.up(png(), sort_order=1).json()["id"]
        c = self.up(png(), sort_order=3).json()["id"]
        self.assertEqual(self.client.patch(f"/api/admin/gallery/{c}/", {"is_active": False}, format="json").status_code, 200)
        self.client.cookies.clear()
        resp = self.client.get("/api/gallery/")
        data = resp.json()
        self.assertEqual([x["id"] for x in data], [b, a])
        self.assertNotIn("storage_key", data[0])

    def test_delete_removes_row_and_file(self):
        self.as_(self.admin)
        gid = self.up(png()).json()["id"]
        g = GalleryImage.objects.get(pk=gid)
        path = os.path.join(settings.MEDIA_ROOT, g.storage_key)
        self.assertTrue(os.path.exists(path))
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.delete(f"/api/admin/gallery/{gid}/").status_code, 204)
        self.assertFalse(os.path.exists(path))
        self.assertFalse(GalleryImage.objects.exists())

    def test_room_image_upload_limit_and_exposure(self):
        self.as_(self.admin)
        resp = self.client.post("/api/admin/room-images/", {"room_type": self.std.pk, "image": png(), "alt_text": "Kamar"}, format="multipart")
        self.assertEqual(resp.status_code, 201, resp.content)
        pub = self.client.get(f"/api/rooms/{self.std.pk}/").json()
        self.assertEqual(len(pub["images"]), 1)
        adm = self.client.get(f"/api/admin/room-types/{self.std.pk}/").json()
        self.assertEqual(len(adm["images"]), 1)
        for _ in range(9):
            RoomImage.objects.create(room_type=self.std, image_url="http://x/y.webp", storage_key="k")
        again = self.client.post("/api/admin/room-images/", {"room_type": self.std.pk, "image": png()}, format="multipart")
        self.assertEqual(again.status_code, 400)

    def test_storage_rejects_path_traversal(self):
        from ..services.storage import LocalImageStorage, StorageError
        with self.assertRaises(StorageError):
            LocalImageStorage().save("../evil.webp", b"x", "image/webp")
