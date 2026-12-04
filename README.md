# DeepTherm: Graph-TCN-Based Multi-Cell Battery Surface Temperature Forecasting for Electric Vehicle Battery Packs

**DeepTherm** is a PyTorch spatio-temporal deep learning framework for multi-cell surface temperature forecasting across a 36-cell (3P12S) electric vehicle lithium-ion battery pack. By coupling vectorized spatial graph convolutions over the physical cell grid with causal dilated 1D Temporal Convolutional Networks (TCN), DeepTherm forecasts the surface temperature of all 36 cells simultaneously over a **+60.0-second forward horizon** ($H = 150$ steps at $\Delta t \approx 0.4\text{ s}$) from a **20.0-second lookback window** ($W = 50$ steps).

- **Framework:** Python 3.11, PyTorch, PyTorch Geometric, Streamlit
- **Domain:** EV Battery Thermal Monitoring, Graph Neural Networks, Spatio-Temporal Forecasting
- **Repository Documentation:** [`docs/architecture.md`](docs/architecture.md) · [`docs/methodology.md`](docs/methodology.md) · [`docs/experiments.md`](docs/experiments.md) · [`docs/limitations.md`](docs/limitations.md)

---

## Abstract

Thermal monitoring across multi-cell lithium-ion battery packs is essential for operational reliability, aging characterization, and localized heating identification in electric vehicles. In practice, commercial battery management systems (BMS) measure temperatures using external surface sensors rather than embedded internal core probes, and conventional temporal models process cells in isolation without capturing physical heat-transfer pathways between neighbors. DeepTherm models a 36-cell commercial cylindrical pack (3 parallel branches × 12 series cells) as a 4-neighbor planar graph and integrates normalized spatial graph convolutions (`SpatialGraphConv`) with residual dilated causal temporal convolutions (`TemporalBlock`) and global drive-cycle context encoding. Evaluated on 3,994 held-out test windows from unseen WLTP driving cycles after resolving a permanently faulted thermistor channel (`Cell_P3S11`), Graph-TCN achieves a test Mean Absolute Error (MAE) of **0.189 °C**, Root Mean Squared Error (RMSE) of **0.334 °C**, $R^2$ of **0.9322**, and worst-cell MAE of **0.272 °C** with **0.51 ms** CPU inference latency per sample—outperforming Temporal-Only TCN (`0.244 °C` MAE, `0.709 °C` worst-cell MAE) and demonstrating the importance of benchmarking honestly against Persistence (`0.161 °C` MAE) and recurrent baselines (`CNN-BiLSTM`: `0.196 °C` MAE, `0.322 °C` RMSE).

---

## Problem Statement

Uneven current distribution, busbar conduction, and asymmetric convective cooling produce spatial thermal gradients across dense EV battery packs. Forecasting future cell-level surface temperatures supports:

- **Multi-cell thermal monitoring:** Anticipating spatial temperature evolution across all individual cells rather than relying solely on aggregate pack averages.
- **Localized heating identification:** Tracking cells in interior pack locations (`P2S5`, `P2S6`) that tend to accumulate heat relative to edge or corner cells.
- **Spatial thermal modeling:** Quantifying inter-cell thermal coupling across series electrical connections and adjacent parallel branches.
- **Predictive maintenance research:** Investigating data-driven thermal indicators prior to threshold crossings using strictly causal telemetry.

> **Important Scope Clarification:** The experimental dataset contains external **surface temperature measurements** (`Temperature_Cell_Top` and `Temperature_Cell_Bottom`) rather than invasive internal jelly-roll core measurements. DeepTherm is strictly validated as a **multi-cell surface temperature forecasting** system and does not claim direct core-temperature validation or closed-loop BMS hardware control.

---

## Research Objectives

