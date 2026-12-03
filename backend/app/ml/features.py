NUMERIC = [
    "impact_level", "energy_intensity", "previous_related_incidents",
    "incident_frequency_7d", "verified_evidence_count", "source_reliability",
]
CATEGORICAL = ["ability_category", "incident_type"]
FEATURES = [*NUMERIC, *CATEGORICAL]
