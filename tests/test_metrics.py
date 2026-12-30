import unittest

from labelward.metrics import cohens_kappa, krippendorff_alpha_nominal, raw_agreement


class RawAgreementTest(unittest.TestCase):
    def test_counts_only_complete_pairs(self) -> None:
        pairs = [("a", "a"), ("a", "b"), ("b", None), (None, "b"), ("b", "b")]
        self.assertEqual(raw_agreement(pairs), (2, 3))

    def test_no_pairs(self) -> None:
        self.assertEqual(raw_agreement([]), (0, 0))


class CohensKappaTest(unittest.TestCase):
    def test_published_sklearn_example(self) -> None:
        # Published worked example in the scikit-learn documentation for
        # cohen_kappa_score (citing Cohen 1960): kappa = 0.6875 = 11/16.
        # Expected value computed independently.
        y1 = ["negative", "positive", "negative", "neutral", "positive"]
        y2 = ["negative", "positive", "negative", "neutral", "negative"]
        self.assertAlmostEqual(
            cohens_kappa(list(zip(y1, y2, strict=True))), 11 / 16, places=9
        )

    def test_perfect_agreement_with_variation_is_one(self) -> None:
        pairs = [("a", "a"), ("b", "b"), ("a", "a"), ("c", "c")]
        self.assertAlmostEqual(cohens_kappa(pairs), 1.0, places=9)

    def test_no_variation_is_undefined_not_one(self) -> None:
        self.assertIsNone(cohens_kappa([("a", "a")] * 5))

    def test_no_pairs_is_undefined(self) -> None:
        self.assertIsNone(cohens_kappa([]))
        self.assertIsNone(cohens_kappa([("a", None)]))

    def test_expected_three_labels(self) -> None:
        # A: pos pos neg neu pos neg ; B: pos neg neg neu neg neg
        # agreed 4/6, po = 2/3. Marginals A: pos 3, neg 2, neu 1.
        # B: pos 1, neg 4, neu 1. pe = (3*1 + 2*4 + 1*1)/36 = 12/36 = 1/3.
        # kappa = (2/3 - 1/3) / (1 - 1/3) = 1/2.
        pairs = list(
            zip(
                ["pos", "pos", "neg", "neu", "pos", "neg"],
                ["pos", "neg", "neg", "neu", "neg", "neg"],
                strict=True,
            )
        )
        self.assertAlmostEqual(cohens_kappa(pairs), 0.5, places=9)


class KrippendorffAlphaTest(unittest.TestCase):
    def test_published_krippendorff_2011_example(self) -> None:
        # Krippendorff's (2011) worked example: 12 units, 4 coders,
        # 7 missing ratings; nominal alpha published as 0.743
        # (exactly 113/152; matrix in docs/sources.md section 4).
        units = [
            [1, 1, None, 1],
            [2, 2, 3, 2],
            [3, 3, 3, 3],
            [3, 3, 3, 3],
            [2, 2, 2, 2],
            [1, 2, 3, 4],
            [4, 4, 4, 4],
            [1, 1, 2, 1],
            [2, 2, 2, 2],
            [None, 5, 5, 5],
            [None, None, 1, 1],
            [None, 3, None, None],
        ]
        alpha = krippendorff_alpha_nominal(units)
        self.assertAlmostEqual(alpha, 113 / 152, places=9)
        self.assertEqual(round(alpha, 3), 0.743)

    def test_three_coders_with_missing_data_expected(self) -> None:
        # 3 coders, 12 units, some missing. Hand derivation from the
        # coincidence matrix: pairable values n = 28, value totals
        # 1:7, 2:9, 3:9, 4:3. Do = 3/14, De = 47/63,
        # alpha = 1 - (3/14)/(47/63) = 67/94.
        coder_a = [1, 2, 3, 3, 2, 1, 4, 1, 2, None, None, None]
        coder_b = [1, 2, 3, 3, 2, 3, 4, 1, 2, 1, None, None]
        coder_c = [None, 3, 3, 3, 2, 3, 4, 2, 2, 1, 1, None]
        units = [list(u) for u in zip(coder_a, coder_b, coder_c, strict=True)]
        self.assertAlmostEqual(krippendorff_alpha_nominal(units), 67 / 94, places=9)

    def test_perfect_agreement_is_one(self) -> None:
        units = [["a", "a"], ["b", "b", "b"], ["a", "a"]]
        self.assertAlmostEqual(krippendorff_alpha_nominal(units), 1.0, places=9)

    def test_all_same_label_is_undefined(self) -> None:
        self.assertIsNone(krippendorff_alpha_nominal([["a", "a"], ["a", "a"]]))

    def test_single_labeled_units_contribute_nothing(self) -> None:
        self.assertIsNone(krippendorff_alpha_nominal([["a"], ["b"], []]))

    def test_expected_two_coders(self) -> None:
        # Units: (a,a) (a,b) (b,b) (b,a). Coincidences (weight 1 each):
        # o_aa=2, o_ab=2, o_ba=2, o_bb=2; n_a=n_b=4, n=8.
        # Do = 4/8 = 0.5. De = (4*4+4*4)/(8*7) = 32/56 = 4/7.
        # alpha = 1 - 0.5/(4/7) = 1 - 7/8 = 0.125.
        units = [["a", "a"], ["a", "b"], ["b", "b"], ["b", "a"]]
        self.assertAlmostEqual(krippendorff_alpha_nominal(units), 0.125, places=9)


if __name__ == "__main__":
    unittest.main()
