import os
import sys
import json
import argparse
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim

# Ensure project root is in sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.config import (
    DEVICE,
    SEED,
    EPOCHS,
    LEARNING_RATE,
    PATIENCE,
    RESULTS_DIR,
    CHECKPOINT_DIR
)
from src.data.dataset import ThermalDataPipeline
from src.graph.build_graph import build_battery_graph
from src.models.graph_tcn import GraphTCN
from src.models.baselines import (
    PersistenceModel,
    LSTMModel,
    GRUModel,
    TCNModel,
    CNNBiLSTMModel
)
from src.models.ablations import (
    TemporalOnlyTCN,
    GraphTCNNoPhysics,
    PhysicsTCNNoGraph
)
from src.train.evaluate import evaluate_model


def set_seed(seed=SEED):
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def train_single_model(
    model,
    train_loader,
    val_loader,
    edge_index=None,
    epochs=EPOCHS,
    lr=LEARNING_RATE,
    patience=PATIENCE,
    checkpoint_path=None,
    device=DEVICE,
    model_name="Model"
):
    """Trains a single model with validation monitoring, checkpointing, and early stopping."""
    model = model.to(device)
    if edge_index is not None:
        edge_index = edge_index.to(device)

    criterion = nn.MSELoss()
    optimizer = optim.Adam(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode="min", factor=0.5, patience=2)

    best_val_loss = float("inf")
    patience_counter = 0
    history = {"train_loss": [], "val_loss": []}

    print(f"\n--- Training {model_name} (Max Epochs: {epochs}, Patience: {patience}) ---")

    for epoch in range(epochs):
        # Training
        model.train()
        train_loss = 0.0
        n_train_batches = 0

        for node_x, drive_x, y, current_temp in train_loader:
            node_x = node_x.to(device)
            drive_x = drive_x.to(device)
            y = y.to(device)
            current_temp = current_temp.to(device)

            optimizer.zero_grad()
            if edge_index is not None:
                preds = model(node_x, drive_x, edge_index=edge_index, current_temp=current_temp)
            else:
                preds = model(node_x, drive_x, current_temp=current_temp)

            loss = criterion(preds, y)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()

            train_loss += loss.item()
            n_train_batches += 1

        avg_train_loss = train_loss / max(1, n_train_batches)

        # Validation
        model.eval()
        val_loss = 0.0
        n_val_batches = 0

        with torch.no_grad():
            for node_x, drive_x, y, current_temp in val_loader:
                node_x = node_x.to(device)
                drive_x = drive_x.to(device)
                y = y.to(device)
                current_temp = current_temp.to(device)

                if edge_index is not None:
                    preds = model(node_x, drive_x, edge_index=edge_index, current_temp=current_temp)
                else:
                    preds = model(node_x, drive_x, current_temp=current_temp)

                loss = criterion(preds, y)
                val_loss += loss.item()
                n_val_batches += 1

        avg_val_loss = val_loss / max(1, n_val_batches)
        scheduler.step(avg_val_loss)

        history["train_loss"].append(avg_train_loss)
        history["val_loss"].append(avg_val_loss)

        print(f"Epoch [{epoch+1:02d}/{epochs:02d}] - Train Loss: {avg_train_loss:.4f} | Val Loss: {avg_val_loss:.4f}")

        # Checkpointing
        if avg_val_loss < best_val_loss:
            best_val_loss = avg_val_loss
            patience_counter = 0
            if checkpoint_path is not None:
                torch.save(model.state_dict(), checkpoint_path)
                print(f"  -> Checkpoint saved to {os.path.basename(checkpoint_path)} (Val Loss: {best_val_loss:.4f})")
        else:
            patience_counter += 1
            if patience_counter >= patience:
                print(f"  -> Early stopping triggered after {epoch+1} epochs.")
                break

    # Load best weights if available
    if checkpoint_path is not None and os.path.exists(checkpoint_path):
        model.load_state_dict(torch.load(checkpoint_path, map_location=device))

    return model, history


