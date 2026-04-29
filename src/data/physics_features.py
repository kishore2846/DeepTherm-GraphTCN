import pandas as pd
import numpy as np

from src.data.extract_cells import extract_surface_temperatures
from src.data.load_data import load_sample_file


def create_physics_features(surface_df, raw_df):

    features = {}

    # ------------------------------------------------
    # Pack average temperature (paper approximation)
    # ------------------------------------------------

    T_pack_avg = surface_df.mean(axis=1)

    # ------------------------------------------------
    # Cell-level physics features
    # ------------------------------------------------

    for cell in surface_df.columns:

        Ts = surface_df[cell]

        # Temperature change rate (dT/dt)
        dTs_dt = np.gradient(Ts)

        # Rolling average temperature
        T_avg = Ts.rolling(window=5).mean()

        # Thermal gradient feature
        thermal_grad = Ts - T_avg

        features[cell + "_Ts"] = Ts
        features[cell + "_dTs_dt"] = dTs_dt
        features[cell + "_Tavg"] = T_avg
        features[cell + "_grad"] = thermal_grad

    # ------------------------------------------------
    # Drive cycle electrical features
    # ------------------------------------------------

    current = raw_df["Current_Actual_Battery [A]"]
    voltage = raw_df["Voltage_Actual_Battery [V]"]

    power = voltage * current

    heat_generation = current ** 2

    dI_dt = np.gradient(current)

    features["current"] = current
    features["voltage"] = voltage
    features["power"] = power
    features["heat_generation"] = heat_generation
    features["dI_dt"] = dI_dt

    # ------------------------------------------------
    # Pack average temperature feature
    # ------------------------------------------------

    features["pack_avg_temp"] = T_pack_avg

    # ------------------------------------------------
    # Create dataframe
    # ------------------------------------------------

    feature_df = pd.DataFrame(features)

    feature_df = feature_df.dropna()

    print("\nPhysics + Drive Cycle Features Created")
    print("Shape:", feature_df.shape)

    return feature_df


if __name__ == "__main__":

    df = load_sample_file()

    surface_df = extract_surface_temperatures(df)

    physics_df = create_physics_features(surface_df, df)

    print("\nPreview:")
    print(physics_df.head())