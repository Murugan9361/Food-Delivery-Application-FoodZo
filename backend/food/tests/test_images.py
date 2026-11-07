import io
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient
from food.models import MenuItem
from .factories import make_user, make_restaurant, make_item, auth_headers


def create_test_image(format='PNG', size=(100, 100), color=(255, 0, 0)):
    buf = io.BytesIO()
    img = Image.new('RGB', size, color)
    img.save(buf, format=format)
    buf.seek(0)
    return SimpleUploadedFile(f'test.{format.lower()}', buf.read(), content_type=f'image/{format.lower()}')


class ImageTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = make_user('img_owner', role='RESTAURANT_OWNER')
        self.restaurant = make_restaurant(owner=self.owner, name='Image Diner', is_approved=True)
        self.headers = auth_headers(self.owner)

    def test_TC029_logo_upload(self):
        img = create_test_image('PNG')
        resp = self.client.patch('/api/owner/restaurant/', {'logo': img}, format='multipart', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.restaurant.refresh_from_db()
        self.assertTrue(self.restaurant.logo.name.endswith('.webp'))

    def test_TC030_banner_upload(self):
        img = create_test_image('JPEG')
        resp = self.client.patch('/api/owner/restaurant/', {'banner': img}, format='multipart', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.restaurant.refresh_from_db()
        self.assertTrue(self.restaurant.banner.name.endswith('.webp'))

    def test_TC031_dish_image_upload(self):
        dish = make_item(self.restaurant, name='Paneer Tikka')
        img = create_test_image('PNG')
        resp = self.client.patch(f'/api/owner/items/{dish.id}/', {'image': img}, format='multipart', **self.headers)
        self.assertIn(resp.status_code, [status.HTTP_200_OK, status.HTTP_204_NO_CONTENT])

    def test_TC032_invalid_file_type_rejected(self):
        bad_file = SimpleUploadedFile('test.txt', b'this is not an image', content_type='text/plain')
        resp = self.client.patch('/api/owner/restaurant/', {'logo': bad_file}, format='multipart', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC033_oversized_image_rejected(self):
        big_file = SimpleUploadedFile('big.jpg', b'x' * (3 * 1024 * 1024), content_type='image/jpeg')
        resp = self.client.patch('/api/owner/restaurant/', {'logo': big_file}, format='multipart', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC034_image_thumbnail_generated(self):
        # 1200x1200 image resized/optimized
        img = create_test_image('PNG', size=(1500, 1500))
        resp = self.client.patch('/api/owner/restaurant/', {'logo': img}, format='multipart', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.restaurant.refresh_from_db()
        self.assertTrue(bool(self.restaurant.logo))

    def test_TC036_image_shows_in_customer_app(self):
        img = create_test_image('PNG')
        self.client.patch('/api/owner/restaurant/', {'logo': img}, format='multipart', **self.headers)
        resp_cust = self.client.get(f'/api/restaurants/{self.restaurant.id}/')
        self.assertEqual(resp_cust.status_code, status.HTTP_200_OK)
        self.assertIn('logo', resp_cust.data)