1. **Multi-Cell Surface Temperature Forecasting:** Predict future surface temperatures ($\hat{\mathbf{y}}_{t+H} \in \mathbb{R}^{36}$) for all 36 cells simultaneously 60.0 seconds ahead.
2. **Spatial Relationship Modeling:** Encode the physical $3 \times 12$ battery pack geometry via an undirected 4-neighbor grid graph and normalized graph convolution.
3. **Temporal Dependency Learning:** Model thermal inertia and multi-scale temperature trends across a 20.0-second history using causal dilated 1D convolutions.
4. **Physics-Inspired Feature Engineering:** Construct causal temperature derivatives, vertical surface gradients, spatial neighbor deviations, electrical power, and Joule-heating proxies ($I^2$) without lookahead leakage.
5. **Leakage-Free Experimentation:** Enforce complete cycle-wise partitioning prior to window extraction and fit normalization scalers strictly on training cycles.
6. **Comparative Benchmarking & Ablation:** Evaluate against Persistence, LSTM, GRU, TCN, and CNN-BiLSTM alongside systematic component ablations under identical held-out test cycles.
7. **Interactive Visualization:** Inspect pack spatial heatmaps, time-series trajectories, residuals, and benchmarks in an interactive Streamlit dashboard.

---

## Key Contributions

- **Vectorized Spatio-Temporal Graph-TCN (`src/models/graph_tcn.py`):** Evaluates spatial graph propagation directly across `(B, W, 36, F)` tensors via registered normalized adjacency matrix multiplication, paired with 2-block residual dilated TCN layers and residual delta prediction ($\hat{\mathbf{y}} = \mathbf{T}(t) + \Delta \hat{\mathbf{T}}$) in a lightweight **14,577-parameter** model (`0.51 ms` CPU latency per sample).
- **Sensor Fault Detection & Spatial Imputation (`src/data/extract_cells.py`):** Identifies and corrects an open-circuit thermistor fault on `Cell_P3S11` (~648°C–652°C raw codes) via `> 85.0 °C` filtering and 3-neighbor grid imputation, eliminating an earlier `80.0 °C` clipping artifact that caused ~40°C errors and a trivial 100% hotspot metric.
- **Rigorous Leakage-Free Pipeline (`src/data/dataset.py`, `src/data/physics_features.py`):** Uses strictly backward-difference derivatives (`lag=2`), disjoint cycle-wise splitting, and training-only Z-score standardization.
- **Transparent Multi-Baseline & Ablation Audit (`results/`):** Publishes clean verified metrics across 6 benchmark models and 4 ablations evaluated on identical 3,994 held-out WLTP test windows.

---

## System Architecture

```mermaid
flowchart LR
    A[Battery Dataset<br/>Parquet Cycles] --> B[Data Extraction<br/>36 Cells Top/Bottom]
    B --> C[Sensor Cleaning<br/>Fault Filter & Spatial Imputation]
    C --> D[Causal Feature Engineering<br/>7 Node + 6 Drive Features]
    D --> E[Cycle-Wise Splitting<br/>Train-Only Normalization]
    E --> F[3x12 Graph Topology<br/>4-Neighbor Adjacency A_norm]
    F --> G[Graph-TCN Model<br/>SpatialGraphConv + Dilated TCN + Drive Conv]
    G --> H[Multi-Cell Surface Forecast<br/>36 Cells @ +60.0s Horizon]
    H --> I[Held-Out Evaluation<br/>MAE, RMSE, MaxErr, R2, Hotspot]
    I --> J[Publication Plots<br/>visualization/outputs/]
    I --> K[Streamlit Dashboard<br/>ui/app.py]
```

## Data-Processing & Training Pipeline

```mermaid
flowchart TD
    P1[1. Raw Sensor Telemetry<br/>36 Cells, 2.5 Hz CAN Log] --> P2[2. Parquet Loading<br/>data/DeepTherm/*.parquet]
    P2 --> P3[3. Cell-Wise Extraction<br/>Top/Bottom Temp, Voltage, Branch Current]
    P3 --> P4[4. Data Quality Checks<br/>Filter <0C or >85C, Twin Fallback, Neighbor Impute]
    P4 --> P5[5. Causal Feature Engineering<br/>Backward dT/dt lag=2, Spatial Grad, I^2, V*I]
    P5 --> P6[6. Cycle-Wise Partitioning<br/>Disjoint Train / Val / Test Cycles]
    P6 --> P7[7. Training-Only Normalization<br/>Z-score Fit Strictly on Train Split]
    P7 --> P8[8. Causal Window Construction<br/>W=50 Steps 20s -> Target H=150 Steps +60s]
    P8 --> P9[9. Model Training<br/>MSE Loss, Adam lr=1e-3, Early Stopping]
    P9 --> P10[10. Held-Out Testing<br/>3,994 Unseen WLTP Windows]
    P10 --> P11[11. Metrics & Visualizations<br/>JSON Results & 10 PNG Figures]
```

