import unittest

from geoyolo_dataset_builder.core.classes import ClassManager


class TestClassManager(unittest.TestCase):
    def test_add_class_assigns_incremental_ids(self):
        mgr = ClassManager()
        a = mgr.add_class("Vehiculo")
        b = mgr.add_class("Camion")
        self.assertEqual((a.id, b.id), (0, 1))

    def test_add_duplicate_name_raises(self):
        mgr = ClassManager()
        mgr.add_class("Vehiculo")
        with self.assertRaises(ValueError):
            mgr.add_class("vehiculo")  # case-insensitive

    def test_add_empty_name_raises(self):
        mgr = ClassManager()
        with self.assertRaises(ValueError):
            mgr.add_class("   ")

    def test_remove_class_does_not_reindex_others(self):
        mgr = ClassManager()
        a = mgr.add_class("Vehiculo")
        b = mgr.add_class("Camion")
        c = mgr.add_class("Avion")
        mgr.remove_class(b.id)
        self.assertEqual([cl.id for cl in mgr.classes], [a.id, c.id])

    def test_remove_unknown_class_raises(self):
        mgr = ClassManager()
        with self.assertRaises(KeyError):
            mgr.remove_class(99)

    def test_new_id_after_removal_is_not_reused(self):
        mgr = ClassManager()
        a = mgr.add_class("Vehiculo")
        mgr.remove_class(a.id)
        c = mgr.add_class("Camion")
        self.assertEqual(c.id, 1)

    def test_rename_class(self):
        mgr = ClassManager()
        a = mgr.add_class("Vehiculo")
        mgr.rename_class(a.id, "Auto")
        self.assertEqual(mgr.get(a.id).name, "Auto")

    def test_to_list_from_list_roundtrip(self):
        mgr = ClassManager()
        mgr.add_class("Vehiculo")
        mgr.add_class("Camion")
        restored = ClassManager.from_list(mgr.to_list())
        self.assertEqual(mgr.names(), restored.names())

    def test_next_id_survives_persistence_roundtrip(self):
        mgr = ClassManager()
        mgr.add_class("Vehiculo")
        removed = mgr.add_class("Camion")
        mgr.remove_class(removed.id)
        # simulate saving to disk and reopening the project
        restored = ClassManager.from_list(mgr.to_list(), next_id=mgr.next_id)
        new_class = restored.add_class("Avion")
        self.assertEqual(new_class.id, 2)


if __name__ == "__main__":
    unittest.main()
