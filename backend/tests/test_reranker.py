import unittest
from datetime import datetime, timedelta, timezone

from app.models.incident import Incident
from app.rag.reranker import ANALYST_WEIGHTS, INVESTIGATOR_WEIGHTS, location_score, rerank_incidents, time_score


class RerankerTest(unittest.TestCase):
    def test_location_and_time(self):
        now = datetime(2026, 12, 1, tzinfo=timezone.utc)
        self.assertEqual(location_score("  New York ", "NEW YORK"), 1)
        self.assertEqual(location_score("Manhattan", "Queens"), 0)
        self.assertIsNone(location_score("Manhattan", "  "))
        self.assertEqual(time_score(now, now.astimezone(timezone(timedelta(hours=5)))), 1)
        self.assertEqual(time_score(now, now.replace(tzinfo=None) + timedelta(hours=12)), 0.5)
        self.assertEqual(time_score(now, now + timedelta(hours=24)), 0)
        self.assertIsNone(time_score(now, None))

    def test_role_weights_and_missing_content(self):
        now = datetime(2026, 12, 1, tzinfo=timezone.utc)
        local = Incident(id=1, location="Brooklyn", observed_at=now)
        similar = Incident(id=2, location="Queens", observed_at=now - timedelta(days=2))
        unknown = Incident(id=3)
        candidates = [unknown, similar, local]
        content = {2: 1.0}
        investigator = rerank_incidents(candidates, content, "Brooklyn", now, INVESTIGATOR_WEIGHTS)
        analyst = rerank_incidents(candidates, content, "Brooklyn", now, ANALYST_WEIGHTS)
        self.assertEqual([row.id for row in investigator], [1, 2, 3])
        self.assertEqual([row.id for row in analyst], [2, 1, 3])

    def test_top_ten_and_deterministic_ties(self):
        candidates = [Incident(id=number) for number in range(1, 25)]
        result = rerank_incidents(candidates, {}, None, None, INVESTIGATOR_WEIGHTS)
        self.assertEqual([incident.id for incident in result], list(range(24, 14, -1)))
