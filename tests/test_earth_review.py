import io
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from modules.change_detection.scenes import photo_location, water_change
from modules.change_detection.buildings import score


def tile():
    return (None, np.full((20, 20, 5), .2), np.full((20, 20), 5), np.ones((20, 20), bool))


def river(scene, area):
    scene[1][area] = [.04, .12, .08, .03, .015]
    scene[2][area] = 6


class ReviewTests(unittest.TestCase):
    def test_dark_soil(self):
        a, b = tile(), tile()
        b[1][:] = .02
        self.assertFalse(water_change(a, b).any())

    def test_small_puddle(self):
        a, b = tile(), tile()
        river(b, np.s_[1:3, 1:3])
        self.assertFalse(water_change(a, b).any())

    def test_river_margin_and_new_water(self):
        a, b = tile(), tile()
        river(a, np.s_[:, :3])
        river(b, np.s_[:, :4])
        river(b, np.s_[8:12, 8:12])
        mask = water_change(a, b)
        self.assertEqual((mask == 1).sum(), 60)
        self.assertEqual((mask == 2).sum(), 16)

    def test_exclusions(self):
        a, b = tile(), tile()
        a[3][0] = False
        self.assertTrue((water_change(a,b)[0] == 255).all())
        b[3][:] = False
        with self.assertRaises(ValueError):
            water_change(a, b)

    def test_no_location_guess(self):
        stream = io.BytesIO()
        Image.new("RGB", (16,16)).save(stream, "PNG")
        self.assertIsNone(photo_location(stream))

    def test_coordinates(self):
        with patch("modules.change_detection.scenes.Image.open") as reader:
            exif = reader.return_value.__enter__.return_value.getexif.return_value
            exif.get_ifd.return_value = {1:"N", 2:(30, 30, 0), 3:"W", 4:(78, 15, 0)}
            self.assertEqual(photo_location(io.BytesIO()), (30.5, -78.25))

    def test_weights(self):
        pair = np.random.default_rng(7).integers(0, 255, (2,40,40,3), dtype=np.uint8)
        self.assertTrue(0 <= score(*pair) <= 1)

    def test_projected_location(self):
        from rasterio.io import MemoryFile
        from rasterio.transform import from_origin
        with MemoryFile() as mem:
            with mem.open(driver="GTiff", width=10, height=10, count=1,
                          dtype="uint8", crs="EPSG:4326",
                          transform=from_origin(78,31,.1,.1)) as src:
                src.write(np.ones((10,10),dtype="uint8"),1)
            self.assertEqual(photo_location(io.BytesIO(mem.read())), (30.5,78.5))

    def test_real_river_control(self):
        from modules.change_detection.scenes import example
        mask = water_change(*example())
        self.assertGreater((mask == 1).sum(), 4700)
        self.assertEqual((mask == 2).sum(), 0)
