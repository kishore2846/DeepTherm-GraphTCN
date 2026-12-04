# Methodology

This document describes the dataset preparation, feature engineering, partitioning scheme, and training methodology implemented in **DeepTherm**.

## 1. Dataset Specification

The project uses the **Lithium-Ion Battery Pack Cycling Dataset with CC-CV Charging and WLTP/Constant Discharge Profiles** (Universitat Politècnica de Catalunya / CSUC CORA RDR, DOI `10.34810/data2395`, licensed under CC BY 4.0; local directory `data/DeepTherm/`):

- **Cell Specification**: 36 commercial Panasonic NCR18650B lithium-ion cells arranged in a **3-parallel by 12-series (3P12S)** configuration (`NUM_ROWS = 3`, `NUM_COLS = 12`).
- **Dataset Scope**: 410 Apache Parquet files (295 WLTP drive cycles and 115 capacity-check cycles).
- **Thermal Instrumentation**: 72 cell-surface 10 kΩ NTC thermistors (TDK B57861S0103F045) mounted at the top and bottom of every cell (`Temperature_Cell_Top_P{p}S{s} [degC]` and `Temperature_Cell_Bottom_P{p}S{s} [degC]`), plus internal/external thermal chamber ambient thermistors (`Temperature_IN_Chamber [degC]`).
- **Electrical Instrumentation**: Cell voltages (`Voltage_Cell_P{p}S{s} [V]`), branch currents (`Current_Actual_P1..P3 [A]`), pack current (`Current_Actual_Battery [A]`), pack voltage (`Voltage_Actual_Battery [V]`), and BMS-estimated State of Charge (`SoC_Actual_Battery [percent]`).
- **Sampling Rate**: Empirical mean timestamp interval in the Parquet telemetry is $\Delta t \approx 0.400\text{ s}$ ($\approx 2.5\text{ Hz}$), matching `SAMPLING_INTERVAL_SEC = 0.4` in `src/config.py`.

### Surface Temperature Target Formulation

No embedded internal core thermocouples exist in the dataset. All thermal measurements are surface measurements. For each cell $i \in \{1, \dots, 36\}$, the target surface temperature is defined as the average of valid top and bottom sensors (falling back to a healthy twin sensor if one sensor is disconnected):

$$T_i(t) = \frac{T_{\text{top}, i}(t) + T_{\text{bottom}, i}(t)}{2}$$

---

## 2. Sensor Fault Detection and Spatial Imputation (`src/data/extract_cells.py`)

Raw data inspection across the Parquet files identified a permanently malfunctioning sensor channel on **`Cell_P3S11`**, whose top and bottom temperature channels report invalid values near **648°C–652°C** (open-circuit/ADC rail fault code) while operational cells remain between roughly 20°C and 40°C.

In an earlier version of the pipeline, temperature values were naively clamped to `[0.0, 80.0]`, which pinned `Cell_P3S11` to a constant **80.0°C**. That artifact distorted evaluation by introducing $\approx 40^\circ\text{C}$ peak errors and causing `Cell_P3S11` to artificially win argmax hotspot selection 100% of the time.

The corrected extraction logic (`clean_raw_sensor_series` and `extract_cell_measurements`) performs three steps:

1. **Threshold Filtering**: Readings $< 0.0^\circ\text{C}$ or $> 85.0^\circ\text{C}$ are replaced with `NaN`.
2. **Healthy Twin Recovery**: If either the top or bottom sensor on a cell is valid, the valid channel provides $T_i(t)$ (with vertical gradient set to $0.0^\circ\text{C}$).
3. **Spatial Neighbor Imputation**: If a cell's average series is missing for $> 50\%$ of steps (as occurs on `Cell_P3S11`), its surface temperature is imputed at every timestep as the mean of its healthy 4-neighbor grid cells (`Cell_P3S10`, `Cell_P3S12`, and `Cell_P2S11`), followed by forward/backward filling (`ffill().bfill()`) for any transient single-step gaps.

---

## 3. Causal Physics-Inspired Feature Engineering (`src/data/physics_features.py`)

All features are engineered strictly backward in time to eliminate lookahead leakage.

### Node-Level Features ($F_{\text{node}} = 7$ per cell)

