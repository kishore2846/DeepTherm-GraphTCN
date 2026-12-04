# Experiments and Verified Results

This document records the exact benchmark protocol, verified experimental metrics from `results/model_comparison.json` and `results/ablation_study.json`, component ablations, and an audit of earlier pre-fix results.

## 1. Benchmark Evaluation Protocol (`src/train/evaluate.py`)

All models are evaluated on the exact same **3,994 held-out test windows** extracted from unseen WLTP cycles (`Qtzl_Cycle_077_WLTP_partial_data.parquet` and `Qtzl_Cycle_076_WLTP_partial_data.parquet`) at a +60.0 s forward horizon ($H = 150$ steps).

Reported metrics:
- **MAE ($^\circ\text{C}$)**: Mean Absolute Error across all 3,994 test windows $\times$ 36 cells.
- **RMSE ($^\circ\text{C}$)**: Root Mean Squared Error across all predictions.
- **Max Error ($^\circ\text{C}$)**: Worst single cell-timestep error across the entire test set.
- **MBE ($^\circ\text{C}$)**: Mean Bias Error ($\text{pred} - \text{target}$).
- **$R^2$**: Overall coefficient of determination flattened across all cell predictions.
- **Worst Cell MAE ($^\circ\text{C}$)**: Maximum per-cell MAE among the 36 cells.
- **Hotspot Accuracy (%)**: Percentage of windows where $\arg\max_i \hat{y}_i = \arg\max_i y_i$.
- **Top-3 Hotspot Accuracy (%)**: Percentage of windows where the true hottest cell falls within the 3 highest predicted temperatures.
- **Hotspot MAE ($^\circ\text{C}$)**: MAE evaluated specifically on the true hottest cell at each window.
- **Latency (ms)**: Mean CPU forward-pass wall-clock time divided by batch size.

---

## 2. Comparative Benchmark Results (`results/model_comparison.json`)

| Model Architecture | MAE ($^\circ$C) | RMSE ($^\circ$C) | Max Error ($^\circ$C) | MBE ($^\circ$C) | $R^2$ | Worst Cell MAE ($^\circ$C) | Hotspot Acc (%) | Top-3 Acc (%) | Hotspot MAE ($^\circ$C) | CPU Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Persistence** | **0.161** | 0.329 | 5.900 | **+0.000** | 0.9341 | **0.258** | 79.6% | **93.4%** | **0.266** | **0.00** |
| **Graph-TCN (Proposed)** | 0.189 | 0.334 | 5.818 | +0.015 | 0.9322 | 0.272 | 77.9% | 93.1% | 0.283 | 0.51 |
| **CNN-BiLSTM** | 0.196 | **0.322** | 4.373 | **+0.000** | **0.9370** | 0.378 | **81.4%** | 93.3% | 0.344 | 0.55 |
| **GRU** | 0.199 | 0.323 | 4.505 | +0.021 | 0.9365 | 0.411 | 79.9% | 93.1% | 0.332 | 1.55 |
| **LSTM** | 0.204 | 0.339 | **4.355** | -0.005 | 0.9301 | 0.494 | 79.1% | 92.1% | 0.356 | 0.70 |
| **TCN** | 0.244 | 0.386 | 6.595 | -0.002 | 0.9093 | 0.709 | 78.4% | 91.5% | 0.441 | 0.51 |

### Interpretation of Comparative Findings

1. **Persistence Baseline Performance**: Persistence ($\hat{\mathbf{y}}_{t+H} = \mathbf{T}(t)$) achieves the lowest overall MAE (`0.161 °C`), lowest worst-cell MAE (`0.258 °C`), and highest Top-3 hotspot accuracy (`93.4%`). Because cylindrical battery modules possess large thermal mass, pack surface temperatures evolve slowly over 60-second windows during low-load or rest segments; zero-variance persistence accumulates minimal error during quasi-steady operation.
2. **Comparison Against Deep Learning Baselines**:
   - **MAE & Spatial Uniformity**: `Graph-TCN` achieves lower MAE (`0.189 °C`) than all other learned models (`CNN-BiLSTM`: `0.196 °C`, `GRU`: `0.199 °C`, `LSTM`: `0.204 °C`, `TCN`: `0.244 °C`), and substantially lowers worst-cell MAE to `0.272 °C` (compared to `0.378 °C–0.709 °C` across the other neural networks) and hotspot MAE to `0.283 °C`.
   - **RMSE, Max Error & Top-1 Hotspot Accuracy**: `CNN-BiLSTM` outperforms `Graph-TCN` on RMSE (`0.322 °C` vs. `0.334 °C`), `R²` (`0.9370` vs. `0.9322`), Top-1 hotspot accuracy (`81.4%` vs. `77.9%`), and peak error (`4.373 °C` vs. `5.818 °C`), while `LSTM` achieves the lowest overall peak error (`4.355 °C`).
   - **Inference Latency**: `Graph-TCN` runs in `0.51 ms` per sample on CPU, comparable to `TCN` (`0.51 ms`) and `CNN-BiLSTM` (`0.55 ms`), and faster than `LSTM` (`0.70 ms`) and `GRU` (`1.55 ms`).

