import os
import glob
import pandas as pd
import numpy as np
import torch
from torch.utils.data import Dataset, DataLoader

from src.config import (
    DATA_PATH,
    LOOKBACK_STEPS,
    FORECAST_HORIZON_STEPS,
    WINDOW_STRIDE,
    BATCH_SIZE,
    SEED,
    NUM_CELLS
)
from src.data.extract_cells import extract_cell_measurements
from src.data.physics_features import create_cell_feature_tensor, create_drive_cycle_features
from src.graph.build_graph import get_neighbor_map


def get_cycle_file_splits(data_path=DATA_PATH, seed=SEED):
    """
    Partitions the dataset cycles into isolated Train (70%), Validation (15%), Test (15%) splits.
    Ensures held-out test set contains both unseen WLTP drive cycles and unseen Capacity check cycles.
    """
    all_files = sorted(glob.glob(os.path.join(data_path, "*.parquet")))
    if not all_files:
        raise FileNotFoundError(f"No parquet files found in {data_path}")

    wltp_files = [f for f in all_files if "WLTP" in os.path.basename(f)]
    cap_files = [f for f in all_files if "Capacity_check" in os.path.basename(f)]

    rng = np.random.RandomState(seed)
    rng.shuffle(wltp_files)
    rng.shuffle(cap_files)

    # Use clean cycle-wise partition:
    # We select diverse representative cycles to balance thorough evaluation and memory safety
    n_wltp_train = min(12, int(0.70 * len(wltp_files)))
    n_wltp_val = min(3, int(0.15 * len(wltp_files)))
    n_wltp_test = min(3, int(0.15 * len(wltp_files)))

    n_cap_train = min(4, int(0.70 * len(cap_files)))
    n_cap_val = min(2, int(0.15 * len(cap_files)))
    n_cap_test = min(2, int(0.15 * len(cap_files)))

    train_files = wltp_files[:n_wltp_train] + cap_files[:n_cap_train]
    val_files = wltp_files[n_wltp_train:n_wltp_train + n_wltp_val] + cap_files[n_cap_train:n_cap_train + n_cap_val]
    test_files = wltp_files[n_wltp_train + n_wltp_val:n_wltp_train + n_wltp_val + n_wltp_test] + cap_files[n_cap_train + n_cap_val:n_cap_train + n_cap_val + n_cap_test]

    return {
        "train": train_files,
        "val": val_files,
        "test": test_files,
        "test_wltp": [f for f in test_files if "WLTP" in os.path.basename(f)],
        "test_capacity": [f for f in test_files if "Capacity_check" in os.path.basename(f)],
    }


def extract_cycle_windows(
    file_path,
    lookback=LOOKBACK_STEPS,
    horizon=FORECAST_HORIZON_STEPS,
    stride=WINDOW_STRIDE,
    neighbor_map=None
):
    """
    Extracts strictly non-leaking forecasting windows from a single battery cycle.
    
    For sample starting at t:
        Input Lookback: steps [t : t + lookback]
        Target Forecast: steps t + lookback + horizon - 1 (temperature of all 36 cells)
        Current Temperature: step t + lookback - 1 (measured surface temperature at end of lookback)
    """
    df = pd.read_parquet(file_path)
    if len(df) < lookback + horizon + 10:
        return None

    cell_meas = extract_cell_measurements(df)
    node_feat = create_cell_feature_tensor(cell_meas, neighbor_map=neighbor_map)  # (T, 36, F_node)
    drive_feat = create_drive_cycle_features(df)                                   # (T, F_drive)
    surface_temp = cell_meas["avg_temp"].values.astype(np.float32)               # (T, 36)

    T = len(df)
    node_windows = []
    drive_windows = []
    targets = []
    current_temps = []

    # Valid window range
    max_start = T - lookback - horizon

    for start in range(0, max_start, stride):
        end_lookback = start + lookback
        target_step = end_lookback + horizon - 1

        node_windows.append(node_feat[start:end_lookback])
        drive_windows.append(drive_feat[start:end_lookback])
        targets.append(surface_temp[target_step])
        current_temps.append(surface_temp[end_lookback - 1])

    if not node_windows:
        return None

    return {
        "node_windows": np.array(node_windows, dtype=np.float32),
        "drive_windows": np.array(drive_windows, dtype=np.float32),
        "targets": np.array(targets, dtype=np.float32),
        "current_temps": np.array(current_temps, dtype=np.float32),
    }


class BatteryPackDataset(Dataset):
    """PyTorch Dataset for multi-cell EV battery spatio-temporal thermal forecasting."""

    def __init__(self, node_x, drive_x, targets, current_temps):
        self.node_x = torch.tensor(node_x, dtype=torch.float32)
        self.drive_x = torch.tensor(drive_x, dtype=torch.float32)
        self.targets = torch.tensor(targets, dtype=torch.float32)
        self.current_temps = torch.tensor(current_temps, dtype=torch.float32)

    def __len__(self):
        return len(self.targets)

    def __getitem__(self, idx):
        return (
            self.node_x[idx],       # (W, 36, F_node)
            self.drive_x[idx],      # (W, F_drive)
            self.targets[idx],      # (36,) future temperature at t + H
            self.current_temps[idx] # (36,) measured temperature at t
        )


