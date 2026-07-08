import unittest

from geoyolo_dataset_builder.core.stats import aggregate_stats


class TestAggregateStats(unittest.TestCase):
    def test_empty_dataset(self):
        data = aggregate_stats([], [], {})
        self.assertEqual(data["n_images"], 0)
        self.assertEqual(data["n_boxes"], 0)
        self.assertEqual(data["coverage_percent"], 0)

    def test_counts_and_coverage(self):
        tile_ids = ["t1", "t2", "t3"]
        boxes = [
            ("t1", 0, 0, 0, 10, 10),
            ("t1", 0, 20, 20, 30, 30),
            ("t2", 1, 0, 0, 10, 10),
        ]
        class_names = {0: "Vehiculo", 1: "Camion"}
        data = aggregate_stats(tile_ids, boxes, class_names)

        self.assertEqual(data["n_tiles"], 3)
        self.assertEqual(data["n_boxes"], 3)
        self.assertEqual(data["objects_per_class"], {"Vehiculo": 2, "Camion": 1})
        self.assertAlmostEqual(data["avg_boxes_per_image"], 1.0)
        # t1 and t2 are labeled, t3 is not -> 2/3 coverage
        self.assertAlmostEqual(data["coverage_percent"], 200 / 3, places=3)

    def test_avg_area(self):
        boxes = [("t1", 0, 0, 0, 10, 10)]  # area 100
        data = aggregate_stats(["t1"], boxes, {0: "x"})
        self.assertAlmostEqual(data["avg_area_px"], 100.0)

    def test_unknown_class_id_gets_placeholder_name(self):
        boxes = [("t1", 99, 0, 0, 10, 10)]
        data = aggregate_stats(["t1"], boxes, {0: "Vehiculo"})
        self.assertIn("clase_99", data["objects_per_class"])


if __name__ == "__main__":
    unittest.main()