def run_experiments(
    max_train_files=6,
    max_val_files=2,
    max_test_files=2,
    epochs=12,
    patience=3,
    models_to_run=None
):
    """
    Executes full comparative benchmarking & ablation experiments.
    """
    set_seed(SEED)
    print("Initializing Data Pipeline...")
    pipeline = ThermalDataPipeline()
    train_loader, val_loader, test_loader, stats = pipeline.prepare_data(
        max_train_files=max_train_files,
        max_val_files=max_val_files,
        max_test_files=max_test_files
    )

    edge_index = build_battery_graph().to(DEVICE)

    # All defined models
    all_models = {
        # 1. Proposed Model
        "Graph-TCN (Proposed)": {
            "model": GraphTCN(),
            "use_graph": True,
            "is_trainable": True,
            "ckpt": os.path.join(CHECKPOINT_DIR, "best_graph_tcn.pth")
        },
        # 2. Baselines
        "Persistence": {
            "model": PersistenceModel(),
            "use_graph": False,
            "is_trainable": False,
            "ckpt": None
        },
        "LSTM": {
            "model": LSTMModel(),
            "use_graph": False,
            "is_trainable": True,
            "ckpt": os.path.join(CHECKPOINT_DIR, "best_lstm.pth")
        },
        "GRU": {
            "model": GRUModel(),
            "use_graph": False,
            "is_trainable": True,
            "ckpt": os.path.join(CHECKPOINT_DIR, "best_gru.pth")
        },
        "TCN": {
            "model": TCNModel(),
            "use_graph": False,
            "is_trainable": True,
            "ckpt": os.path.join(CHECKPOINT_DIR, "best_tcn.pth")
        },
        "CNN-BiLSTM": {
            "model": CNNBiLSTMModel(),
            "use_graph": False,
            "is_trainable": True,
            "ckpt": os.path.join(CHECKPOINT_DIR, "best_cnn_bilstm.pth")
        },
        # 3. Ablations
        "Ablation: Temporal-Only TCN": {
            "model": TemporalOnlyTCN(),
            "use_graph": False,
            "is_trainable": True,
            "ckpt": os.path.join(CHECKPOINT_DIR, "best_ablation_temporal_only.pth")
        },
        "Ablation: Graph-TCN (No Physics)": {
            "model": GraphTCNNoPhysics(),
            "use_graph": True,
            "is_trainable": True,
            "ckpt": os.path.join(CHECKPOINT_DIR, "best_ablation_no_physics.pth")
        },
        "Ablation: Physics-TCN (No Graph)": {
            "model": PhysicsTCNNoGraph(),
            "use_graph": False,
            "is_trainable": True,
            "ckpt": os.path.join(CHECKPOINT_DIR, "best_ablation_physics_no_graph.pth")
        }
    }

    if models_to_run is None:
        models_to_run = list(all_models.keys())

    results = {}
    histories = {}

    for name in models_to_run:
        if name not in all_models:
            continue
        cfg = all_models[name]
        m = cfg["model"]
        e_idx = edge_index if cfg["use_graph"] else None

        if cfg["is_trainable"]:
            trained_model, hist = train_single_model(
                m,
                train_loader,
                val_loader,
                edge_index=e_idx,
                epochs=epochs,
                patience=patience,
                checkpoint_path=cfg["ckpt"],
                model_name=name
            )
            histories[name] = hist
        else:
            trained_model = m
            histories[name] = {"train_loss": [], "val_loss": []}

        # Evaluate on untouched held-out test set
        print(f"\nEvaluating {name} on held-out test set...")
        metrics = evaluate_model(trained_model, test_loader, edge_index=e_idx, device=DEVICE)
        results[name] = metrics

        print(f"[{name}] Test Metrics -> MAE: {metrics['mae']:.3f} °C | RMSE: {metrics['rmse']:.3f} °C | MaxErr: {metrics['max_error']:.3f} °C | MBE: {metrics['mbe']:.3f} °C | R²: {metrics['r2']:.4f} | Hotspot Acc: {metrics['hotspot_accuracy']:.1f}%")

    # Save Results
    os.makedirs(RESULTS_DIR, exist_ok=True)

    # 1. Baseline comparisons
    baseline_names = ["Persistence", "LSTM", "GRU", "TCN", "CNN-BiLSTM", "Graph-TCN (Proposed)"]
    baseline_comp = {k: results[k] for k in baseline_names if k in results}
    with open(os.path.join(RESULTS_DIR, "model_comparison.json"), "w") as f:
        json.dump(baseline_comp, f, indent=2)

    # 2. Ablation comparisons
    ablation_names = [
        "Graph-TCN (Proposed)",
        "Ablation: Temporal-Only TCN",
        "Ablation: Graph-TCN (No Physics)",
        "Ablation: Physics-TCN (No Graph)"
    ]
    ablation_comp = {k: results[k] for k in ablation_names if k in results}
    with open(os.path.join(RESULTS_DIR, "ablation_study.json"), "w") as f:
        json.dump(ablation_comp, f, indent=2)

    # 3. Training histories
    with open(os.path.join(RESULTS_DIR, "training_histories.json"), "w") as f:
        json.dump(histories, f, indent=2)

    # 4. Overall comprehensive results
    with open(os.path.join(RESULTS_DIR, "all_results.json"), "w") as f:
        json.dump(results, f, indent=2)

    print("\n" + "=" * 60)
    print("ALL EXPERIMENTS COMPLETED SUCCESSFULLY!")
    print(f"Results saved to: {RESULTS_DIR}")
    print("=" * 60)

    return results, histories


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train and evaluate DeepTherm models")
    parser.add_argument("--smoke_test", action="store_true", help="Run rapid smoke test with minimal epochs and files")
    parser.add_argument("--epochs", type=int, default=10, help="Number of epochs")
    parser.add_argument("--max_train_files", type=int, default=5, help="Number of training cycle files")
    args = parser.parse_args()

    if args.smoke_test:
        print(">>> Running SMOKE TEST <<<")
        run_experiments(
            max_train_files=2,
            max_val_files=1,
            max_test_files=1,
            epochs=2,
            patience=2,
            models_to_run=["Persistence", "Graph-TCN (Proposed)"]
        )
    else:
        run_experiments(
            max_train_files=args.max_train_files,
            max_val_files=2,
            max_test_files=2,
            epochs=args.epochs,
            patience=3
        )
