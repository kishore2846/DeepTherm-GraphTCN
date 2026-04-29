import pandas as pd
from src.data.load_data import load_sample_file


def extract_surface_temperatures(df):

    surface_cells = {}

    for p in range(1, 4):
        for s in range(1, 13):

            top_col = f"Temperature_Cell_Top_P{p}S{s} [degC]"
            bottom_col = f"Temperature_Cell_Bottom_P{p}S{s} [degC]"

            if top_col in df.columns and bottom_col in df.columns:

                cell_name = f"Cell_P{p}S{s}"

                surface_temp = (df[top_col] + df[bottom_col]) / 2

                # remove unrealistic temperatures
                surface_temp = surface_temp.clip(lower=0, upper=80)

                surface_cells[cell_name] = surface_temp

    surface_df = pd.DataFrame(surface_cells)

    print("\nSurface Temperature Dataset Created")
    print("Shape:", surface_df.shape)

    return surface_df


if __name__ == "__main__":

    df = load_sample_file()

    surface_df = extract_surface_temperatures(df)

    print("\nPreview:")
    print(surface_df.head())