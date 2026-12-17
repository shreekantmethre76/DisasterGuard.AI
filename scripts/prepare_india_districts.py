
import json
import math
import pandas as pd

from pathlib import Path

from shapely.geometry import shape

from shapely.validation import make_valid


BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_PATH = (
    BASE_DIR
    / "datasets"
    / "raw"
    / "geography"
    / "india_districts.geojson"
)

OUTPUT_PATH = (
    BASE_DIR
    / "datasets"
    / "config"
    / "india_district_monitoring_locations.csv"
)


def clean_text(value):

    if value is None:
        return ""

    return str(value).strip()


def clean_code(value):

    try:

        number = float(value)

        if (
            math.isfinite(number)
            and number > 0
            and number.is_integer()
        ):

            return str(int(number))

    except (ValueError, TypeError):

        pass

    return ""


def get_polygon(geometry):

    if geometry.geom_type == "Polygon":

        return geometry

    if geometry.geom_type == "MultiPolygon":

        return geometry

    if geometry.geom_type == "GeometryCollection":

        polygons = []

        for item in geometry.geoms:

            if item.geom_type == "Polygon":

                polygons.append(item)

            elif item.geom_type == "MultiPolygon":

                polygons.extend(item.geoms)

        if polygons:

            from shapely.ops import unary_union

            return unary_union(polygons)

    raise ValueError(
        "No usable polygon geometry."
    )


def prepare_districts():

    print("=" * 65)
    print("DISASTERGUARD AI - INDIA DISTRICT PREPARATION")
    print("=" * 65)

    if not INPUT_PATH.exists():

        raise FileNotFoundError(INPUT_PATH)

    print("\nLoading district GeoJSON...")

    with INPUT_PATH.open(
        encoding="utf-8"
    ) as file:

        data = json.load(file)

    if data.get("type") != "FeatureCollection":

        raise ValueError(
            "Expected a GeoJSON FeatureCollection."
        )

    features = data["features"]

    print("Source records:", len(features))

    records = []

    errors = []

    repaired_geometries = 0

    for index, feature in enumerate(
        features,
        start=1
    ):

        properties = feature.get("properties") or {}

        district_name = clean_text(
            properties.get("dtname")
        )

        updated_name = clean_text(
            properties.get("New_Name")
        )

        state_name = clean_text(
            properties.get("stname")
        )

        district_code = clean_code(
            properties.get("dist_lgd")
        )

        state_code = clean_code(
            properties.get("state_lgd")
        )

        source_id = clean_text(
            properties.get("OBJECTID")
        )

        try:

            if not district_name or not state_name:

                raise ValueError(
                    "Missing district or state name."
                )

            geometry = shape(feature["geometry"])

            if geometry.is_empty:

                raise ValueError(
                    "Empty district geometry."
                )

            if not geometry.is_valid:

                geometry = make_valid(geometry)

                repaired_geometries += 1

            geometry = get_polygon(geometry)

            if geometry.is_empty or not geometry.is_valid:

                raise ValueError(
                    "Unusable district geometry."
                )

            point = geometry.representative_point()

            latitude = float(point.y)

            longitude = float(point.x)

            if not (
                math.isfinite(latitude)
                and math.isfinite(longitude)
            ):

                raise ValueError(
                    "Invalid coordinates."
                )

            if not (
                6 <= latitude <= 38
                and 68 <= longitude <= 98
            ):

                raise ValueError(
                    "Coordinates outside monitoring bounds."
                )

            if not geometry.covers(point):

                raise ValueError(
                    "Point outside district boundary."
                )

            records.append({

                "location_id":
                    f"DIST{index:04d}",

                "location_name":
                    district_name,

                "updated_district_name":
                    updated_name,

                "state":
                    state_name,

                "district_lgd_code":
                    district_code,

                "state_lgd_code":
                    state_code,

                "source_object_id":
                    source_id,

                "latitude":
                    latitude,

                "longitude":
                    longitude,

                "region":
                    state_name,

                "terrain_type":
                    "Unclassified",

                "monitor_flood":
                    1,

                "monitor_landslide":
                    1,

                "monitor_cyclone":
                    1,

                "coordinate_method":
                    "representative_point",

                "source":
                    "Bharatlas LGD Districts"

            })

        except Exception as error:

            errors.append({

                "record": index,

                "district": district_name,

                "state": state_name,

                "error": str(error)

            })

        if index % 100 == 0:

            print(
                f"Processed {index}/{len(features)}"
            )

    if not records:

        raise RuntimeError(
            "No valid district records generated."
        )

    df = pd.DataFrame(records)

    df = df.sort_values(

        ["state", "location_name"]

    ).reset_index(drop=True)

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_csv(
        OUTPUT_PATH,
        index=False
    )

    valid_codes = df[
        df["district_lgd_code"] != ""
    ]

    duplicate_codes = valid_codes[

        valid_codes["district_lgd_code"]
        .duplicated(keep=False)

    ]

    duplicate_names = df[

        df.duplicated(

            subset=["state", "location_name"],

            keep=False

        )

    ]

    print("\n" + "=" * 65)
    print("DISTRICT DATASET SUMMARY")
    print("=" * 65)

    print("Source records:", len(features))

    print("Generated monitoring points:", len(df))

    print("Failed records:", len(errors))

    print("Repaired geometries:", repaired_geometries)

    print(
        "States and territories:",
        df["state"].nunique()
    )

    print(
        "Missing district LGD codes:",
        df["district_lgd_code"].eq("").sum()
    )

    print(
        "Unique valid district LGD codes:",
        valid_codes["district_lgd_code"].nunique()
    )

    print(
        "Rows with duplicate district LGD codes:",
        len(duplicate_codes)
    )

    print(
        "Rows with duplicate district names:",
        len(duplicate_names)
    )

    print("\nSTATE-WISE DISTRICT DISTRIBUTION:")

    distribution = (

        df.groupby("state")
        .size()
        .sort_index()

    )

    print(distribution.to_string())

    print("\nSAMPLE MONITORING LOCATIONS:")

    print(

        df[[

            "location_id",

            "location_name",

            "state",

            "latitude",

            "longitude"

        ]].head(10).to_string(index=False)

    )

    if not duplicate_codes.empty:

        print("\nDUPLICATE LGD CODE WARNING:")

        print(

            duplicate_codes[[

                "location_name",

                "state",

                "district_lgd_code"

            ]].to_string(index=False)

        )

    if not duplicate_names.empty:

        print("\nDUPLICATE DISTRICT NAME WARNING:")

        print(

            duplicate_names[[

                "location_name",

                "state",

                "district_lgd_code"

            ]].to_string(index=False)

        )

    if errors:

        print("\nFAILED RECORDS:")

        print(json.dumps(errors, indent=4))

    print("\nDataset saved to:")

    print(OUTPUT_PATH)

    print("\nDISTRICT PREPARATION COMPLETED")


if __name__ == "__main__":

    prepare_districts()
