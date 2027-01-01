import re
from pathlib import Path
from collections import Counter, defaultdict

import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]

INVENTORY_PATH = (
    BASE_DIR
    / "datasets/raw/flood/india_flood_inventory_clean.csv"
)

DISTRICT_PATH = (
    BASE_DIR
    / "datasets/config/india_district_monitoring_locations.csv"
)

OUTPUT_PATH = (
    BASE_DIR
    / "datasets/processed/flood/flood_training_districts.csv"
)

TARGET_DISTRICTS = 50
MAX_PER_STATE = 4


def extract_codes(value):

    if pd.isna(value):
        return set()

    codes = set()

    for token in str(value).split(","):

        token = token.strip()

        if re.fullmatch(r"\d+(?:\.0+)?", token):
            codes.add(int(float(token)))

    return codes


def main():

    inventory = pd.read_csv(INVENTORY_PATH)
    districts = pd.read_csv(DISTRICT_PATH)

    inventory["Start Date"] = pd.to_datetime(
        inventory["Start Date"],
        errors="coerce"
    )

    inventory["End Date"] = pd.to_datetime(
        inventory["End Date"],
        errors="coerce"
    )

    districts = districts.dropna(
        subset=[
            "district_lgd_code",
            "state_lgd_code",
            "latitude",
            "longitude"
        ]
    ).copy()

    districts["district_lgd_code"] = (
        districts["district_lgd_code"].astype(int)
    )

    districts["state_lgd_code"] = (
        districts["state_lgd_code"].astype(int)
    )

    duplicate_codes = districts[
        districts["district_lgd_code"].duplicated(
            keep=False
        )
    ]

    if not duplicate_codes.empty:
        raise ValueError(
            "Duplicate district codes require review."
        )

    district_state_map = dict(
        zip(
            districts["district_lgd_code"],
            districts["state_lgd_code"]
        )
    )

    # Use earlier years for location selection.
    recent = inventory[
        inventory["Start Date"].dt.year.between(
            2020, 2021
        )
    ].copy()

    event_counts = Counter()
    event_days = defaultdict(set)
    event_years = defaultdict(set)

    seen_events = set()

    matched_records = 0
    invalid_records = 0
    state_mismatches = 0
    missing_state_codes = 0

    for _, row in recent.iterrows():

        start = row["Start Date"]
        end = row["End Date"]

        if (
            pd.isna(start)
            or pd.isna(end)
            or end < start
        ):
            invalid_records += 1
            continue

        district_codes = extract_codes(
            row["District_LGD_Codes"]
        )

        state_codes = extract_codes(
            row["State_Codes"]
        )

        if not state_codes:
            missing_state_codes += 1
            continue

        matched = False

        for code in district_codes:

            if code not in district_state_map:
                continue

            expected_state = district_state_map[code]

            if expected_state not in state_codes:
                state_mismatches += 1
                continue

            matched = True

            # Remove identical district/date intervals.
            event_key = (
                code,
                start.normalize(),
                end.normalize()
            )

            if event_key in seen_events:
                continue

            seen_events.add(event_key)

            event_counts[code] += 1

            event_years[code].add(start.year)

            # Restrict selection statistics to 2020–2021.
            clipped_start = max(
                start.normalize(),
                pd.Timestamp("2020-01-01")
            )

            clipped_end = min(
                end.normalize(),
                pd.Timestamp("2021-12-31")
            )

            for date in pd.date_range(
                clipped_start,
                clipped_end,
                freq="D"
            ):
                event_days[code].add(date)

        if matched:
            matched_records += 1

    districts["flood_event_records"] = (
        districts["district_lgd_code"]
        .map(event_counts)
        .fillna(0)
        .astype(int)
    )

    districts["recorded_flood_days"] = (
        districts["district_lgd_code"]
        .map(
            lambda code: len(
                event_days.get(code, set())
            )
        )
    )

    districts["event_years"] = (
        districts["district_lgd_code"]
        .map(
            lambda code: len(
                event_years.get(code, set())
            )
        )
    )

    eligible = districts[
        districts["flood_event_records"] > 0
    ].copy()

    eligible = eligible.sort_values(
        [
            "event_years",
            "recorded_flood_days",
            "flood_event_records",
            "district_lgd_code"
        ],
        ascending=[False, False, False, True]
    )

    selected_indices = []
    selected_set = set()
    state_counts = Counter()

    # First select one district per available state.
    for state, group in eligible.groupby(
        "state",
        sort=True
    ):

        if len(selected_indices) >= TARGET_DISTRICTS:
            break

        index = group.index[0]

        selected_indices.append(index)
        selected_set.add(index)
        state_counts[state] += 1

    # Fill remaining positions while limiting
    # the number of districts from each state.
    for index, row in eligible.iterrows():

        if len(selected_indices) >= TARGET_DISTRICTS:
            break

        if index in selected_set:
            continue

        state = row["state"]

        if state_counts[state] >= MAX_PER_STATE:
            continue

        selected_indices.append(index)
        selected_set.add(index)
        state_counts[state] += 1

    selected = eligible.loc[
        selected_indices
    ].copy()

    selected = selected.sort_values(
        ["state", "location_name"]
    )

    if len(selected) != TARGET_DISTRICTS:
        raise ValueError(
            f"Only {len(selected)} eligible districts "
            "selected. Review selection criteria."
        )

    columns = [
        "location_id",
        "location_name",
        "state",
        "district_lgd_code",
        "state_lgd_code",
        "latitude",
        "longitude",
        "flood_event_records",
        "recorded_flood_days",
        "event_years"
    ]

    selected = selected[columns]

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    selected.to_csv(
        OUTPUT_PATH,
        index=False
    )

    print("\n===== INVENTORY VALIDATION =====")

    print("Selection period: 2020-2021")
    print("Inventory records:", len(recent))
    print("Matched records:", matched_records)
    print("Invalid date records:", invalid_records)
    print("Missing state codes:", missing_state_codes)
    print("State mismatches:", state_mismatches)

    print(
        "Eligible districts:",
        len(eligible)
    )

    print("\n===== SELECTED DISTRICTS =====")

    print(selected.to_string(index=False))

    print("\n===== STATE COVERAGE =====")

    print(
        selected["state"]
        .value_counts()
        .to_string()
    )

    print("\n===== FINAL SUMMARY =====")

    print("Selected districts:", len(selected))

    print(
        "States and territories:",
        selected["state"].nunique()
    )

    print(
        "Maximum districts per state:",
        selected["state"].value_counts().max()
    )

    print(
        "Potential daily observations:",
        len(selected) * 1461
    )

    print("\nDataset saved:")
    print(OUTPUT_PATH)

    print("\nExisting models unchanged.")


if __name__ == "__main__":
    main()