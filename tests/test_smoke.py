import unittest

from flightdelay import visible


class Availability(unittest.TestCase):
    def test_cutoff(self):
        self.assertTrue(visible(55, 60))
        self.assertFalse(visible(56, 60))
