import numpy as np

from src.data.load_data import load_sample_file
from src.data.extract_cells import extract_surface_temperatures
from src.data.physics_features import create_physics_features


def build_graph_dataset():

    df = load_sample_file()

    surface_df = extract_surface_temperatures(df)

    physics_df = create_physics_features(surface_df, df)

    # ------------------------------------------------
    # Separate cell features from drive-cycle features
    # ------------------------------------------------

    cell_features = []

    for cell in surface_df.columns:

        cell_features.append(
            physics_df[
                [
                    f"{cell}_Ts",
                    f"{cell}_dTs_dt",
                    f"{cell}_Tavg",
                    f"{cell}_grad"
                ]
            ].values
        )

    cell_features = np.stack(cell_features, axis=1)

    # shape → (time , cells , features)

    # ------------------------------------------------
    # Drive-cycle features
    # ------------------------------------------------

    drive_features = physics_df[
        [
            "current",
            "voltage",
            "power",
            "heat_generation",
            "dI_dt",
            "pack_avg_temp"
        ]
    ].values

    # shape → (time , 6)

    # ------------------------------------------------
    # Sliding windows
    # ------------------------------------------------

    window_size = 300

    graph_windows = []
    drive_windows = []

    for i in range(len(cell_features) - window_size):

        graph_windows.append(
            cell_features[i : i + window_size]
        )

        drive_windows.append(
            drive_features[i : i + window_size]
        )

    graph_windows = np.array(graph_windows)
    drive_windows = np.array(drive_windows)

    print("\nGraph Dataset Created")

    print("Graph shape:", graph_windows.shape)

    print("Drive feature shape:", drive_windows.shape)

    print("\nExample graph sample:", graph_windows[0].shape)

    print("Example drive sample:", drive_windows[0].shape)

    return graph_windows, drive_windows


if __name__ == "__main__":

    graph_data, drive_data = build_graph_dataset()