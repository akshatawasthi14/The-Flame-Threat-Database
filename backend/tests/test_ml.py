import os
import unittest
from pathlib import Path

from app.ml.classifier import predict_threat
from app.ml.train import ARTIFACT


class ThreatModelTest(unittest.TestCase):
    def test_trained_classifier_distinguishes_impact_and_preserves_probability_mass(self):
        self.assertTrue(Path(os.getenv("FLAME_MODEL_PATH") or ARTIFACT).is_file(),
                        "Run python -m app.ml.train before tests.")
        low = {
            "impact_level": 1, "energy_intensity": 0.1, "source_reliability": 0.7,
            "ability_category": "electromagnetic", "incident_type": "power_disruption",
            "previous_related_incidents": 0, "incident_frequency_7d": 0, "verified_evidence_count": 1,
        }
        urgent = {**low, "impact_level": 10, "energy_intensity": 10, "previous_related_incidents": 6,
                  "incident_frequency_7d": 3, "verified_evidence_count": 5}
        self.assertEqual(predict_threat(low)["suggested_level"], "Low")
        prediction = predict_threat(urgent)
        self.assertIn(prediction["suggested_level"], {"High", "Critical"})
        self.assertTrue(prediction["review_required"])
        self.assertAlmostEqual(sum(prediction["probabilities"].values()), 1.0)
