"""Material parameter sets for the calibration G-code generators.

Only material values live here, plus the expected extrusion multiplier sweep
centered on the current profile value. Geometry and speeds stay in the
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
        "em_values": [0.90, 0.93, 0.96, 0.99, 1.02],
        "fan_pct": 15,
        # Descending: 100 percent at the bottom, 0 at the top, so the hardest
        # overhang angle meets the least cooling.
        "fan_bands": [
            (0.0, 100),
            (5.0, 80),
            (10.0, 60),
            (15.0, 40),
            (20.0, 20),
            (25.0, 10),
            (30.0, 0),
        ],
        "retract_length": 2.28,
        "retract_speed": 40,
        "test_speed": 80,
        "test_layer": 0.3,
    },
    # PETG now carries the same descending bands as ASA. The earlier ascending
    # sweep was built on the fear that 100 percent fan at 250 C would exceed the
    # heater, and that fear was wrong - it was a folded silicone sock. The
    # operator verified 250 C holds with the part fan at 100 percent and no
    # extrusion, and accepts the adhesion risk of full fan at the bottom of this
    # test. Keep the key per material, the generator reads it from here.
    # Production fan was lowered from 40 to 20 percent on 2026-12-15 for hotend
    # thermal margin: at 250 C with a 40 percent fan the heater ran a mean duty of
    # about 0.92 and tripped verify_heater on 2026-12-14. The earlier 2026-12-12
    # trip was a folded silicone sock, not the fan.
    "petg": {
        "label": "PETG",
        "nozzle_temp": 250,
        "bed_temp_first": 85,
        "bed_temp_rest": 70,
        "pressure_advance": 0.44,
        "em_pct": 103,
        "em_values": [0.94, 0.97, 1.00, 1.03, 1.06],
        "fan_pct": 20,
        "fan_bands": [
            (0.0, 100),
            (5.0, 80),
            (10.0, 60),
            (15.0, 40),
            (20.0, 20),
            (25.0, 10),
            (30.0, 0),
        ],
        "retract_length": 4.2,
        "retract_speed": 40,
        "test_speed": 45,
        "test_layer": 0.2,
    },
}
