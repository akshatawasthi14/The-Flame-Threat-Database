"""Generate reproducible fictional case files and ML datasets."""
import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

DATA = Path(__file__).resolve().parent
LEVELS = ("Low", "Medium", "High", "Critical")
CAMPAIGNS = [
    ("Flux Warden", "electromagnetic", "power_disruption", "Baxter Research Annex",
     ("compass needles swung sideways", "metal fixtures vibrated in unison", "lights dropped in a pulsing sequence")),
    ("Glass Choir", "acoustic", "structural_disturbance", "Union Transit Hall",
     ("glass panes rang at the same pitch", "a narrow hum preceded cracks", "windows resonated together")),
    ("Cinder Cartographer", "thermal", "temperature_shift", "Pier 42 Terminal",
     ("parallel heat bands appeared on walls", "dry air warmed in narrow lanes", "thermal scans showed repeated bands")),
    ("Null Atlas", "gravitational", "movement_anomaly", "West Canal Depot",
     ("crates briefly lifted off the ground", "loose objects floated above the floor", "falling objects hung in mid-air")),
    ("Prism Registrar", "optical", "visibility_disturbance", "Central Survey Lab",
     ("light divided into narrow colored planes", "several projected images overlapped", "a moving prism distorted reflections")),
    ("Frost Ledger", "cryogenic", "temperature_shift", "North Market Hall",
     ("ice formed in thin concentric bands", "rapid local cooling left patterned frost", "a cold pulse traced a circular rim")),
    ("Circuit Lark", "signal", "signal_interference", "Harbor Relay Hub",
     ("radio transmissions cut out in sets of three", "receivers repeated a stepped tone", "relay signals stopped and resumed rhythmically")),
    ("Mote Assembly", "kinetic", "movement_anomaly", "East Storage Yard",
     ("small objects moved in synchronized arcs", "debris traced repeating curves", "lightweight objects shifted in a visible pattern")),
]
OTHER_NAMES = (
    "Slate Envoy", "Kite Broker", "Murmur Vale", "Perihelion Clerk", "Copper Hush",
    "Gale Archivist", "Velvet Cairn", "Tessera Scout", "Lumen Pilot", "Indigo Surveyor",
    "Drift Cartel", "Gossamer Band", "Ash Correspondent", "Sable Reader", "Shale Visitor", "Reed Cipher",
)
UNRELATED = (
    "A municipal transformer failed during scheduled maintenance.",
    "A test alarm sounded during a documented staff drill.",
    "A survey team recorded sensor noise during instrument recalibration.",
    "A breaker was reset by building maintenance after a routine overload.",
)
WITNESS_TEMPLATES = (
    "From the concourse I noticed that {sign}. The area was {place}.",
    "While passing {place}, I saw that {sign}.",
    "Near {place}, the clearest thing I witnessed was that {sign}.",
    "A few minutes after arriving near {place}, I noticed that {sign}.",
)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def case_files(rng):
    aliases = ("Needle Tide", "Resonant Pane", "Amber Grid", "Lightweight Hour", "Split Lens",
               "Rim Frost", "Three-Tone", "Arc Trace")
    villains = [
        {
            "key": f"V{i + 1:02}", "name": name, "aliases": [aliases[i]],
            "abilities": [ability, *signs[:2]], "affiliations": [f"Fictional dossier group {i + 1}"],
            "characteristics": f"Archived observations associate this profile with {kind.replace('_', ' ')}.",
            "last_location": location, "status": "active",
        }
        for i, (name, ability, kind, location, signs) in enumerate(CAMPAIGNS)
    ]
    for i, name in enumerate(OTHER_NAMES):
        villains.append({
            "key": f"V{i + 9:02}", "name": name, "aliases": [], "affiliations": [],
            "abilities": [("visual decoys", "localized noise", "sensor masking", "small object displacement")[i % 4]],
            "characteristics": "Sparse fictional dossier based on unverified observations.",
            "last_location": None, "status": "unknown" if i % 2 else "inactive",
        })

    incidents, reports = [], []
    start = datetime(2026, 5, 1, 12, tzinfo=timezone.utc)
    for index in range(192):
        key = f"SIM-{index + 1:04}"
        campaign_index = index % len(CAMPAIGNS)
        linked = index < 120
        _, ability, kind, place, signs = CAMPAIGNS[campaign_index]
        observed_at = start + timedelta(days=index, hours=index % 5)
        description = rng.choice(signs).capitalize() + "." if linked else rng.choice(UNRELATED)
        incidents.append({
            "key": key, "summary": f"[{key}] {description}", "description": description,
            "location": place if index % 17 else None,
            "observed_at": observed_at.isoformat() if index % 19 else None,
            "campaign": f"campaign-{campaign_index + 1}" if linked else "background",
            "incident_type": kind if linked else "other", "ability_category": ability if linked else "unknown",
            "threat_level": LEVELS[rng.choices(range(4), ([3, 5, 4, 2] if linked else [8, 3, 1, 0]))[0]],
            "confirmed_villain_key": f"V{campaign_index + 1:02}" if linked else None,
        })
        for witness in range(1 + index % 2):
            account = (
                rng.choice(WITNESS_TEMPLATES).format(sign=rng.choice(signs), place=place)
                if linked else description
            )
            if index % 10 == 0:
                account += " I could not identify a person or confirm the cause."
            reports.append({
                "key": f"{key}-R{witness + 1}", "incident_key": key,
                "account": account + ((" I watched from the west passage." if witness else "")),
                "location": place if index % 17 else None,
                "observed_at": observed_at.isoformat() if index % 19 else None,
            })
    write_json(DATA / "villains.json", villains)
    write_json(DATA / "incidents.json", incidents)
    write_json(DATA / "reports.json", reports)


