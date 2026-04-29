import numpy as np

from src.data.physics_features import create_physics_features
from src.data.extract_cells import extract_surface_temperatures
from src.data.load_data import load_sample_file
from src.config import WINDOW_SIZE


def create_sliding_windows(feature_df):

    data = feature_df.values

    windows = []

    for i in range(len(data) - WINDOW_SIZE):

        window = data[i:i + WINDOW_SIZE]

        windows.append(window)

    windows = np.array(windows)

    print("\nSliding Window Dataset Created")
    print("Shape:", windows.shape)

    return windows


if __name__ == "__main__":

    df = load_sample_file()

    surface_df = extract_surface_temperatures(df)

    physics_df = create_physics_features(surface_df)

    windows = create_sliding_windows(physics_df)

    print("\nExample Window Shape:", windows[0].shape)