import unittest

from PIL import Image, ImageChops, ImageDraw

from sylpf_gui import _criar_frames_avatar


class AvatarAnimationTests(unittest.TestCase):
    def test_animation_frames_keep_size_and_change_pose(self):
        imagem = Image.new("RGB", (120, 180), (230, 230, 230))
        ImageDraw.Draw(imagem).rectangle((35, 20, 85, 165), fill=(40, 120, 220))

        frames = _criar_frames_avatar(imagem, quantidade=24)

        self.assertEqual(len(frames), 24)
        self.assertTrue(all(frame.size == imagem.size for frame in frames))
        self.assertIsNotNone(ImageChops.difference(frames[0], frames[12]).getbbox())

    def test_animation_requires_positive_frame_count(self):
        imagem = Image.new("RGB", (20, 20))
        with self.assertRaisesRegex(ValueError, "positiva"):
            _criar_frames_avatar(imagem, quantidade=0)

if __name__ == "__main__":
    unittest.main()
