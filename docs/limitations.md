# Limitations and Scope Constraints

1. **Surface-Temperature-Only Measurements (No Internal Core Validation)**:
   The CSUC dataset logs 72 surface-mounted 10 kΩ NTC thermistors (top and bottom of each cell). No invasive internal core thermocouples are present in the testbench. Consequently, DeepTherm forecasts multi-cell **surface** temperatures and does **not** directly validate or estimate internal cell core temperatures.

2. **Persistence Baseline Strength at 60-Second Horizon**:
   Due to the high thermal inertia of cylindrical Panasonic NCR18650B cells, median surface temperature drift over a 60-second window is modest compared to dynamic driving fluctuations. As a result, a zero-parameter Persistence predictor achieves lower test MAE (`0.161 °C`) and lower worst-cell MAE (`0.258 °C`) than all trained neural models (`0.189 °C–0.244 °C`). While `Graph-TCN` shows substantial gains over `TCN` (`0.189 °C` vs. `0.244 °C` MAE; `5.818 °C` vs. `6.595 °C` max error), longer forecast horizons (e.g., 5–15 minutes) or high-rate fast-charging transients are needed where persistence diverges sharply from true heating trajectories.

3. **Mixed Baseline Trade-Offs and Physics-Feature Overhead**:
   `Graph-TCN` does not dominate every metric: `CNN-BiLSTM` achieves lower RMSE (`0.322 °C` vs. `0.334 °C`), lower max error (`4.373 °C` vs. `5.818 °C`), and higher Top-1 hotspot accuracy (`81.4%` vs. `77.9%`). Additionally, in the ablation study, omitting engineered physics features (`Graph-TCN No Physics`: MAE `0.176 °C`) outperforms `Full Graph-TCN` (`0.189 °C`) on MAE and RMSE, indicating that raw 2-step finite differences (`lag=2`) can inject quantization noise.

4. **Subset Evaluation Scale**:
   Although the full dataset contains 410 Parquet files (295 WLTP and 115 capacity-check cycles), memory-bounded experimentation in `ThermalDataPipeline` (`max_train_files=4, max_val_files=2, max_test_files=2`) trained on 4 WLTP cycles (7,862 windows) and evaluated on 2 held-out WLTP cycles (3,994 windows). Cross-cycle evaluation across all 410 files, constant-current capacity checks, extreme ambient temperatures, and aged cells remains to be benchmarked.

5. **Single Cell Chemistry & Geometry**:
   All experiments reflect a single 3P12S pack of Panasonic NCR18650B cylindrical cells tested inside a controlled PREBATEM 150L chamber (`Temperature_IN_Chamber`). Transferability to other chemistries ($\text{LiFePO}_4$, high-nickel pouch/prismatic cells) or vehicle liquid-cooling manifolds requires retraining or transfer learning.

6. **Sensor Fault Dependency (`Cell_P3S11`)**:
   Cell `P3S11` in the raw testbench data has permanently faulted top/bottom readings (~650°C). Its ground-truth trajectory in the cleaned dataset is reconstructed via spatial averaging of its three physical neighbors (`P3S10`, `P3S12`, `P2S11`), meaning predictions on `P3S11` are evaluated against an imputed reference rather than an independent working sensor.

7. **Research Prototype Status (Not Production BMS Qualified)**:
   Inference latency (`0.51 ms` per sample) was measured in Python/PyTorch on a desktop CPU (`DEVICE = "cpu"`). This does not constitute embedded microcontroller validation, AUTOSAR/ISO 26262 qualification, or closed-loop BMS actuator control.
