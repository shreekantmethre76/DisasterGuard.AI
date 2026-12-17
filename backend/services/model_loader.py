import joblib
import numpy as np
import pandas as pd

from backend.utils.config import (
    DISASTER_TYPES,
    MODEL_PATHS
)


class ModelLoader:

    def __init__(self):

        self.models = {}
        self.features = {}

    def load_all_models(self):

        print("\nLoading DisasterGuard AI models...\n")

        for disaster in DISASTER_TYPES:

            model_path = MODEL_PATHS[disaster]["model"]
            features_path = MODEL_PATHS[disaster]["features"]

            if not model_path.exists():
                raise FileNotFoundError(model_path)

            if not features_path.exists():
                raise FileNotFoundError(features_path)

            model = joblib.load(model_path)

            features = list(
                joblib.load(features_path)
            )

            if model.n_features_in_ != len(features):
                raise ValueError(
                    f"{disaster}: Feature count mismatch"
                )

            if list(model.feature_names_in_) != features:
                raise ValueError(
                    f"{disaster}: Feature order mismatch"
                )

            self.models[disaster] = model
            self.features[disaster] = features

            print(
                f"{disaster.upper()}: "
                f"Loaded successfully "
                f"({len(features)} features)"
            )

        print(
            f"\nTotal models loaded: "
            f"{len(self.models)}/{len(DISASTER_TYPES)}"
        )

    def get_model(self, disaster):

        if disaster not in self.models:
            raise ValueError(
                f"Model unavailable: {disaster}"
            )

        return self.models[disaster]

    def get_features(self, disaster):

        if disaster not in self.features:
            raise ValueError(
                f"Features unavailable: {disaster}"
            )

        return self.features[disaster]

    def predict(self, disaster, input_data):

        model = self.get_model(disaster)
        features = self.get_features(disaster)

        # Validate required features
        missing_features = [
            feature
            for feature in features
            if feature not in input_data
        ]

        if missing_features:
            raise ValueError(
                f"Missing features: {missing_features}"
            )

        # Maintain original training feature order
        input_df = pd.DataFrame(
            [[input_data[f] for f in features]],
            columns=features
        ).astype(float)

        # Reject missing or invalid numerical inputs
        if not np.isfinite(input_df.to_numpy()).all():
            raise ValueError(
                "Input contains missing or infinite values"
            )

        prediction = model.predict(input_df)[0]

        scores = model.predict_proba(input_df)[0]

        return {
            "disaster": disaster,

            "predicted_class": int(prediction),

            "model_score": float(
                scores[
                    list(model.classes_).index(prediction)
                ]
            ),

            "class_scores": {
                str(int(cls)): float(score)
                for cls, score in zip(
                    model.classes_,
                    scores
                )
            }
        }

    def get_model_status(self):

        return {
            disaster: {
                "loaded": disaster in self.models,

                "algorithm": (
                    type(self.models[disaster]).__name__
                    if disaster in self.models
                    else None
                ),

                "feature_count": len(
                    self.features.get(disaster, [])
                )
            }

            for disaster in DISASTER_TYPES
        }


# Shared model loader instance
model_loader = ModelLoader()
