# System Architecture

This document details the implemented software and neural network architecture of **DeepTherm**, verified directly against `src/config.py`, `src/graph/build_graph.py`, `src/models/graph_tcn.py`, `src/models/baselines.py`, and `src/models/ablations.py`.

## 1. End-to-End Data Flow

1. **Parquet Cycle Loading (`src/data/dataset.py`)**: Reads cycle-level Apache Parquet telemetry files from `DATA_PATH` (`data/DeepTherm/`) and partitions files strictly by cycle ID into disjoint training, validation, and testing splits via `get_cycle_file_splits()`.
2. **Sensor Cleaning & Cell Extraction (`src/data/extract_cells.py`)**: Extracts top and bottom thermistor series (`Temperature_Cell_Top_P{p}S{s} [degC]`, `Temperature_Cell_Bottom_P{p}S{s} [degC]`), cell voltages, and branch currents for all 36 cells ($3 \times 12$). Out-of-range disconnect readings ($< 0^\circ\text{C}$ or $> 85^\circ\text{C}$, such as the ~650°C fault code on `Cell_P3S11`) are masked as `NaN` and recovered using healthy twin sensors or spatial grid-neighbor imputation.
3. **Causal Feature Engineering (`src/data/physics_features.py`)**:
   - Constructs per-node feature tensors $\mathbf{X}_{\text{node}} \in \mathbb{R}^{T \times 36 \times 7}$ using strictly backward-looking derivatives and spatial neighbor deviations.
   - Constructs pack-level drive context tensors $\mathbf{X}_{\text{drive}} \in \mathbb{R}^{T \times 6}$ from total pack current, voltage, power, Joule heating proxy, SoC, and chamber temperature.
4. **Windowing & Normalization (`ThermalDataPipeline`)**: Slices causal lookback windows ($W = 50$ steps, $20.0\text{ s}$) paired with +60.0 s future targets ($H = 150$ steps) at stride 25. Z-score statistics are fitted strictly on training windows and reused unchanged on validation and test windows.
5. **Spatio-Temporal Inference (`GraphTCN`)**: Processes spatial diffusion at every lookback step via `SpatialGraphConv`, temporal dynamics via residual dilated `TemporalBlock` modules, global drive signals via 1D convolution, and outputs all 36 cell surface temperatures simultaneously via residual delta prediction.

---

## 2. Battery Pack Graph Topology (`src/graph/build_graph.py`)

The battery pack contains $N = 36$ Panasonic NCR18650B cells organized into 3 parallel branches (`P1`–`P3`) and 12 series positions (`S1`–`S12`):

- **Node Indexing**: Cell $(r, c)$ with $r \in \{0, 1, 2\}$ and $c \in \{0, \dots, 11\}$ maps to node index $i = 12r + c$.
- **Edge Construction**: `build_battery_graph(connectivity="4-neighbor", self_loops=False)` builds bidirectional edges:
  - Horizontal edges (series connections along a branch): $(r, c) \leftrightarrow (r, c \pm 1)$ ($3 \times 11 \times 2 = 66$ directed edges).
  - Vertical edges (parallel branch thermal adjacency): $(r, c) \leftrightarrow (r \pm 1, c)$ ($2 \times 12 \times 2 = 48$ directed edges).
  - Total directed edges in `edge_index`: $E = 114$ (`torch.LongTensor` of shape `(2, 114)`).
- **Normalized Adjacency Operator**: `get_normalized_adjacency()` computes the symmetric normalized adjacency matrix with self-loops:

$$\tilde{\mathbf{A}} = \mathbf{A} + \mathbf{I}_{36}, \qquad \tilde{D}_{ii} = \sum_{j=1}^{36} \tilde{A}_{ij}, \qquad \hat{\mathbf{A}} = \tilde{\mathbf{D}}^{-1/2} \tilde{\mathbf{A}} \tilde{\mathbf{D}}^{-1/2}$$

Nodes therefore have augmented degrees $\tilde{D}_{ii} \in \{3, 4, 5\}$ (corner cells: 2 neighbors + self-loop = 3; edge cells: 3 neighbors + self-loop = 4; interior cells: 4 neighbors + self-loop = 5).

---

