import unittest

from geoyolo_dataset_builder.core.quality import (
    check_cut_objects, check_duplicates, check_invalid_classes, check_outside_tile,
    check_overlaps, check_tiles_without_labels, check_too_small, run_all_checks,
)


class TestQualityChecks(unittest.TestCase):
    def test_tiles_without_labels(self):
        boxes = [("tile_1", 0, 0, 0, 50, 50)]
        issues = check_tiles_without_labels(["tile_1", "tile_2"], boxes)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].tile_id, "tile_2")

    def test_too_small_flags_tiny_box(self):
        boxes = [("tile_1", 0, 0, 0, 2, 2)]
        sizes = {"tile_1": (640, 640)}
        issues = check_too_small(boxes, sizes)
        self.assertEqual(len(issues), 1)

    def test_too_small_does_not_flag_normal_box(self):
        boxes = [("tile_1", 0, 100, 100, 300, 300)]
        sizes = {"tile_1": (640, 640)}
        issues = check_too_small(boxes, sizes)
        self.assertEqual(issues, [])

    def test_outside_tile(self):
        boxes = [("tile_1", 0, -5, 0, 50, 50)]
        sizes = {"tile_1": (640, 640)}
        issues = check_outside_tile(boxes, sizes)
        self.assertEqual(len(issues), 1)

    def test_cut_objects_touching_edge(self):
        boxes = [("tile_1", 0, 0, 100, 50, 150)]
        sizes = {"tile_1": (640, 640)}
        issues = check_cut_objects(boxes, sizes)
        self.assertEqual(len(issues), 1)

    def test_cut_objects_not_touching_edge(self):
        boxes = [("tile_1", 0, 100, 100, 150, 150)]
        sizes = {"tile_1": (640, 640)}
        issues = check_cut_objects(boxes, sizes)
        self.assertEqual(issues, [])

    def test_duplicates_detected_same_class(self):
        boxes = [
            ("tile_1", 0, 10, 10, 100, 100),
            ("tile_1", 0, 11, 11, 101, 101),
        ]
        issues = check_duplicates(boxes)
        self.assertEqual(len(issues), 1)

    def test_duplicates_ignored_different_class(self):
        boxes = [
            ("tile_1", 0, 10, 10, 100, 100),
            ("tile_1", 1, 11, 11, 101, 101),
        ]
        issues = check_duplicates(boxes)
        self.assertEqual(issues, [])

    def test_overlaps_not_duplicates(self):
        # two 100x100 boxes shifted by 5px in x and y -> IoU ~= 0.82:
        # high enough to be an "overlap" but below the "duplicate" threshold.
        boxes = [
            ("tile_1", 0, 0, 0, 100, 100),
            ("tile_1", 0, 5, 5, 105, 105),
        ]
        self.assertEqual(len(check_overlaps(boxes)), 1)
        self.assertEqual(check_duplicates(boxes), [])

    def test_invalid_classes(self):
        boxes = [("tile_1", 5, 0, 0, 10, 10)]
        issues = check_invalid_classes(boxes, valid_class_ids=[0, 1, 2])
        self.assertEqual(len(issues), 1)

    def test_run_all_checks_aggregates(self):
        boxes = [("tile_1", 0, 0, 0, 50, 50)]
        sizes = {"tile_1": (640, 640), "tile_2": (640, 640)}
        issues = run_all_checks(["tile_1", "tile_2"], boxes, sizes, valid_class_ids=[0])
        checks_found = {i.check for i in issues}
        self.assertIn("sin_etiquetas", checks_found)  # tile_2 has no boxes
        self.assertIn("objeto_cortado", checks_found)  # box touches (0,0)


if __name__ == "__main__":
    unittest.main()
