import unittest
from demo.core import compute, tested_only


class T(unittest.TestCase):
    def test_a(self):
        self.assertEqual(compute(1), 2)
        self.assertEqual(tested_only(), 1)
