import pandas as pd
import numpy as np
from src.config import NUM_ROWS, NUM_COLS, TEMP_MIN_VALID, TEMP_MAX_VALID
from src.graph.build_graph import get_cell_coordinates, get_neighbor_map


def clean_raw_sensor_series(series, min_valid=0.0, max_valid=85.0):
    """
    Cleans a raw thermocouple series.
    ADC disconnects (open-circuit codes ~650°C) are replaced with NaN and forward-filled.
    """
    s = series.astype(float).copy()
    invalid_mask = (s < min_valid) | (s > max_valid)
    s[invalid_mask] = np.nan
    return s


def extract_cell_measurements(df):
    """
    Extracts physically sound, verified cell-level sensor measurements for all 36 battery cells.
    
    Robust Sensor Fault Handling:
        1. Filters open-circuit disconnect codes (> 85°C, e.g. 650°C).
        2. If one sensor (Top or Bottom) is disconnected, uses the healthy twin sensor.
        3. If a cell has a permanently disconnected thermocouple channel (e.g. Cell P3S11),
           imputes its physical surface temperature from surrounding grid neighbors.
        4. Preserves true vertical gradients (Top - Bottom) when both sensors are valid.
    
    Returns:
        dict containing:
            - 'avg_temp': DataFrame (T, 36) of cell surface temperatures [degC]
            - 'top_temp': DataFrame (T, 36)
            - 'bottom_temp': DataFrame (T, 36)
            - 'vert_grad': DataFrame (T, 36) vertical thermal gradient (Top - Bottom) [degC]
            - 'voltage': DataFrame (T, 36) of cell voltages [V]
            - 'current': DataFrame (T, 36) of branch currents for each cell [A]
    """
    raw_top = {}
    raw_bot = {}
    voltages = {}
    currents = {}

    neighbor_map = get_neighbor_map()

    # Step 1: Extract and clean raw sensor channels
    for p in range(1, NUM_ROWS + 1):
        branch_current_col = f"Current_Actual_P{p} [A]"
        branch_current = df[branch_current_col] if branch_current_col in df.columns else df.get("Current_Actual_Battery [A]", pd.Series(0.0, index=df.index)) / NUM_ROWS

        for s in range(1, NUM_COLS + 1):
            cell_name = f"Cell_P{p}S{s}"
            top_col = f"Temperature_Cell_Top_P{p}S{s} [degC]"
            bot_col = f"Temperature_Cell_Bottom_P{p}S{s} [degC]"
            v_col = f"Voltage_Cell_P{p}S{s} [V]"

            t_top = clean_raw_sensor_series(df[top_col]) if top_col in df.columns else pd.Series(np.nan, index=df.index)
            t_bot = clean_raw_sensor_series(df[bot_col]) if bot_col in df.columns else pd.Series(np.nan, index=df.index)

            raw_top[cell_name] = t_top
            raw_bot[cell_name] = t_bot

            if v_col in df.columns:
                voltages[cell_name] = df[v_col].ffill().bfill()
            else:
                voltages[cell_name] = pd.Series(3.7, index=df.index)

            currents[cell_name] = branch_current.ffill().bfill()

    top_df = pd.DataFrame(raw_top)
    bot_df = pd.DataFrame(raw_bot)

    # Step 2: Resolve individual cell surface temperatures
    avg_temp_dict = {}
    top_temp_dict = {}
    bot_temp_dict = {}
    vert_grad_dict = {}

    cell_cols = list(top_df.columns)

    for i, cell_name in enumerate(cell_cols):
        t_top = top_df[cell_name]
        t_bot = bot_df[cell_name]

        top_valid = t_top.notna()
        bot_valid = t_bot.notna()

        # Both valid
        both_valid = top_valid & bot_valid
        # Only top valid
        only_top = top_valid & (~bot_valid)
        # Only bot valid
        only_bot = bot_valid & (~top_valid)

        avg_s = pd.Series(np.nan, index=df.index)
        avg_s[both_valid] = (t_top[both_valid] + t_bot[both_valid]) / 2.0
        avg_s[only_top] = t_top[only_top]
        avg_s[only_bot] = t_bot[only_bot]

        v_grad = pd.Series(0.0, index=df.index)
        v_grad[both_valid] = t_top[both_valid] - t_bot[both_valid]

        avg_temp_dict[cell_name] = avg_s
        top_temp_dict[cell_name] = t_top
        bot_temp_dict[cell_name] = t_bot
        vert_grad_dict[cell_name] = v_grad

    avg_df = pd.DataFrame(avg_temp_dict)

    # Step 3: Spatial imputation for any cell with permanently dead channels (e.g. Cell P3S11)
    for i, cell_name in enumerate(cell_cols):
        if avg_df[cell_name].isna().all() or avg_df[cell_name].isna().mean() > 0.5:
            # Impute from healthy spatial grid neighbors
            neighbors = neighbor_map.get(i, [])
            healthy_neighbors = [cell_cols[n] for n in neighbors if not avg_df[cell_cols[n]].isna().all()]
            if healthy_neighbors:
                avg_df[cell_name] = avg_df[healthy_neighbors].mean(axis=1)
                top_temp_dict[cell_name] = avg_df[cell_name]
                bot_temp_dict[cell_name] = avg_df[cell_name]

    # Final forward/backward fill for any occasional transient missing points
    avg_df = avg_df.ffill().bfill()
    top_df = pd.DataFrame(top_temp_dict).ffill().bfill()
    bot_df = pd.DataFrame(bot_temp_dict).ffill().bfill()
    vert_df = pd.DataFrame(vert_grad_dict).ffill().bfill()

    return {
        "avg_temp": avg_df,
        "top_temp": top_df,
        "bottom_temp": bot_df,
        "vert_grad": vert_df,
        "voltage": pd.DataFrame(voltages),
        "current": pd.DataFrame(currents),
    }


def extract_surface_temperatures(df):
    """Backward-compatible function returning surface average temperatures."""
    cell_data = extract_cell_measurements(df)
    return cell_data["avg_temp"]