## 3. Graph-TCN Architecture (`src/models/graph_tcn.py`)

| Module | Layer Configuration | Input Shape | Output Shape |
| :--- | :--- | :--- | :--- |
| **`SpatialGraphConv`** | Vectorized $\hat{\mathbf{A}} \mathbf{X}$, `Linear(7 -> 32)`, `ReLU` | `(B, 50, 36, 7)` | `(B, 50, 36, 32)` |
| **`tcn_block1`** | 2× causal `Conv1d(32 -> 32, k=3, d=1)`, `ReLU`, `Dropout(0.1)` + residual | `(B*36, 32, 50)` | `(B*36, 32, 50)` |
| **`tcn_block2`** | 2× causal `Conv1d(32 -> 32, k=3, d=2)`, `ReLU`, `Dropout(0.1)` + residual | `(B*36, 32, 50)` | `(B*36, 32, 50)` |
| **Temporal Readout** | Last causal timestep extraction `temp_out[:, :, -1]` | `(B*36, 32, 50)` | `(B, 36, 32)` |
| **`drive_conv`** | `Conv1d(6 -> 16, k=3, p=1)`, `ReLU`, `AdaptiveAvgPool1d(1)`, `Flatten` | `(B, 6, 50)` | `(B, 16)` |
| **`fusion`** | Concatenate `[temp_repr, drive_repr]` -> `Linear(48 -> 32)`, `ReLU`, `Dropout(0.1)` | `(B, 36, 48)` | `(B, 36, 32)` |
| **`head`** | `Linear(32 -> 1)` predicting $\Delta T_i$, added to `current_temp` | `(B, 36, 32)` | `(B, 36)` |

### Vectorized Spatial Propagation

Rather than iterating across batch items $B$ and timesteps $W$ in Python loops, `SpatialGraphConv` stores $\hat{\mathbf{A}} \in \mathbb{R}^{36 \times 36}$ as a registered PyTorch buffer and evaluates `torch.matmul(self.A_norm, x)` directly over tensor `(B, W, 36, F)`, followed by a shared linear projection and ReLU activation.

### Residual Delta Learning

When `residual_delta=True` and `current_temp` ($\mathbf{T}(t)$) is provided, the network predicts the 60-second thermal increment $\Delta \hat{\mathbf{T}}$ and returns:

$$\hat{\mathbf{y}}_{t+H} = \mathbf{T}(t) + \Delta \hat{\mathbf{T}}$$

### Trainable Parameter Counts (Verified)

| Model Class | Trainable Parameters | Implementation File |
| :--- | ---: | :--- |
| `GraphTCN` (Proposed) | 14,577 | `src/models/graph_tcn.py` |
| `LSTMModel` | 32,513 | `src/models/baselines.py` |
| `GRUModel` | 24,785 | `src/models/baselines.py` |
| `CNNBiLSTMModel` | 20,289 | `src/models/baselines.py` |
| `TCNModel` | 13,953 | `src/models/baselines.py` |
| `TemporalOnlyTCN` | 13,953 | `src/models/ablations.py` |
| `GraphTCNNoPhysics` | 14,257 | `src/models/ablations.py` |
| `PhysicsTCNNoGraph` | 13,953 | `src/models/ablations.py` |

*(Note: `GraphTCN` and `GraphTCNNoPhysics` state dictionaries also store the fixed 1,296-entry $36 \times 36$ normalized adjacency buffer `A_norm`.)*

---

## 4. Model Interfaces

All deep learning models and baselines expose a uniform PyTorch `forward` signature in `src/train/evaluate.py` and `src/train/train_model.py`:

```python
preds = model(node_x, drive_x, edge_index=edge_index, current_temp=current_temp)
```

- `node_x`: `torch.FloatTensor` of shape `(B, 50, 36, 7)`
- `drive_x`: `torch.FloatTensor` of shape `(B, 50, 6)`
- `edge_index`: optional `torch.LongTensor` of shape `(2, 114)`
- `current_temp`: optional `torch.FloatTensor` of shape `(B, 36)` representing measured cell surface temperatures at the end of the lookback window
- **Returns**: `preds` of shape `(B, 36)` in degrees Celsius ($^\circ\text{C}$).