| Index | Feature | Formula / Definition | Units |
| :---: | :--- | :--- | :---: |
| 0 | Surface temperature | $T_i(t)$ (mean of top & bottom sensors) | $^\circ\text{C}$ |
| 1 | Vertical thermal gradient | $\Delta T_{\text{vert}, i}(t) = T_{\text{top}, i}(t) - T_{\text{bottom}, i}(t)$ | $^\circ\text{C}$ |
| 2 | Causal derivative (`lag=2`) | $\frac{T_i(t) - T_i(t - 2)}{2 \cdot \Delta t}, \quad \Delta t = 0.4\text{ s}$ | $^\circ\text{C/s}$ |
| 3 | Spatial neighbor deviation | $T_i(t) - \frac{1}{|\mathcal{N}(i)|} \sum_{j \in \mathcal{N}(i)} T_j(t)$ | $^\circ\text{C}$ |
| 4 | Cell voltage | $V_i(t)$ (`Voltage_Cell_P{p}S{s} [V]`) | $\text{V}$ |
| 5 | Branch current | $I_{\text{branch}, i}(t)$ (`Current_Actual_P{p} [A]`) | $\text{A}$ |
| 6 | Joule heating proxy | $I_{\text{branch}, i}(t)^2$ | $\text{A}^2$ |

### Pack-Level Drive Features ($F_{\text{drive}} = 6$)

| Index | Feature | Source / Formula | Units |
| :---: | :--- | :--- | :---: |
| 0 | Pack current | $I_{\text{pack}}(t)$ (`Current_Actual_Battery [A]`) | $\text{A}$ |
| 1 | Pack voltage | $V_{\text{pack}}(t)$ (`Voltage_Actual_Battery [V]`) | $\text{V}$ |
| 2 | Electrical power proxy | $P(t) = V_{\text{pack}}(t) \cdot I_{\text{pack}}(t)$ | $\text{W}$ |
| 3 | Pack Joule heating proxy | $I_{\text{pack}}(t)^2$ | $\text{A}^2$ |
| 4 | State of Charge (SoC) | `SoC_Actual_Battery [percent]` | $\%$ |
| 5 | Chamber temperature | `Temperature_IN_Chamber [degC]` | $^\circ\text{C}$ |

Note that $I^2$ and $V \cdot I$ are electrical proxies correlated with resistive heat generation and load demand; they are not direct calorimetric measurements of internal cell heat generation because internal cell resistances ($R_{\text{int}}(T, \text{SoC})$) and entropic coefficients are not measured per cell.

---

## 4. Forecasting Horizon and Cycle-Wise Partitioning (`src/data/dataset.py`)

### Temporal Window Formulation

For window starting at index $t_0$:
- **Lookback Window**: $[t_0, \dots, t_0 + W - 1]$ where $W = 50$ steps ($20.0\text{ s}$).
- **Anchor Current Temperature**: $\mathbf{T}(t_0 + W - 1) \in \mathbb{R}^{36}$ (end of lookback window).
- **Prediction Target**: $\mathbf{y} = \mathbf{T}(t_0 + W + H - 1) \in \mathbb{R}^{36}$ where $H = 150$ steps ($+60.0\text{ s}$ ahead of the anchor step).
- **Window Stride**: `WINDOW_STRIDE = 25` steps ($10.0\text{ s}$ between consecutive window origins within a cycle).

### Leakage-Free Splitting & Normalization

`get_cycle_file_splits(seed=42)` shuffles WLTP and Capacity-check filenames separately and assigns disjoint complete files across Training (70% ratio pool capped at 12 WLTP + 4 Capacity files), Validation (15% ratio pool capped at 3 WLTP + 2 Capacity files), and Testing (15% ratio pool capped at 3 WLTP + 2 Capacity files).

In `src/train/resume_experiments.py` (which produced the final verified JSON artifacts in `results/`), `ThermalDataPipeline.prepare_data(max_train_files=4, max_val_files=2, max_test_files=2)` loaded:
- **4 Training WLTP cycles**: 7,862 windows (`Qtzl_Cycle_383`, `226`, `133`, `131`).
- **2 Validation WLTP cycles**: 4,383 windows (`Qtzl_Cycle_096`, `312`).
- **2 Held-Out Test WLTP cycles**: **3,994 windows** (`Qtzl_Cycle_077`: 2,006 windows; `Qtzl_Cycle_076`: 1,988 windows).

Standardization (`(x - mean) / std`) is computed strictly across the `(samples, timesteps)` axes of the training windows and applied verbatim to validation and test splits. Target temperatures (`y`) remain in physical $^\circ\text{C}$ units.

---

## 5. Optimization & Checkpointing (`src/train/train_model.py`)

- **Loss Function**: Mean Squared Error (`nn.MSELoss()`) between predicted and target $^\circ\text{C}$ vectors across all 36 cells.
- **Optimizer**: `Adam(lr=0.001, weight_decay=1e-4)` with gradient norm clipping (`max_norm=1.0`).
- **Scheduler**: `ReduceLROnPlateau(mode="min", factor=0.5, patience=2)`.
- **Batch Size**: 32; **Device**: CPU (`torch 2.10.0+cpu`).
- **Early Stopping & Checkpointing**: Saves `state_dict` only when validation MSE improves, halting training when validation loss stalls for `patience` epochs (`patience=3` in benchmark runs).
