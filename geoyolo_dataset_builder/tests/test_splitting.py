import unittest

from geoyolo_dataset_builder.core.splitting import assign_splits


class TestAssignSplits(unittest.TestCase):
    def test_all_tiles_are_assigned_exactly_once(self):
        tile_ids = [f"tile_{i:03d}" for i in range(100)]
        splits = assign_splits(tile_ids, {"train": 0.7, "val": 0.2, "test": 0.1})
        self.assertEqual(set(splits.keys()), set(tile_ids))
        self.assertTrue(set(splits.values()) <= {"train", "val", "test"})

    def test_proportions_are_approximately_respected(self):
        tile_ids = [f"tile_{i:03d}" for i in range(1000)]
        splits = assign_splits(tile_ids, {"train": 0.7, "val": 0.2, "test": 0.1})
        counts = {"train": 0, "val": 0, "test": 0}
        for s in splits.values():
            counts[s] += 1
        self.assertAlmostEqual(counts["train"] / 1000, 0.7, delta=0.02)
        self.assertAlmostEqual(counts["val"] / 1000, 0.2, delta=0.02)
        self.assertAlmostEqual(counts["test"] / 1000, 0.1, delta=0.02)

    def test_deterministic_for_same_seed(self):
        tile_ids = [f"tile_{i:03d}" for i in range(50)]
        s1 = assign_splits(tile_ids, {"train": 0.7, "val": 0.2, "test": 0.1}, seed=7)
        s2 = assign_splits(tile_ids, {"train": 0.7, "val": 0.2, "test": 0.1}, seed=7)
        self.assertEqual(s1, s2)

    def test_different_seed_can_change_assignment(self):
        tile_ids = [f"tile_{i:03d}" for i in range(50)]
        s1 = assign_splits(tile_ids, {"train": 0.7, "val": 0.2, "test": 0.1}, seed=1)
        s2 = assign_splits(tile_ids, {"train": 0.7, "val": 0.2, "test": 0.1}, seed=2)
        self.assertNotEqual(s1, s2)

    def test_zero_ratios_raise(self):
        with self.assertRaises(ValueError):
            assign_splits(["a", "b"], {"train": 0, "val": 0, "test": 0})

    def test_unnormalized_ratios_are_normalized(self):
        # ratios summing to 10 instead of 1 should still work proportionally
        tile_ids = [f"tile_{i:03d}" for i in range(200)]
        splits = assign_splits(tile_ids, {"train": 7, "val": 2, "test": 1})
        counts = {"train": 0, "val": 0, "test": 0}
        for s in splits.values():
            counts[s] += 1
        self.assertAlmostEqual(counts["train"] / 200, 0.7, delta=0.03)


if __name__ == "__main__":
    unittest.main()