def training_rows(rng, group_count, rows_per_group, prefix):
    for group in range(group_count):
        ability = CAMPAIGNS[group % 8][1]
        kind = CAMPAIGNS[group % 8][2]
        shift = rng.uniform(-0.11, 0.11)
        for _ in range(rows_per_group):
            severity = rng.random()
            impact = max(1, min(10, round(1 + 9 * severity + rng.uniform(-1.8, 1.8))))
            energy = max(0.0, min(10.0, round(10 * (0.7 * severity + rng.uniform(-0.15, 0.4)), 2)))
            related = max(0, round(7 * (0.6 * severity + rng.uniform(-0.45, 0.5))))
            frequency = rng.randint(0, related)
            verified = rng.randint(0, 6)
            reliability = round(rng.uniform(0.2, 1.0), 2)
            score = (0.58 * (impact - 1) / 9 + 0.22 * energy / 10
                     + 0.15 * min(1, (related + frequency) / 10)
                     + 0.05 * verified / 6 * reliability + shift)
            level = sum(score >= threshold for threshold in (0.29, 0.49, 0.69))
            if rng.random() < 0.045:
                level = max(0, min(3, level + rng.choice((-1, 1))))
            yield {
                "group": f"{prefix}-campaign-template-{group + 1:02}",
                "impact_level": impact, "energy_intensity": energy,
                "previous_related_incidents": related, "incident_frequency_7d": frequency,
                "verified_evidence_count": verified, "source_reliability": reliability,
                "ability_category": ability if rng.random() > 0.15 else "unknown",
                "incident_type": kind if rng.random() > 0.15 else "other",
                "threat_level": LEVELS[level],
            }


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = iter(rows)
    first = next(rows)
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(first))
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(rows)


if __name__ == "__main__":
    case_files(random.Random(42))
    write_csv(DATA / "training_data.csv", training_rows(random.Random(42), 24, 100, "train"))
    write_csv(DATA / "evaluation" / "holdout_incidents.csv",
              training_rows(random.Random(108), 6, 80, "holdout"))
    print("Generated 24 villain profiles, 192 incidents, 288 reports, and 2,880 classifier rows.")
