"""Material parameter sets for the calibration G-code generators.

Only material values live here. Geometry, speeds and test sweeps stay in the
individual generator scripts.
"""

MATERIALS = {
    "asa": {
        "label": "ASA",
        "nozzle_temp": 260,
        "bed_temp_first": 120,
        "bed_temp_rest": 95,
        "pressure_advance": 0.68,
        "em_pct": 96,
        "fan_pct": 15,
        "retract_length": 2.28,
        "retract_speed": 40,
        "test_speed": 80,
        "test_layer": 0.3,
    },
    "petg": {
        "label": "PETG",
        "nozzle_temp": 250,
        "bed_temp_first": 70,
        "bed_temp_rest": 60,
        "pressure_advance": 0.44,
        "em_pct": 100,
        "fan_pct": 30,
        "retract_length": 4.2,
        "retract_speed": 40,
        "test_speed": 45,
        "test_layer": 0.2,
    },
}