---

## 3. Component Ablation Results (`results/ablation_study.json`)

| Variant | Spatial Graph | Physics Features | MAE ($^\circ$C) | RMSE ($^\circ$C) | Max Error ($^\circ$C) | $R^2$ | Worst Cell MAE ($^\circ$C) | Hotspot Acc (%) | Top-3 Acc (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Graph-TCN (Proposed)** | Yes | Yes | 0.189 | 0.334 | **5.818** | 0.9322 | 0.272 | 77.9% | 93.1% |
| **Graph-TCN (No Physics)** | Yes | No | **0.176** | **0.325** | 5.877 | **0.9355** | **0.266** | 77.1% | **93.1%** |
| **Temporal-Only TCN** | No | Yes | 0.230 | 0.368 | 7.373 | 0.9176 | 0.655 | 77.9% | 91.8% |
| **Physics-TCN (No Graph)** | No | Yes | 0.242 | 0.380 | 7.305 | 0.9118 | 0.749 | **78.4%** | 91.3% |

*(Note: `Graph-TCN (No Physics)` retains raw surface temperature, cell voltage, and branch current while removing engineered derivative, spatial gradient, vertical gradient, Joule heating, power, SoC, and chamber features. Both `TemporalOnlyTCN` and `PhysicsTCNNoGraph` wrap `TCNModel` without graph convolution in `src/models/ablations.py`, differing across separate training runs/checkpoints.)*

### Ablation Takeaways

1. **Effect of Spatial Graph Message Passing**: Adding `SpatialGraphConv` over the $3 \times 12$ pack grid reduces MAE from `0.230 °C` (`Temporal-Only TCN`) / `0.242 °C` (`Physics-TCN (No Graph)`) down to `0.189 °C` (**17.8%–21.9% MAE reduction**), cuts peak max error from `7.373 °C` to `5.818 °C`, and reduces worst-cell MAE from `0.655 °C–0.749 °C` to `0.272 °C`.
2. **Effect of Engineered Physics Proxies**: `Graph-TCN (No Physics)` outperforms `Full Graph-TCN` on MAE (`0.176 °C` vs. `0.189 °C`), RMSE (`0.325 °C` vs. `0.334 °C`), and worst-cell MAE (`0.266 °C` vs. `0.272 °C`), while `Full Graph-TCN` exhibits slightly lower peak max error (`5.818 °C` vs. `5.877 °C`) and Top-1 hotspot accuracy (`77.9%` vs. `77.1%`). Short-lag numerical derivatives (`lag=2`, 0.8 s) computed on quantized CAN/ADC signals introduce high-frequency input noise that can slightly degrade average MSE/MAE regression over smooth operating segments.

---

## 4. Audit Note: Discrepancy with Pre-Fix Results (`results_with_faulty_sensor_backup/`)

Earlier provisional summaries reported:
- `Persistence`: MAE `0.163 °C`, RMSE `0.591 °C`
- `Graph-TCN`: MAE `0.215 °C`, RMSE `0.606 °C`, Max Error `39.933 °C`, MBE `+0.035 °C`, $R^2$ `0.9952`, Hotspot Accuracy `100.0%`, Latency `0.45 ms`
- `TCN`: MAE `0.249 °C`, `GRU`: MAE `0.274 °C`, `CNN-BiLSTM`: MAE `0.291 °C`, `LSTM`: MAE `0.313 °C`

Direct code and backup JSON inspection verified that those earlier numbers came from the **pre-fix pipeline** (`results_with_faulty_sensor_backup/`), where the disconnected thermistor channel `Cell_P3S11` (~650°C raw values) was clipped to `80.0 °C`:
- Because all normal cells operated near 22°C–40°C, the pinned `80.0 °C` cell was trivially selected as the hottest cell in every sample, creating a **spurious 100.0% hotspot accuracy** and inflating $R^2$ to `0.9952` via wide target variance.
- Model predictions of realistic temperatures around ~40°C produced $\approx 39.9^\circ\text{C}$ residual errors against that clipped `80.0 °C` value.

After implementing `> 85.0 °C` fault detection and 3-neighbor spatial imputation in `src/data/extract_cells.py`, all models were retrained and evaluated cleanly in `results/`, establishing the verified benchmark metrics in Sections 2 and 3.
