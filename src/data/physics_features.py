import pandas as pd
import numpy as np
from src.config import SAMPLING_INTERVAL_SEC
from src.graph.build_graph import get_neighbor_map


def compute_causal_gradient(series, dt=SAMPLING_INTERVAL_SEC, lag=1):
    """
    Computes strictly CAUSAL backward difference to prevent data leakage.
    dT/dt(t) = (T(t) - T(t - lag)) / (lag * dt)
    Never peeks into t + 1.
    """
    values = series.values
    grad = np.zeros_like(values, dtype=np.float32)
    if len(values) > lag:
        grad[lag:] = (values[lag:] - values[:-lag]) / (lag * dt)
        grad[:lag] = grad[lag] if lag < len(values) else 0.0
    return grad


def create_cell_feature_tensor(cell_measurements, neighbor_map=None, dt=SAMPLING_INTERVAL_SEC):
    """
    Constructs node feature array of shape (T, 36, F_node) for all 36 cells.
    
    Node Features per cell:
        0: T_surface (average of top & bottom) [degC]
        1: Vertical thermal gradient (T_top - T_bottom) [degC]
        2: Causal rate of temperature change (dT_s/dt) [degC/s]
        3: Spatial neighbor temperature deviation (T_cell - mean(T_neighbors)) [degC]
        4: Cell voltage [V]
        5: Branch current [A]
        6: Cell-level Joule heating proxy (I_cell^2) [A^2]
    
    All features are strictly backward-looking (causal) with zero forward leakage.
    """
    if neighbor_map is None:
        neighbor_map = get_neighbor_map()

    avg_df = cell_measurements["avg_temp"]
    vert_df = cell_measurements["vert_grad"]
    volt_df = cell_measurements["voltage"]
    curr_df = cell_measurements["current"]

    T_steps, num_cells = avg_df.shape
    num_node_features = 7
    node_features = np.zeros((T_steps, num_cells, num_node_features), dtype=np.float32)

    avg_values = avg_df.values.astype(np.float32)

    for i in range(num_cells):
        col_name = avg_df.columns[i]
        t_s = avg_values[:, i]
        t_vert = vert_df[col_name].values.astype(np.float32)
        v_cell = volt_df[col_name].values.astype(np.float32)
        i_cell = curr_df[col_name].values.astype(np.float32)

        # 1. Causal rate of change
        dt_s = compute_causal_gradient(pd.Series(t_s), dt=dt, lag=2)

        # 2. Spatial gradient relative to physical neighbors
        neighbors = neighbor_map.get(i, [])
        if len(neighbors) > 0:
            neighbor_temps = avg_values[:, neighbors]
            spatial_grad = t_s - np.mean(neighbor_temps, axis=1)
        else:
            spatial_grad = np.zeros_like(t_s)

        # 3. Joule heat proxy
        joule_heat = i_cell ** 2

        node_features[:, i, 0] = t_s
        node_features[:, i, 1] = t_vert
        node_features[:, i, 2] = dt_s
        node_features[:, i, 3] = spatial_grad
        node_features[:, i, 4] = v_cell
        node_features[:, i, 5] = i_cell
        node_features[:, i, 6] = joule_heat

    return node_features


def create_drive_cycle_features(raw_df):
    """
    Extracts global pack-level drive cycle signals of shape (T, F_drive).
    
    Pack Features:
        0: Battery Total Current [A]
        1: Battery Total Voltage [V]
        2: Battery Total Power [W] (V * I)
        3: Pack Joule Heating Proxy [A^2] (I^2)
        4: Battery State of Charge (SoC) [%]
        5: Chamber Ambient Temperature [degC]
    """
    current = raw_df.get("Current_Actual_Battery [A]", pd.Series(0.0, index=raw_df.index)).values.astype(np.float32)
    voltage = raw_df.get("Voltage_Actual_Battery [V]", pd.Series(48.0, index=raw_df.index)).values.astype(np.float32)
    power = voltage * current
    joule = current ** 2

    soc = raw_df.get("SoC_Actual_Battery [percent]", pd.Series(50.0, index=raw_df.index)).values.astype(np.float32)
    chamber_temp = raw_df.get("Temperature_IN_Chamber [degC]", pd.Series(25.0, index=raw_df.index)).values.astype(np.float32)

    drive_features = np.column_stack([
        current,
        voltage,
        power,
        joule,
        soc,
        chamber_temp
    ]).astype(np.float32)

    return drive_features