---

## Dataset Overview & Battery Pack Configuration

This project uses the **Lithium-Ion Battery Pack Cycling Dataset with CC-CV Charging and WLTP/Constant Discharge Profiles** (Universitat Politècnica de Catalunya / CSUC CORA RDR, DOI [`10.34810/data2395`](https://doi.org/10.34810/data2395), CC BY 4.0):

| Attribute | Specification |
| :--- | :--- |
| **Cell Model** | Panasonic NCR18650B cylindrical lithium-ion cells |
| **Pack Topology** | **3P12S** ($3 \times 12$ planar arrangement, 36 cells total) |
| **Dataset Format & Size** | 410 Apache Parquet files (295 WLTP drive cycles, 115 capacity-check cycles) |
| **Temperature Sensors** | 72 cell-surface 10 kΩ NTC thermistors (`Top` and `Bottom` per cell) + 2 chamber ambient sensors |
| **Electrical Sensors** | 36 cell voltages, 3 branch currents, total pack current, pack voltage, BMS SoC |
| **Sampling Interval ($\Delta t$)** | $\approx 0.40\text{ s}$ ($\approx 2.5\text{ Hz}$ nominal telemetry logging) |
| **Target Variables** | Simultaneous 36-cell surface temperatures $T_i = (T_{\text{top}, i} + T_{\text{bottom}, i}) / 2$ |
| **Core Measurements** | **None available** (surface temperature sensors only) |

> Raw Parquet files (~1.3 GB) and intermediate pickle caches (`test_cycles.pkl` at 14.18 GiB, `train_cycles.pkl` at 1.18 GiB) are excluded from GitHub. See [`data/README.md`](data/README.md) for local placement instructions.

---

## Data Preprocessing & Leakage-Free Methodology

### 1. Sensor Extraction & Fault Correction (`src/data/extract_cells.py`)
- **Disconnect Filtering:** Thermistor values outside `[0.0 °C, 85.0 °C]` are flagged as `NaN` (`clean_raw_sensor_series`). This catches open-circuit ADC fault codes (~648°C–652°C observed on `Cell_P3S11`).
- **Twin-Sensor Recovery & Vertical Gradient:** When both sensors on cell $i$ are valid, $T_i = (T_{\text{top},i} + T_{\text{bottom},i}) / 2$ and $\Delta T_{\text{vert},i} = T_{\text{top},i} - T_{\text{bottom},i}$. If one sensor fails, the healthy twin sensor is used.
- **Spatial Grid Imputation:** When a cell's series is missing for $>50\%$ of timesteps (`Cell_P3S11`), its surface temperature is reconstructed from healthy 4-neighbor grid cells (`Cell_P3S10`, `Cell_P3S12`, `Cell_P2S11`), followed by forward/backward filling for transient single-step gaps.

### 2. Leakage Prevention (`src/data/dataset.py`, `src/config.py`)
- **Cycle-Wise Disjoint Splitting:** Complete Parquet cycle files are assigned to Train, Validation, or Test splits **before** slicing any sliding windows (`get_cycle_file_splits(seed=42)`). Splitting complete cycles prevents adjacent overlapping windows from leaking between training and test evaluation.
- **Memory-Bounded Benchmark Split:** Using `ThermalDataPipeline.prepare_data(max_train_files=4, max_val_files=2, max_test_files=2)` from the 70%/15%/15% pool:
  - **Training:** 4 WLTP cycles (7,862 windows)
  - **Validation:** 2 WLTP cycles (4,383 windows)
  - **Held-Out Test:** 2 unseen WLTP cycles (**3,994 windows**)
- **Training-Only Normalization:** Feature mean and standard deviation are computed strictly on the training tensor (`axis=(0, 1)`) and applied statically to validation and test splits.
- **Causal Forecasting Horizon:** Lookback $W = 50$ steps ($20.0\text{ s}$), forward horizon $H = 150$ steps ($+60.0\text{ s}$), window stride $= 25$ steps ($10.0\text{ s}$).

---

## Physics-Informed Features (`src/data/physics_features.py`)

All features are computed causally without future lookahead. Electrical terms ($I^2$, $V \cdot I$) act as **engineered physical proxies** correlated with heating and load rather than direct calorimetric heat measurements.

| Group | Index | Feature | Formulation / Definition |
| :--- | :---: | :--- | :--- |
| **Node Features** `(T, 36, 7)` | 0 | Surface Temperature | $T_i(t)$ (top/bottom mean) [$^\circ\text{C}$] |
| | 1 | Vertical Thermal Gradient | $T_{\text{top}, i}(t) - T_{\text{bottom}, i}(t)$ [$^\circ\text{C}$] |
| | 2 | Causal Temp Derivative (`lag=2`) | $\frac{T_i(t) - T_i(t - 2)}{2 \cdot \Delta t}$ ($\Delta t = 0.4\text{ s}$) [$^\circ\text{C/s}$] |
| | 3 | Spatial Neighbor Gradient | $T_i(t) - \frac{1}{\|\mathcal{N}(i)\|}\sum_{j \in \mathcal{N}(i)} T_j(t)$ [$^\circ\text{C}$] |
| | 4 | Cell Voltage | $V_i(t)$ [$\text{V}$] |
| | 5 | Branch Current | $I_{\text{branch}, i}(t)$ [$\text{A}$] |
| | 6 | Cell Joule Heating Proxy | $I_{\text{branch}, i}(t)^2$ [$\text{A}^2$] |
| **Drive Features** `(T, 6)` | 0–3 | Pack Electrical Load | $I_{\text{pack}}(t)$, $V_{\text{pack}}(t)$, $P = V \cdot I$, $I_{\text{pack}}^2$ |
| | 4–5 | Battery & Chamber State | $\text{SoC}(t)$ [$\%$], $T_{\text{IN\_Chamber}}(t)$ [$^\circ\text{C}$] |

---

## Graph Construction & Topology (`src/graph/build_graph.py`)

The 36-cell 3P12S pack is represented as an undirected graph $\mathcal{G} = (\mathcal{V}, \mathcal{E})$ with $|\mathcal{V}| = 36$ nodes mapped as $\text{idx} = 12r + c$ ($r \in \{0,1,2\}, c \in \{0,\dots,11\}$):

- **4-Neighbor Connectivity:** Bidirectional horizontal edges along series busbars ($c \leftrightarrow c \pm 1$) and vertical edges between adjacent parallel branches ($r \leftrightarrow r \pm 1$), totaling $E = 114$ directed edges in `edge_index`.
- **Self-Loops & Symmetric Normalization:** `get_normalized_adjacency()` computes:

$$\tilde{\mathbf{A}} = \mathbf{A} + \mathbf{I}_{36}, \qquad \tilde{D}_{ii} = \sum_{j=1}^{36} \tilde{A}_{ij}, \qquad \hat{\mathbf{A}} = \tilde{\mathbf{D}}^{-1/2}\tilde{\mathbf{A}}\tilde{\mathbf{D}}^{-1/2}$$

- **Vectorized Spatial Propagation:** Inside `SpatialGraphConv`, spatial aggregation across every batch item and timestep is evaluated via direct matrix multiplication $\mathbf{H}_{\text{agg}} = \hat{\mathbf{A}}\mathbf{X}$, followed by `ReLU(Linear(H_agg))`.

---

## Proposed Graph-TCN Architecture (`src/models/graph_tcn.py`)

```mermaid
flowchart LR
    NX["node_x (B, 50, 36, 7)"] --> SGC["SpatialGraphConv<br/>A_norm * X + Linear(7->32) + ReLU"]
    SGC --> TCN1["TemporalBlock 1<br/>Causal Conv1d k=3, d=1, 32ch + Residual"]
    TCN1 --> TCN2["TemporalBlock 2<br/>Causal Conv1d k=3, d=2, 32ch + Residual"]
    TCN2 --> LAST["Last Timestep (B, 36, 32)"]
    DX["drive_x (B, 50, 6)"] --> DC["drive_conv<br/>Conv1d(6->16, k=3) + ReLU + AvgPool"]
    DC --> EXP["Expand across 36 nodes (B, 36, 16)"]
    LAST --> CAT["Concatenate (B, 36, 48)"]
    EXP --> CAT
    CAT --> FUS["Fusion MLP (48->32) + Head (32->1)"]
    FUS --> ADD["Residual Delta Output:<br/>y_hat = current_temp + delta_T (B, 36)"]
    CT["current_temp (B, 36)"] --> ADD
```

- **Trainable Parameters:** 14,577 (`GraphTCN`)
- **Training Objective:** Mean Squared Error (`nn.MSELoss`), Adam optimizer (`lr=1e-3`, `weight_decay=1e-4`), gradient norm clipping (`max_norm=1.0`), `ReduceLROnPlateau(factor=0.5, patience=2)`, and early stopping.

---

## Baseline & Ablation Models

### Comparative Baselines (`src/models/baselines.py`)
- **Persistence:** Predicts $\hat{\mathbf{y}}_{t+H} = \mathbf{T}(t)$ (zero-parameter thermal inertia reference).
- **LSTM (32,513 params):** 2-layer LSTM (`hidden_dim=48`) applied per cell using concatenated node + broadcast drive features, with residual delta head.
- **GRU (24,785 params):** 2-layer GRU (`hidden_dim=48`) applied per cell with residual delta head.
- **TCN (13,953 params):** Causal dilated 1D TCN (`channels=32`, dilations `1, 2`) without spatial graph message passing.
- **CNN-BiLSTM (20,289 params):** 1D Conv (`kernel_size=3`, 32 channels) followed by a bidirectional LSTM (`hidden=32`) and residual delta head.

### Ablation Experiments (`src/models/ablations.py`)
1. **Graph-TCN (Proposed):** Full model with `SpatialGraphConv` + all 7 node & 6 drive features.
2. **Ablation: Temporal-Only TCN (`TemporalOnlyTCN`):** Removes spatial graph convolution while keeping engineered physics features.
3. **Ablation: Graph-TCN (No Physics) (`GraphTCNNoPhysics`):** Keeps `SpatialGraphConv` + TCN, but restricts inputs to raw sensors only (`[T_surface, V_cell, I_cell]` and `[I_pack, V_pack]`).
4. **Ablation: Physics-TCN (No Graph) (`PhysicsTCNNoGraph`):** Evaluates temporal TCN with physics features without graph topology.

---

## Verified Benchmark Results (+60.0s Horizon, 3,994 Held-Out Test Windows)

All metrics below are verified directly against `results/model_comparison.json` and `results/ablation_study.json` using the corrected spatial-imputation preprocessing pipeline.

### Comparative Benchmark Table

| Model Architecture | MAE (°C) | RMSE (°C) | Max Error (°C) | MBE (°C) | R² | Worst-Cell MAE (°C) | Hotspot Acc (%) | Top-3 Acc (%) | Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Persistence** | **0.161** | 0.329 | 5.900 | **+0.000** | 0.9341 | **0.258** | 79.6% | **93.4%** | **0.00** |
| **Graph-TCN (Proposed)** | 0.189 | 0.334 | 5.818 | +0.015 | 0.9322 | 0.272 | 77.9% | 93.1% | 0.51 |
| **CNN-BiLSTM** | 0.196 | **0.322** | 4.373 | **+0.000** | **0.9370** | 0.378 | **81.4%** | 93.3% | 0.55 |
| **GRU** | 0.199 | 0.323 | 4.505 | +0.021 | 0.9365 | 0.411 | 79.9% | 93.1% | 1.55 |
| **LSTM** | 0.204 | 0.339 | **4.355** | -0.005 | 0.9301 | 0.494 | 79.1% | 92.1% | 0.70 |
| **TCN** | 0.244 | 0.386 | 6.595 | -0.002 | 0.9093 | 0.709 | 78.4% | 91.5% | 0.51 |

### Component Ablation Table

| Ablation Variant | Spatial Graph | Physics Features | MAE (°C) | RMSE (°C) | Max Error (°C) | R² | Worst-Cell MAE (°C) | Hotspot Acc (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Graph-TCN (Proposed)** | Yes | Yes | 0.189 | 0.334 | **5.818** | 0.9322 | 0.272 | 77.9% |
| **Graph-TCN (No Physics)** | Yes | No | **0.176** | **0.325** | 5.877 | **0.9355** | **0.266** | 77.1% |
| **Temporal-Only TCN** | No | Yes | 0.230 | 0.368 | 7.373 | 0.9176 | 0.655 | 77.9% |
| **Physics-TCN (No Graph)** | No | Yes | 0.242 | 0.380 | 7.305 | 0.9118 | 0.749 | **78.4%** |

### Result Interpretation & Audit Transparency

- **Why Persistence Achieves Lowest MAE (`0.161 °C`):** Over a 60-second horizon, high pack thermal mass causes temperatures to evolve slowly during low-load/cruise intervals; a zero-variance persistence forecast avoids estimator variance on flat segments.
- **Where Graph-TCN Improves Over Deep Baselines:** Among trainable architectures, Graph-TCN obtains the lowest MAE (`0.189 °C` vs. `0.244 °C` for TCN) and the lowest worst-cell MAE (`0.272 °C` vs. `0.378 °C–0.709 °C`), cutting Temporal-Only TCN error by **17.8%** and worst-cell error by **58.5%**. However, **CNN-BiLSTM** outperforms Graph-TCN on RMSE (`0.322 °C`), $R^2$ (`0.9370`), peak error (`4.373 °C`), and Top-1 hotspot accuracy (`81.4%`), and **LSTM** achieves the lowest peak error (`4.355 °C`).
- **Ablation Physics Trade-Off:** `Graph-TCN (No Physics)` achieves lower average MAE (`0.176 °C`) and RMSE (`0.325 °C`) than `Full Graph-TCN` (`0.189 °C` / `0.334 °C`), suggesting that short-lag (`lag=2`) finite-difference derivatives on noisy thermistor streams add input variance during steady operation, whereas full features slightly improve peak max error (`5.818 °C` vs. `5.877 °C`) and Top-1 hotspot accuracy (`77.9%` vs. `77.1%`).
- **Pre-Fix vs. Clean Data Audit:** Earlier exploratory runs (preserved locally only in `results_with_faulty_sensor_backup/`, excluded from GitHub) clipped disconnected sensor `Cell_P3S11` to `80.0 °C`, causing MAE `0.215 °C`, artificial Max Error `39.933 °C`, inflated $R^2 = 0.9952$, and a trivial `100.0%` hotspot artifact. Resolving `Cell_P3S11` via spatial neighbor imputation established the clean metrics reported above. See [`docs/experiments.md`](docs/experiments.md) for the full comparison.

---

## Visualization Gallery

All publication figures below are generated by `visualization/generate_paper_plots.py` directly from `results/*.json`:

| Training & Validation Convergence | Temporal Forecast Trajectory (`Cell_P2S5`) |
| :---: | :---: |
| ![Training and Validation Loss](visualization/outputs/fig1_training_val_loss.png) | ![Actual vs Predicted Temperature](visualization/outputs/fig2_actual_vs_predicted.png) |
| **Residual Scatter Plot** | **Error Distribution Histogram** |
| ![Residual Error Plot](visualization/outputs/fig3_residual_plot.png) | ![Error Distribution Histogram](visualization/outputs/fig4_error_distribution.png) |
| **Predicted vs. Actual Parity Scatter** | **Per-Cell MAE Across All 36 Cells** |
| ![Parity Scatter Plot](visualization/outputs/fig5_parity_scatter.png) | ![Per-Cell MAE Bar Chart](visualization/outputs/fig7_per_cell_error.png) |
| **Baseline MAE Comparison** | **Ablation Study Comparison** |
| ![Baseline MAE Comparison](visualization/outputs/fig8_baseline_comparison_mae.png) | ![Ablation Study MAE Comparison](visualization/outputs/fig10_ablation_study.png) |

### 3×12 Spatial Pack Heatmaps (Ground Truth, Forecast & Error)

| Ground Truth Surface Temp (+60s) | Graph-TCN Forecast (+60s) | Spatial Prediction Error |
| :---: | :---: | :---: |
| ![Actual Pack Heatmap](visualization/outputs/fig6_pack_actual_heatmap.png) | ![Predicted Pack Heatmap](visualization/outputs/fig6_pack_pred_heatmap.png) | ![Pack Error Heatmap](visualization/outputs/fig6_pack_error_heatmap.png) |

---

## Streamlit Dashboard (`ui/app.py`)

The local interactive Streamlit dashboard reads the verified JSON results (`results/`) and renders seven analytical views:

1. **3×12 Pack Heatmap:** Interactive time-step slider displaying measured ground-truth heatmaps, Graph-TCN predictions, residual error heatmaps, and live hotspot tracking.
2. **Temperature Forecasting:** Per-cell continuous +60s trajectory plots and cell-level MAE, RMSE, max error, and MBE metrics across any of the 36 cells.
3. **Model Comparisons:** Side-by-side tabular and bar-chart comparison across Persistence, Graph-TCN, CNN-BiLSTM, GRU, LSTM, and TCN.
4. **Ablation Studies:** Controlled component ablation table and MAE bar chart.
5. **Error & Residuals:** Error histogram, residual scatter, 1:1 parity plot, per-cell error chart, and training/validation loss curves.
6. **Dataset Architecture:** Dataset cycle statistics and interactive visualization of the 3×12 spatial pack graph.
7. **Reviewer Rebuttal & Method:** Summary of methodological fixes, causal horizon formulation, and scientific scope clarifications.

Launch the dashboard locally in Windows PowerShell from the repository root:

```powershell
streamlit run ui\app.py --server.port 8501
```

Then open `http://localhost:8501` in a browser.

---

## Installation & Environment Setup

### Hardware & Memory Notes
- Models run on standard multi-core **CPUs** (`DEVICE = "cpu"` in `src/config.py`) without requiring CUDA GPUs. Inference takes ~0.51 ms per sample on CPU.
- Loading multiple Parquet cycles (`max_train_files=4, max_val_files=2, max_test_files=2`) requires ~4–8 GB RAM; loading all 410 cycles simultaneously is not recommended without streaming/chunking.

### Windows PowerShell Setup

```powershell
git clone https://github.com/kishore2846/DeepTherm-GraphTCN.git
cd DeepTherm-GraphTCN

python -m venv venv
.\venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
```

> **Note on PyTorch & PyTorch Geometric:** If installing on systems requiring specific CPU or CUDA builds, install `torch` first using the official selector at [pytorch.org](https://pytorch.org/get-started/locally/) before running `pip install -r requirements.txt`. Tested environment: Python `3.11.4`, `torch 2.10.0+cpu`, `torch-geometric 2.7.0`, `streamlit 1.55.0`.

---

## Running the Project

All scripts use relative paths anchored at `PROJECT_ROOT` (`src/config.py`). Place raw Parquet files inside `data/DeepTherm/` before executing data-loading or training scripts (`visualization/generate_paper_plots.py` and `ui/app.py` run directly using the committed `results/` files without requiring raw Parquet files).

```powershell
# 1. Verify Graph Construction & Model Forward Pass
python src\graph\build_graph.py
python src\models\graph_tcn.py

# 2. Run a Rapid Smoke Test (2 train files, 1 val, 1 test, 2 epochs)
python src\train\train_model.py --smoke_test

# 3. Train & Evaluate All Baselines and Ablations
python src\train\train_model.py --epochs 10 --max_train_files 5

# 4. Resume/Run Standardized Benchmark Pipeline
python src\train\resume_experiments.py

# 5. Regenerate All 10 Publication Plots from results/*.json
python visualization\generate_paper_plots.py

# 6. Launch Interactive Streamlit Dashboard
streamlit run ui\app.py --server.port 8501
```

---

## Repository Structure

```text
DeepTherm-GraphTCN/
├── README.md                          # Project documentation and experimental summary
├── LICENSE                            # MIT License
├── CITATION.cff                       # Software & dataset citation metadata
├── requirements.txt                   # Verified Python package dependencies
├── .gitignore                         # Exclusions for raw data, pickles, venvs, caches
│
├── docs/
│   ├── architecture.md                # System data flow, 3x12 graph, Graph-TCN layers & params
│   ├── methodology.md                 # Dataset specs, fault imputation, causal features, splits
│   ├── experiments.md                 # Clean metrics, ablation analysis, and pre-fix audit note
│   └── limitations.md                 # Surface-only scope, persistence comparison, constraints
│
├── data/
│   ├── README.md                      # Instructions for local CSUC Parquet dataset placement
│   └── DeepTherm/
│       ├── MANIFEST.TXT               # Dataset file index
│       ├── Readme.txt                 # Original CSUC/UPC dataset specification
│       └── WLTP_Driving_cycle_reference.csv
│
├── src/
│   ├── config.py                      # Hyperparameters, layout, horizon, relative paths
│   ├── data/
│   │   ├── extract_cells.py           # Sensor filtering (>85C) & spatial neighbor imputation
│   │   ├── physics_features.py        # Causal derivatives, spatial grads, Joule/power proxies
│   │   ├── dataset.py                 # Cycle-wise splitting & training-only Z-score scaler
│   │   ├── load_data.py               # Parquet file inspection helper
│   │   ├── graph_dataset.py           # Legacy prototype script (preserved)
│   │   └── sliding_window.py          # Legacy prototype script (preserved)
│   ├── graph/
│   │   └── build_graph.py             # 3x12 4-neighbor graph & normalized adjacency matrix
│   ├── models/
│   │   ├── graph_tcn.py               # SpatialGraphConv + TemporalBlock + GraphTCN (14,577 params)
│   │   ├── baselines.py               # Persistence, LSTM, GRU, TCN, CNN-BiLSTM
│   │   └── ablations.py               # TemporalOnlyTCN, GraphTCNNoPhysics, PhysicsTCNNoGraph
│   └── train/
│       ├── train_model.py             # Training loop, early stopping & CLI (--smoke_test)
│       ├── evaluate.py                # Multi-cell MAE, RMSE, MaxErr, R2, Hotspot, Latency
│       └── resume_experiments.py      # Checkpoint resume & full benchmark orchestrator
│
├── ui/
│   └── app.py                         # 7-tab Streamlit dashboard
│
├── visualization/
│   ├── plots.py                       # Matplotlib/Seaborn plotting functions
│   ├── generate_paper_plots.py        # Automated plot generator reading results/*.json
│   └── outputs/                       # Generated research figures (PNG)
│
├── results/
│   ├── model_comparison.json          # Verified test metrics across 6 benchmark models
│   ├── ablation_study.json            # Verified component ablation metrics
│   ├── training_histories.json        # Epoch-by-epoch MSE train/validation loss curves
│   └── all_results.json               # Consolidated benchmark and ablation JSON
│
├── checkpoints/                       # Saved best PyTorch state_dicts (~0.62 MB total)
│   ├── best_graph_tcn.pth
│   ├── best_lstm.pth
│   ├── best_gru.pth
│   ├── best_tcn.pth
│   ├── best_cnn_bilstm.pth
│   ├── best_ablation_no_physics.pth
│   ├── best_ablation_temporal_only.pth
│   └── best_ablation_physics_no_graph.pth
│
├── load_dataset.py                    # Standalone Parquet/pickle loader utility
└── DeeoTherm.ipynb                    # Original exploratory Jupyter notebook
```

---

## Limitations & Future Improvements

Key scope limitations documented in [`docs/limitations.md`](docs/limitations.md):
- **Surface-Only Instrumentation:** No direct internal cell core temperature labels exist in the dataset; internal core temperature estimation is outside the experimentally validated scope.
- **Persistence & Recurrent Trade-Offs:** Persistence (`0.161 °C` MAE) achieves lower average error over 60-second windows due to pack thermal inertia, and `CNN-BiLSTM` achieves lower RMSE (`0.322 °C`) and higher Top-1 hotspot accuracy (`81.4%`).
- **Cycle Coverage:** Current benchmark weights were trained/tested on a subset of WLTP cycles (`max_train_files=4, max_val_files=2, max_test_files=2`) for memory safety.
- **Future Directions:** Evaluating multi-minute forecasting horizons (5–15 min) where persistence degrades, testing across all 410 cycles including constant-current capacity checks, exploring smoothed derivative filters to reduce noise sensitivity, uncertainty quantification, and validating on embedded microcontrollers.

---

## Citation & License

This repository is licensed under the **MIT License** ([`LICENSE`](LICENSE)).

If referencing this software repository or the underlying cycling dataset:
- **Software Repository:** See [`CITATION.cff`](CITATION.cff).
- **Experimental Dataset:** J. de la Vega Hernández, J. A. Ortega Redondo, and J. R. Riba Ruiz, *"Lithium-Ion Battery Pack Cycling Dataset with CC-CV Charging and WLTP/Constant Discharge Profiles,"* Universitat Politècnica de Catalunya (CSUC CORA RDR), 2025, DOI: `10.34810/data2395` (CC BY 4.0).
