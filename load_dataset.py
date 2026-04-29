import pandas as pd
import pickle
import os

DATA_PATH = "DeepTherm"

def load_parquet_example():

    files = [f for f in os.listdir(DATA_PATH) if f.endswith(".parquet")]

    print("Total parquet files:", len(files))

    sample_file = os.path.join(DATA_PATH, files[0])

    df = pd.read_parquet(sample_file)

    print("\nSample File:", files[0])
    print("Shape:", df.shape)
    print(df.head())

    return df


def load_pickle():

    with open("train_cycles.pkl", "rb") as f:
        train_cycles = pickle.load(f)

    with open("test_cycles.pkl", "rb") as f:
        test_cycles = pickle.load(f)

    print("\nTrain cycles:", len(train_cycles))
    print("Test cycles:", len(test_cycles))

    return train_cycles, test_cycles


if __name__ == "__main__":

    df = load_parquet_example()

    train_cycles, test_cycles = load_pickle()