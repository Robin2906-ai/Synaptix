import unittest
from article_images import safe_image_url, image_from_html, image_from_entry, publisher_for

ARS = 'https://arstechnica.com/science/story/'
IMG = 'https://cdn.arstechnica.net/wp-content/uploads/2026/12/story.jpg'

class ImageTests(unittest.TestCase):
    def test_metadata_preferred(self):
        self.assertEqual(image_from_html(f'<img src="https://cdn.arstechnica.net/other.jpg"><meta property="og:image" content="{IMG}">', ARS), IMG)
    def test_no_untrusted_or_private_host(self):
        for value in ('http://cdn.arstechnica.net/image.jpg','https://127.0.0.1/image.jpg','https://cdn.arstechnica.net.evil.example/a.jpg','https://cdn.arstechnica.net:81/a.jpg','https://cdn.arstechnica.net/pixel.gif','https://cdn.arstechnica.net/avatar.svg'):
            self.assertIsNone(safe_image_url(value, ARS))
        self.assertIsNone(publisher_for('https://arstechnica.com.evil.example/a'))
    def test_rss_content(self):
        self.assertEqual(image_from_entry({'media_content':[{'url':IMG, 'medium':'image'}]}, ARS), IMG)
        self.assertIsNone(image_from_entry({'media_content':[{'url':IMG,'type':'video/mp4'}]}, ARS))
    def test_small_tracking_images(self):
        self.assertIsNone(image_from_html(f'<img width="1" height="1" src="{IMG}">', ARS))
    def test_metadata_only_does_not_guess_inline_image(self):
        self.assertIsNone(image_from_html(f'<img src="{IMG}">', ARS, metadata_only=True))
    def test_unknown_article_publisher_no_remote_preview(self):
        self.assertIsNone(safe_image_url(IMG,'https://unrelated.example/article'))
    def test_relative_image(self):
        self.assertEqual(safe_image_url('/image.jpg', ARS),'https://arstechnica.com/image.jpg')
