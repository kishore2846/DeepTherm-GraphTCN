import os
from pathlib import Path

# Base Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = os.path.join(PROJECT_ROOT, "data", "DeepTherm")
RESULTS_DIR = os.path.join(PROJECT_ROOT, "results")
CHECKPOINT_DIR = os.path.join(PROJECT_ROOT, "checkpoints")
VIS_OUTPUT_DIR = os.path.join(PROJECT_ROOT, "visualization", "outputs")

os.makedirs(RESULTS_DIR, exist_ok=True)
os.makedirs(CHECKPOINT_DIR, exist_ok=True)
os.makedirs(VIS_OUTPUT_DIR, exist_ok=True)

# Hardware & Reproducibility
SEED = 42
DEVICE = "cpu"  # Torch CPU execution

# Battery Pack Layout
NUM_ROWS = 3       # Parallel branches (P1, P2, P3)
NUM_COLS = 12      # Series cells per branch (S1 - S12)
NUM_CELLS = NUM_ROWS * NUM_COLS  # 36 cells total

# Sampling & Temporal Horizon Configuration
SAMPLING_INTERVAL_SEC = 0.4  # Raw sensor sampling interval (~2.5 Hz)
LOOKBACK_STEPS = 50          # 50 steps * 0.4s = 20.0 seconds historical lookback
FORECAST_HORIZON_SEC = 60.0  # Target forecast horizon: 60 seconds into the future
FORECAST_HORIZON_STEPS = int(round(FORECAST_HORIZON_SEC / SAMPLING_INTERVAL_SEC))  # 150 steps
WINDOW_STRIDE = 25           # Stride for extracting windows (10 seconds between windows)

# Training Hyperparameters
BATCH_SIZE = 32
EPOCHS = 15
LEARNING_RATE = 0.001
WEIGHT_DECAY = 1e-4
PATIENCE = 4  # Early stopping patience

# Temperature Sensor Bounds (filtering hardware/comms sensor glitches)
TEMP_MIN_VALID = 0.0
TEMP_MAX_VALID = 80.0
