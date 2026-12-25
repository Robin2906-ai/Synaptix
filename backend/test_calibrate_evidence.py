import unittest
from calibrate_evidence import recommend, metrics


class CalibrationTests(unittest.TestCase):
    def fixtures(self):
        rows = []
        for split in ("calibration", "heldout"):
            for i, evidence in enumerate((True, False, True, False)):
                rows.append({"case_id": f"{split}-{i}", "split": split, "has_evidence": evidence,
                             "candidates": [{"score": 5.5 if evidence else 1.0, "relevant": evidence}]})
        return rows

    def test_selects_without_heldout_tuning(self):
        rows = self.fixtures()
        result = recommend(rows)
        self.assertEqual(result["calibration"]["false_accepts"], 0)
        self.assertEqual(result["heldout"]["missed_evidence_cases"], 0)
        updated = rows[:4] + [{**r, "candidates": [{"score": -3.0, "relevant": r["has_evidence"]}]} for r in rows[4:]]
        self.assertEqual(recommend(updated)["recommended_for_review_only"], result["recommended_for_review_only"])

    def test_requires_both_splits(self):
        with self.assertRaises(ValueError):
            recommend(self.fixtures()[:4])

    def test_detects_misleading_retrieval(self):
        rows = [{"has_evidence": True, "candidates": [{"score": 5.0, "relevant": False}]}]
        result = metrics(rows, min_chunk=2, min_top=3)
        self.assertEqual(result["false_accepts"], 1)
        self.assertEqual(result["missed_evidence_cases"], 1)


if __name__ == "__main__":
    unittest.main()
