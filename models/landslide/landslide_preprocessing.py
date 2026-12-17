import numpy as np
import pandas as pd

def add_advanced_landslide_features(df):

    df = df.copy()

    epsilon = 1e-6

    # Recent rainfall concentration
    df["recent_rainfall_ratio"] = (
        df["rainfall_3d"] /
        (df["rainfall_15d"] + epsilon)
    )

    # Recent rainfall intensity change
    df["rainfall_acceleration"] = (
        df["rainfall_3d"] / 3
        - (df["rainfall_7d"] - df["rainfall_3d"]) / 4
    )

    # Rainfall during days 8–15 before the event
    df["antecedent_rainfall"] = (
        df["rainfall_15d"] - df["rainfall_7d"]
    )

    # Recent soil moisture change
    df["soil_moisture_change"] = (
        df["soil_moisture_1d"]
        - df["soil_moisture_15d"]
    )

    # Rainfall and slope interaction
    df["rainfall_slope_interaction"] = (
        df["rainfall_7d"] * df["slope_degree"]
    )

    # Soil moisture and slope interaction
    df["moisture_slope_interaction"] = (
        df["soil_moisture_7d"] * df["slope_degree"]
    )

    # Rainfall and terrain ruggedness interaction
    df["rainfall_relief_interaction"] = (
        df["rainfall_7d"] * df["local_relief_m"]
    )

    return df
