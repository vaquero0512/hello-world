import unittest

from geoyolo_dataset_builder.core.geo_utils import (
    bbox_geo_to_pixel, bbox_pixel_to_geo, geo_to_pixel, iou, pixel_to_geo, to_yolo_line,
)


class TestGeoPixelConversion(unittest.TestCase):
    def test_geo_to_pixel_origin(self):
        # tile origin at (500000, 4000000), resolution 0.5m, no rotation
        px, py = geo_to_pixel(500000, 4000000, tile_x_min=500000, tile_y_max=4000000,
                               res_x=0.5, res_y=0.5)
        self.assertAlmostEqual(px, 0.0)
        self.assertAlmostEqual(py, 0.0)

    def test_geo_to_pixel_offset(self):
        px, py = geo_to_pixel(500010, 3999990, tile_x_min=500000, tile_y_max=4000000,
                               res_x=0.5, res_y=0.5)
        self.assertAlmostEqual(px, 20.0)
        self.assertAlmostEqual(py, 20.0)

    def test_pixel_to_geo_is_inverse_of_geo_to_pixel(self):
        args = dict(tile_x_min=500000, tile_y_max=4000000, res_x=0.5, res_y=0.5)
        x, y = 500123.5, 3999876.0
        px, py = geo_to_pixel(x, y, **args)
        x2, y2 = pixel_to_geo(px, py, **args)
        self.assertAlmostEqual(x, x2, places=6)
        self.assertAlmostEqual(y, y2, places=6)

    def test_bbox_geo_to_pixel_roundtrip(self):
        args = dict(tile_x_min=500000, tile_y_max=4000000, res_x=0.5, res_y=0.5)
        original = (500010, 3999950, 500040, 3999980)
        px = bbox_geo_to_pixel(*original, **args)
        back = bbox_pixel_to_geo(*px, **args)
        for a, b in zip(original, back):
            self.assertAlmostEqual(a, b, places=6)


class TestYoloLine(unittest.TestCase):
    def test_full_tile_box(self):
        line = to_yolo_line(0, 0, 0, 640, 640, 640, 640)
        cls, cx, cy, w, h = line.split()
        self.assertEqual(cls, "0")
        self.assertAlmostEqual(float(cx), 0.5)
        self.assertAlmostEqual(float(cy), 0.5)
        self.assertAlmostEqual(float(w), 1.0)
        self.assertAlmostEqual(float(h), 1.0)

    def test_quarter_box(self):
        line = to_yolo_line(2, 0, 0, 100, 50, 200, 100)
        cls, cx, cy, w, h = line.split()
        self.assertEqual(cls, "2")
        self.assertAlmostEqual(float(cx), 0.25)
        self.assertAlmostEqual(float(cy), 0.25)
        self.assertAlmostEqual(float(w), 0.5)
        self.assertAlmostEqual(float(h), 0.5)

    def test_box_is_clipped_to_image_bounds(self):
        line = to_yolo_line(0, -50, -50, 700, 700, 640, 640)
        cx, cy, w, h = (float(x) for x in line.split()[1:])
        self.assertLessEqual(cx + w / 2, 1.0 + 1e-9)
        self.assertLessEqual(cy + h / 2, 1.0 + 1e-9)
        self.assertGreaterEqual(cx - w / 2, -1e-9)

    def test_zero_size_raises(self):
        with self.assertRaises(ValueError):
            to_yolo_line(0, 0, 0, 10, 10, 0, 10)


class TestIou(unittest.TestCase):
    def test_identical_boxes(self):
        box = (0, 0, 10, 10)
        self.assertAlmostEqual(iou(box, box), 1.0)

    def test_disjoint_boxes(self):
        self.assertEqual(iou((0, 0, 10, 10), (20, 20, 30, 30)), 0.0)

    def test_partial_overlap(self):
        # two 10x10 boxes overlapping by 5x10 -> intersection 50, union 150
        result = iou((0, 0, 10, 10), (5, 0, 15, 10))
        self.assertAlmostEqual(result, 50 / 150)


if __name__ == "__main__":
    unittest.main()