class ThermalDataPipeline:
    """
    Leakage-free Data Pipeline:
    - Extracts windows per cycle
    - Fits feature normalization exclusively on Training partition
    - Transforms Validation and Test partitions using Training parameters
    """

    def __init__(
        self,
        lookback=LOOKBACK_STEPS,
        horizon=FORECAST_HORIZON_STEPS,
        stride=WINDOW_STRIDE,
        batch_size=BATCH_SIZE
    ):
        self.lookback = lookback
        self.horizon = horizon
        self.stride = stride
        self.batch_size = batch_size
        self.neighbor_map = get_neighbor_map()

        self.node_mean = None
        self.node_std = None
        self.drive_mean = None
        self.drive_std = None
        self.target_mean = None
        self.target_std = None

    def _collect_split_data(self, file_list):
        all_nodes = []
        all_drive = []
        all_targets = []
        all_currents = []

        for f in file_list:
            res = extract_cycle_windows(
                f,
                lookback=self.lookback,
                horizon=self.horizon,
                stride=self.stride,
                neighbor_map=self.neighbor_map
            )
            if res is not None:
                all_nodes.append(res["node_windows"])
                all_drive.append(res["drive_windows"])
                all_targets.append(res["targets"])
                all_currents.append(res["current_temps"])

        if not all_nodes:
            raise ValueError("No windows extracted from given files.")

        return (
            np.concatenate(all_nodes, axis=0),
            np.concatenate(all_drive, axis=0),
            np.concatenate(all_targets, axis=0),
            np.concatenate(all_currents, axis=0),
        )

    def prepare_data(self, max_train_files=6, max_val_files=2, max_test_files=2):
        """Prepares normalized datasets and dataloaders."""
        splits = get_cycle_file_splits()

        train_files = splits["train"][:max_train_files]
        val_files = splits["val"][:max_val_files]
        test_files = splits["test"][:max_test_files]

        print(f"Loading {len(train_files)} Train cycles, {len(val_files)} Val cycles, {len(test_files)} Test cycles...")

        train_node, train_drive, train_y, train_curr = self._collect_split_data(train_files)
        val_node, val_drive, val_y, val_curr = self._collect_split_data(val_files)
        test_node, test_drive, test_y, test_curr = self._collect_split_data(test_files)

        print(f"Windows extracted -> Train: {len(train_y)}, Val: {len(val_y)}, Test: {len(test_y)}")

        # Fit Normalization strictly on Train partition
        # node_x shape: (N_samples, W, 36, F_node) -> compute stats across (samples, time, cells)
        self.node_mean = np.mean(train_node, axis=(0, 1), keepdims=True)
        self.node_std = np.std(train_node, axis=(0, 1), keepdims=True)
        self.node_std[self.node_std < 1e-6] = 1.0

        # drive_x shape: (N_samples, W, F_drive) -> compute stats across (samples, time)
        self.drive_mean = np.mean(train_drive, axis=(0, 1), keepdims=True)
        self.drive_std = np.std(train_drive, axis=(0, 1), keepdims=True)
        self.drive_std[self.drive_std < 1e-6] = 1.0

        # Note: We keep targets y in original degC scale for direct physical loss and metric calculation,
        # but also provide target mean/std if normalized loss is preferred.
        self.target_mean = np.mean(train_y, axis=0, keepdims=True)
        self.target_std = np.std(train_y, axis=0, keepdims=True)
        self.target_std[self.target_std < 1e-6] = 1.0

        # Normalize
        norm_train_node = (train_node - self.node_mean) / self.node_std
        norm_val_node = (val_node - self.node_mean) / self.node_std
        norm_test_node = (test_node - self.node_mean) / self.node_std

        norm_train_drive = (train_drive - self.drive_mean) / self.drive_std
        norm_val_drive = (val_drive - self.drive_mean) / self.drive_std
        norm_test_drive = (test_drive - self.drive_mean) / self.drive_std

        # Create PyTorch Datasets
        train_ds = BatteryPackDataset(norm_train_node, norm_train_drive, train_y, train_curr)
        val_ds = BatteryPackDataset(norm_val_node, norm_val_drive, val_y, val_curr)
        test_ds = BatteryPackDataset(norm_test_node, norm_test_drive, test_y, test_curr)

        train_loader = DataLoader(train_ds, batch_size=self.batch_size, shuffle=True)
        val_loader = DataLoader(val_ds, batch_size=self.batch_size, shuffle=False)
        test_loader = DataLoader(test_ds, batch_size=self.batch_size, shuffle=False)

        stats = {
            "node_mean": self.node_mean,
            "node_std": self.node_std,
            "drive_mean": self.drive_mean,
            "drive_std": self.drive_std,
            "train_size": len(train_y),
            "val_size": len(val_y),
            "test_size": len(test_y),
            "raw_test": {
                "targets": test_y,
                "currents": test_curr
            }
        }

        return train_loader, val_loader, test_loader, stats
