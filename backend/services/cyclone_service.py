
import math
import pandas as pd

from backend.utils.config import DATASET_DIR
from backend.services.model_loader import model_loader


class CycloneService:

    INTENSITY_LABELS = {
        0: "Wind speed below 34 knots",
        1: "Wind speed 34 to below 64 knots",
        2: "Wind speed 64 to below 96 knots",
        3: "Wind speed 96 knots and above"
    }

    SOURCE = "Local historical cyclone dataset (IBTrACS-style)"

    def __init__(self):

        self.dataset_path = (
            DATASET_DIR
            / "raw"
            / "cyclone"
            / "cyclone_north_indian_ocean_clean.csv"
        )

        self.data = None

    def load_cyclone_data(self):

        if not self.dataset_path.exists():

            raise FileNotFoundError(
                f"Cyclone dataset not found: "
                f"{self.dataset_path}"
            )

        df = pd.read_csv(
            self.dataset_path,
            low_memory=False
        )

        required_columns = [
            "SID",
            "SEASON",
            "NAME",
            "ISO_TIME",
            "NATURE",
            "LAT",
            "LON",
            "WMO_WIND",
            "WMO_PRES"
        ]

        missing_columns = [
            column for column in required_columns
            if column not in df.columns
        ]

        if missing_columns:

            raise ValueError(
                f"Missing cyclone columns: "
                f"{missing_columns}"
            )

        df["ISO_TIME"] = pd.to_datetime(
            df["ISO_TIME"],
            utc=True,
            errors="coerce"
        )

        numeric_columns = [
            "LAT",
            "LON",
            "SEASON",
            "WMO_WIND",
            "WMO_PRES"
        ]

        for column in numeric_columns:

            df[column] = pd.to_numeric(
                df[column],
                errors="coerce"
            )

        df = df.dropna(
            subset=[
                "SID",
                "ISO_TIME",
                "LAT",
                "LON",
                "SEASON"
            ]
        )

        df = df.sort_values(
            ["SID", "ISO_TIME"]
        ).reset_index(drop=True)

        self.data = df

        return df

    def get_data(self):

        if self.data is None:
            self.load_cyclone_data()

        return self.data

    def get_data_status(self):

        df = self.get_data()

        valid = df.dropna(
            subset=["WMO_WIND", "WMO_PRES"]
        )

        return {
            "source": self.SOURCE,

            "total_observations": len(df),

            "total_cyclone_systems": int(
                df["SID"].nunique()
            ),

            "first_observation": (
                df["ISO_TIME"].min().isoformat()
            ),

            "latest_observation": (
                df["ISO_TIME"].max().isoformat()
            ),

            "valid_intensity_observations": len(valid),

            "latest_complete_intensity_observation": (
                valid["ISO_TIME"].max().isoformat()
                if not valid.empty
                else None
            ),

            "live_data": False
        }

    def get_cyclone_systems(
        self,
        season=None,
        limit=10
    ):

        df = self.get_data().copy()

        if season is not None:

            df = df[df["SEASON"] == season]

        systems = df.groupby("SID").agg(
            name=("NAME", "last"),
            season=("SEASON", "last"),
            observations=("SID", "size"),
            wind_available=("WMO_WIND", "count"),
            pressure_available=("WMO_PRES", "count"),
            first_observation=("ISO_TIME", "min"),
            last_observation=("ISO_TIME", "max")
        )

        systems = systems.sort_values(
            "last_observation",
            ascending=False
        ).head(limit)

        results = []

        for sid, row in systems.iterrows():

            results.append({
                "cyclone_id": str(sid),
                "name": str(row["name"]),
                "season": int(row["season"]),
                "observations": int(
                    row["observations"]
                ),
                "wind_available": int(
                    row["wind_available"]
                ),
                "pressure_available": int(
                    row["pressure_available"]
                ),
                "first_observation": (
                    row["first_observation"].isoformat()
                ),
                "last_observation": (
                    row["last_observation"].isoformat()
                )
            })

        return results

    def get_cyclone_track(self, cyclone_id):

        df = self.get_data()

        track = df[
            df["SID"] == cyclone_id
        ].copy()

        if track.empty:

            raise ValueError(
                f"Cyclone not found: {cyclone_id}"
            )

        return track.sort_values(
            "ISO_TIME"
        ).reset_index(drop=True)

    def get_intensity_class(self, wind):

        if wind is None or pd.isna(wind):
            return None

        wind = float(wind)

        if not math.isfinite(wind) or wind < 0:
            return None

        if wind < 34:
            return 0

        elif wind < 64:
            return 1

        elif wind < 96:
            return 2

        return 3

    def extract_features(self, cyclone_id):

        track = self.get_cyclone_track(
            cyclone_id
        )

        # Reproduce the original training preprocessing.
        # Remove records without wind measurements first.

        track = track.dropna(
            subset=["WMO_WIND"]
        ).copy()

        track["month"] = (
            track["ISO_TIME"].dt.month
        )

        track["hour"] = (
            track["ISO_TIME"].dt.hour
        )

        track["previous_wind"] = (
            track.groupby("SID")["WMO_WIND"]
            .shift(1)
        )

        track["previous_pressure"] = (
            track.groupby("SID")["WMO_PRES"]
            .shift(1)
        )

        # Match the original notebook's filtering order.

        track = track.dropna(
            subset=["previous_wind"]
        ).copy()

        track["wind_two_steps_ago"] = (
            track.groupby("SID")["WMO_WIND"]
            .shift(2)
        )

        track["previous_wind_change"] = (
            track["previous_wind"]
            - track["wind_two_steps_ago"]
        )

        track = track.dropna(
            subset=["wind_two_steps_ago"]
        ).copy()

        return track.reset_index(drop=True)

    def predict_cyclone(self, observation):

        required_features = (
            model_loader.get_features("cyclone")
        )

        features = {}

        for feature in required_features:

            value = observation[feature]

            if pd.isna(value):

                raise ValueError(
                    f"Missing model feature: {feature}"
                )

            value = float(value)

            if not math.isfinite(value):

                raise ValueError(
                    f"Invalid model feature: {feature}"
                )

            features[feature] = value

        prediction = model_loader.predict(
            "cyclone",
            features
        )

        predicted_class = prediction[
            "predicted_class"
        ]

        observed_class = self.get_intensity_class(
            observation["WMO_WIND"]
        )

        return {
            "cyclone_id": str(observation["SID"]),

            "name": str(observation["NAME"]),

            "observation_time": (
                observation["ISO_TIME"].isoformat()
            ),

            "location": {
                "latitude": float(observation["LAT"]),
                "longitude": float(observation["LON"])
            },

            "input_features": features,

            "observed": {
                "wind_speed_knots": float(
                    observation["WMO_WIND"]
                ),

                "central_pressure_hpa": (
                    float(observation["WMO_PRES"])
                    if pd.notna(observation["WMO_PRES"])
                    else None
                ),

                "class": observed_class,

                "label": self.INTENSITY_LABELS.get(
                    observed_class
                )
            },

            "prediction": {
                "class": predicted_class,

                "label": self.INTENSITY_LABELS[
                    predicted_class
                ],

                "model_score": prediction["model_score"],

                "class_scores": prediction["class_scores"]
            },

            "correct_classification": (
                predicted_class == observed_class
                if observed_class is not None
                else None
            ),

            "model": "XGBoost",

            "source": self.SOURCE,

            "live_data": False,

            "disclaimer": (
                "Experimental classification of a "
                "historical cyclone observation. "
                "Not a live cyclone warning or "
                "future cyclone forecast."
            )
        }

    def analyze_cyclone(self, cyclone_id):

        original_track = self.get_cyclone_track(
            cyclone_id
        )

        track = self.extract_features(
            cyclone_id
        )

        results = []
        skipped = []

        for _, observation in track.iterrows():

            try:

                result = self.predict_cyclone(
                    observation
                )

                results.append(result)

            except (ValueError, TypeError, KeyError) as error:

                skipped.append({
                    "observation_time": (
                        observation["ISO_TIME"].isoformat()
                    ),
                    "reason": str(error)
                })

        evaluated = [
            result for result in results
            if result["correct_classification"] is not None
        ]

        correct = sum(
            result["correct_classification"]
            for result in evaluated
        )

        accuracy = (
            correct / len(evaluated)
            if evaluated
            else None
        )

        return {
            "disaster": "cyclone",

            "cyclone_id": cyclone_id,

            "name": str(
                original_track["NAME"].iloc[-1]
            ),

            "source": self.SOURCE,

            "live_data": False,

            "status": (
                "completed"
                if results
                else "insufficient_intensity_data"
            ),

            "summary": {
                "total_track_observations": len(
                    original_track
                ),

                "feature_rows": len(track),

                "rows_excluded_by_preprocessing": (
                    len(original_track) - len(track)
                ),

                "observations_analyzed": len(results),

                "observations_skipped": len(skipped),

                "observations_evaluated": len(evaluated),

                "correct_classifications": correct,

                "sample_accuracy": accuracy
            },

            "observations": results,

            "skipped_observations": skipped,

            "disclaimer": (
                "Historical integration test. "
                "The storm may have been included "
                "in model training. Sample accuracy "
                "is not independent model validation."
            )
        }


# Shared cyclone service instance
cyclone_service = CycloneService()
