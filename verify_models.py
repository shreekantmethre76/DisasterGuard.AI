import joblib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "models"

disasters = [
    "flood",
    "earthquake",
    "cyclone",
    "landslide"
]

loaded_models = {}
loaded_features = {}

print("=" * 55)
print("       DISASTERGUARD AI - MODEL VERIFICATION")
print("=" * 55)

for disaster in disasters:

    try:

        model_path = (
            MODEL_DIR / disaster /
            f"{disaster}_xgboost.pkl"
        )

        features_path = (
            MODEL_DIR / disaster /
            f"{disaster}_features.pkl"
        )

        model = joblib.load(model_path)
        features = list(joblib.load(features_path))

        assert model.n_features_in_ == len(features)

        if model.feature_names_in_ is not None:
            assert list(model.feature_names_in_) == features

        loaded_models[disaster] = model
        loaded_features[disaster] = features

        print(f"\n{disaster.upper()} MODEL")
        print("Status: LOADED SUCCESSFULLY")
        print("Algorithm:", type(model).__name__)
        print("Total features:", len(features))
        print("Classes:", model.classes_)
        print("Feature names:", features)

    except Exception as e:

        print(f"\n{disaster.upper()} MODEL")
        print("Status: FAILED")
        print("Error:", str(e))

print("\n" + "=" * 55)

print(
    f"Successfully loaded models: "
    f"{len(loaded_models)}/4"
)

if len(loaded_models) == 4:
    print("ALL FOUR MODELS ARE READY FOR INTEGRATION!")
else:
    print("Some models require attention.")

print("=" * 55)