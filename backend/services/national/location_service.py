
import os
import pandas as pd

from pathlib import Path
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[3]

load_dotenv(BASE_DIR / ".env")


class NationalLocationService:

    BASE_DIR = BASE_DIR

    DATASET_PATHS = {

        "testing": (
            BASE_DIR
            / "datasets"
            / "config"
            / "india_monitoring_locations.csv"
        ),

        "district": (
            BASE_DIR
            / "datasets"
            / "config"
            / "india_district_monitoring_locations.csv"
        )

    }

    REQUIRED_COLUMNS = [

        "location_id",
        "location_name",
        "state",
        "latitude",
        "longitude",
        "region",
        "terrain_type",
        "monitor_flood",
        "monitor_landslide",
        "monitor_cyclone"

    ]

    DISASTER_COLUMNS = {

        "flood": "monitor_flood",

        "landslide": "monitor_landslide",

        "cyclone": "monitor_cyclone"

    }

    def __init__(self, mode=None):

        self.mode = self.validate_mode(

            mode or os.getenv(
                "NATIONAL_MONITORING_MODE",
                "testing"
            )

        )

        self.locations = {}

    @staticmethod
    def validate_mode(mode):

        mode = str(mode).strip().lower()

        if mode not in ["testing", "district"]:

            raise ValueError(
                "Monitoring mode must be "
                "'testing' or 'district'."
            )

        return mode

    def get_mode(self, mode=None):

        return self.validate_mode(

            mode if mode is not None else self.mode

        )

    def load_locations(self, mode=None):

        mode = self.get_mode(mode)

        if mode in self.locations:

            return self.locations[mode].copy()

        dataset_path = self.DATASET_PATHS[mode]

        if not dataset_path.exists():

            raise FileNotFoundError(dataset_path)

        df = pd.read_csv(

            dataset_path,

            dtype={

                "location_id": str,

                "district_lgd_code": str,

                "state_lgd_code": str,

                "source_object_id": str

            }

        )

        missing_columns = [

            column

            for column in self.REQUIRED_COLUMNS

            if column not in df.columns

        ]

        if missing_columns:

            raise ValueError(
                f"Missing columns: {missing_columns}"
            )

        if df.empty:

            raise ValueError(
                "Monitoring dataset is empty."
            )

        if df[self.REQUIRED_COLUMNS].isna().any().any():

            raise ValueError(
                "Required columns contain missing values."
            )

        for column in [

            "location_id",
            "location_name",
            "state",
            "region",
            "terrain_type"

        ]:

            df[column] = (
                df[column].astype(str).str.strip()
            )

            if df[column].eq("").any():

                raise ValueError(
                    f"Empty values in {column}"
                )

        if df["location_id"].duplicated().any():

            raise ValueError(
                "Duplicate location IDs."
            )

        if df.duplicated(
            ["state", "location_name"]
        ).any():

            raise ValueError(
                "Duplicate locations within states."
            )

        df["latitude"] = pd.to_numeric(

            df["latitude"],
            errors="raise"

        )

        df["longitude"] = pd.to_numeric(

            df["longitude"],
            errors="raise"

        )

        if not df["latitude"].between(6, 38).all():

            raise ValueError(
                "Invalid latitude values."
            )

        if not df["longitude"].between(68, 98).all():

            raise ValueError(
                "Invalid longitude values."
            )

        for column in self.DISASTER_COLUMNS.values():

            df[column] = pd.to_numeric(

                df[column],
                errors="raise"

            )

            if not df[column].isin([0, 1]).all():

                raise ValueError(
                    f"Invalid monitoring flag: {column}"
                )

            df[column] = df[column].astype(int)

        if mode == "district":

            if "district_lgd_code" not in df.columns:

                raise ValueError(
                    "District LGD column missing."
                )

            codes = df[
                "district_lgd_code"
            ].dropna()

            if codes.duplicated().any():

                raise ValueError(
                    "Duplicate district LGD codes."
                )

        self.locations[mode] = df

        return df.copy()

    @staticmethod
    def to_records(df):

        # Convert missing optional values to None
        # for JSON compatibility.

        clean_df = df.astype(object).where(

            pd.notna(df),

            None

        )

        return clean_df.to_dict(
            orient="records"
        )

    def get_all_locations(self, mode=None):

        df = self.load_locations(mode)

        return self.to_records(df)

    def get_locations_by_disaster(
        self,
        disaster_type,
        mode=None
    ):

        disaster_type = (
            disaster_type.strip().lower()
        )

        if disaster_type == "earthquake":

            return self.get_all_locations(mode)

        if disaster_type not in self.DISASTER_COLUMNS:

            raise ValueError(
                f"Unsupported disaster: {disaster_type}"
            )

        df = self.load_locations(mode)

        column = self.DISASTER_COLUMNS[
            disaster_type
        ]

        return self.to_records(

            df[df[column] == 1]

        )

    def get_locations_by_state(
        self,
        state,
        mode=None
    ):

        df = self.load_locations(mode)

        selected = df[

            df["state"].str.casefold()

            == state.strip().casefold()

        ]

        return self.to_records(selected)

    def get_locations_by_region(
        self,
        region,
        mode=None
    ):

        df = self.load_locations(mode)

        selected = df[

            df["region"].str.casefold()

            == region.strip().casefold()

        ]

        return self.to_records(selected)

    def get_location(
        self,
        location_id,
        mode=None
    ):

        df = self.load_locations(mode)

        selected = df[

            df["location_id"] == location_id

        ]

        if selected.empty:

            raise ValueError(
                f"Location not found: {location_id}"
            )

        return self.to_records(selected)[0]

    def get_states(self, mode=None):

        df = self.load_locations(mode)

        return sorted(

            df["state"].unique().tolist()

        )

    def search_locations(
        self,
        query,
        mode=None,
        limit=20
    ):

        query = str(query).strip()

        if not query:

            return []

        if not 1 <= limit <= 100:

            raise ValueError(
                "Search limit must be between 1 and 100."
            )

        df = self.load_locations(mode)

        selected = df[

            df["location_name"].str.contains(

                query,
                case=False,
                regex=False

            )

            |

            df["state"].str.contains(

                query,
                case=False,
                regex=False

            )

        ]

        return self.to_records(

            selected.head(limit)

        )

    def get_monitoring_summary(self, mode=None):

        mode = self.get_mode(mode)

        df = self.load_locations(mode)

        missing_codes = None

        if mode == "district":

            missing_codes = int(

                df["district_lgd_code"].isna().sum()

            )

        return {

            "country": "India",

            "monitoring_mode": mode,

            "total_monitoring_locations": len(df),

            "states_and_territories": int(
                df["state"].nunique()
            ),

            "total_regions": int(
                df["region"].nunique()
            ),

            "flood_monitoring_locations": int(
                df["monitor_flood"].sum()
            ),

            "landslide_monitoring_locations": int(
                df["monitor_landslide"].sum()
            ),

            "cyclone_monitoring_locations": int(
                df["monitor_cyclone"].sum()
            ),

            "earthquake_monitoring": (
                "National regional event monitoring"
            ),

            "missing_district_lgd_codes": missing_codes,

            "state_distribution": {

                str(state): int(count)

                for state, count in
                df["state"].value_counts().items()

            },

            "region_distribution": {

                str(region): int(count)

                for region, count in
                df["region"].value_counts().items()

            },

            "coverage_type": (

                "District representative points"

                if mode == "district"

                else "Selected monitoring locations"

            ),

            "nationwide_complete_coverage": False

        }


# Retain testing mode for existing weather service
# until district API usage controls are implemented.

national_location_service = NationalLocationService(
    mode="testing"
)

# Expanded district monitoring service.

district_location_service = NationalLocationService(
    mode="district"
)
