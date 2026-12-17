
import json
import numpy as np
import pandas as pd

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]

DATASET_PATH = (
    BASE_DIR
    / "datasets"
    / "config"
    / "india_district_monitoring_locations.csv"
)

SOURCE_PATH = (
    BASE_DIR
    / "datasets"
    / "raw"
    / "geography"
    / "india_districts.geojson"
)


def run_tests():

    print("=" * 65)
    print("DISASTERGUARD AI - DISTRICT VALIDATION")
    print("=" * 65)

    df = pd.read_csv(DATASET_PATH)

    with SOURCE_PATH.open(
        encoding="utf-8"
    ) as file:

        source = json.load(file)

    source_count = len(source["features"])

    # Test 1: Dataset availability

    assert not df.empty

    print("\n[1] Dataset availability: PASSED")

    # Test 2: Required columns

    required_columns = [

        "location_id",
        "location_name",
        "state",
        "district_lgd_code",
        "latitude",
        "longitude",
        "region",
        "terrain_type",
        "monitor_flood",
        "monitor_landslide",
        "monitor_cyclone"

    ]

    assert all(
        column in df.columns
        for column in required_columns
    )

    print("[2] Required columns: PASSED")

    # Test 3: Expected monitoring count

    assert len(df) == 786

    print("[3] Monitoring point count: PASSED")

    # Test 4: Unique location identifiers

    assert df["location_id"].notna().all()

    assert df["location_id"].is_unique

    print("[4] Unique location IDs: PASSED")

    # Test 5: District and state names

    assert df["location_name"].notna().all()

    assert df["state"].notna().all()

    assert df["location_name"].str.strip().ne("").all()

    assert df["state"].str.strip().ne("").all()

    print("[5] District and state names: PASSED")

    # Test 6: State and territory coverage

    assert df["state"].nunique() == 36

    print("[6] All 36 state/UT labels: PASSED")

    # Test 7: Geographic coordinates

    assert np.isfinite(df["latitude"]).all()

    assert np.isfinite(df["longitude"]).all()

    assert df["latitude"].between(6, 38).all()

    assert df["longitude"].between(68, 98).all()

    print("[7] Coordinate validation: PASSED")

    # Test 8: Duplicate district names

    duplicates = df.duplicated(

        subset=["state", "location_name"]

    )

    assert not duplicates.any()

    print("[8] Duplicate district protection: PASSED")

    # Test 9: Duplicate LGD codes

    valid_codes = df[
        "district_lgd_code"
    ].dropna()

    assert valid_codes.is_unique

    print("[9] Unique available LGD codes: PASSED")

    # Test 10: Disaster monitoring flags

    for column in [

        "monitor_flood",
        "monitor_landslide",
        "monitor_cyclone"

    ]:

        assert df[column].isin([0, 1]).all()

    print("[10] Disaster monitoring flags: PASSED")

    # Test 11: Source record accounting

    missing_geometry = [

        feature

        for feature in source["features"]

        if feature.get("geometry") is None

    ]

    excluded_records = source_count - len(df)

    assert excluded_records == 6

    assert len(missing_geometry) == excluded_records

    print("[11] Source record accounting: PASSED")

    # Test 12: Island territory inclusion

    states = set(df["state"])

    assert "Andaman & Nicobar" in states

    assert "Lakshadweep" in states

    print("[12] Island territory coverage: PASSED")

    missing_codes = int(
        df["district_lgd_code"].isna().sum()
    )

    summary = {

        "source_records": source_count,

        "monitoring_locations": len(df),

        "excluded_records": excluded_records,

        "states_and_territories": int(
            df["state"].nunique()
        ),

        "coordinate_extraction_percentage": round(

            len(df) / source_count * 100,

            2

        ),

        "missing_lgd_codes": missing_codes,

        "duplicate_location_ids": int(

            df["location_id"].duplicated().sum()

        ),

        "unique_valid_lgd_codes": int(

            valid_codes.nunique()

        ),

        "complete_source_record_coverage": (
            excluded_records == 0
        )

    }

    print("\nDISTRICT VALIDATION SUMMARY:")

    print(json.dumps(summary, indent=4))

    print("\n" + "=" * 65)
    print("TEST SUMMARY")
    print("=" * 65)

    print("Total tests: 12")
    print("Passed: 12")
    print("Failed: 0")

    print("\nDATASET WARNINGS:")

    print(
        f"- {excluded_records} source records excluded."
    )

    print(
        f"- {missing_codes} missing district LGD codes."
    )

    print(
        "- One monitoring coordinate per district."
    )

    print("\nALL DISTRICT VALIDATION TESTS PASSED")


if __name__ == "__main__":

    run_tests()
