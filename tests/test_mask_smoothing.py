import unittest

import numpy as np

from png_svg.profiles import get_profile
from png_svg.vectorizer import _prepare_binary_mask


class MaskSmoothingTests(unittest.TestCase):
    def test_limpo_profile_keeps_mask_smoothing_disabled(self):
        self.assertEqual(get_profile("limpo").mask_smoothing_radius, 0.0)

    def test_fidelity_profiles_use_progressive_mask_smoothing(self):
        limpo = get_profile("limpo")
        equilibrado = get_profile("equilibrado")
        fiel = get_profile("fiel")

        self.assertGreater(equilibrado.mask_smoothing_radius, limpo.mask_smoothing_radius)
        self.assertGreaterEqual(fiel.mask_smoothing_radius, equilibrado.mask_smoothing_radius)

    def test_transition_merge_is_disabled_only_for_limpo_profile(self):
        self.assertFalse(get_profile("limpo").merge_transition_colors)
        self.assertTrue(get_profile("equilibrado").merge_transition_colors)
        self.assertTrue(get_profile("fiel").merge_transition_colors)

    def test_binary_mask_without_smoothing_preserves_single_pixel_hole(self):
        alpha = np.full((5, 5), 255, dtype="uint8")
        alpha[2, 2] = 0

        binary = np.asarray(_prepare_binary_mask(alpha, scale=1, smoothing_radius=0.0))

        self.assertEqual(binary[2, 2], 255)

    def test_binary_mask_with_smoothing_fills_single_pixel_hole(self):
        alpha = np.full((5, 5), 255, dtype="uint8")
        alpha[2, 2] = 0

        binary = np.asarray(_prepare_binary_mask(alpha, scale=1, smoothing_radius=1.0))

        self.assertEqual(binary[2, 2], 0)


if __name__ == "__main__":
    unittest.main()
