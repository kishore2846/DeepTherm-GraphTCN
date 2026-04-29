import os
import pandas as pd
from src.config import DATA_PATH


def load_sample_file():

    files = [f for f in os.listdir(DATA_PATH) if f.endswith(".parquet")]

    print("Total parquet files:", len(files))

    sample_file = os.path.join(DATA_PATH, files[0])

    df = pd.read_parquet(sample_file)

    print("\nLoaded File:", files[0])
    print("Shape:", df.shape)

    return df


if __name__ == "__main__":

    df = load_sample_file()

    print("\nColumns Preview:")
    print(df.columns[:20])

    print("\nFirst rows:")
    print(df.head())