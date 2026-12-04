import numpy as np
import torch
import time
from sklearn.metrics import r2_score


def evaluate_model(model, dataloader, edge_index=None, device="cpu"):
    """
    Evaluates model on dataloader and computes comprehensive battery thermal metrics.
    
    Metrics:
        - mae: Mean Absolute Error (°C)
        - rmse: Root Mean Squared Error (°C)
        - max_error: Maximum Absolute Error (°C)
        - mbe: Mean Bias Error (°C)
        - r2: Coefficient of Determination R²
        - per_cell_mae: Array of shape (36,) with MAE for each cell
        - per_cell_rmse: Array of shape (36,) with RMSE for each cell
        - worst_cell_idx: Index of cell with highest MAE
        - worst_cell_mae: MAE of the worst cell
        - hotspot_accuracy: % accuracy in identifying the exact hottest cell in the pack
        - hotspot_top3_accuracy: % accuracy that true hottest cell is within model's top 3
        - hotspot_mae: MAE on the hottest cell (°C)
        - latency_ms: Mean inference latency per sample (ms)
    """
    model.eval()
    all_preds = []
    all_targets = []
    latencies = []

    with torch.no_grad():
        for node_x, drive_x, y, current_temp in dataloader:
            node_x = node_x.to(device)
            drive_x = drive_x.to(device)
            current_temp = current_temp.to(device)

            start_t = time.perf_counter()
            if edge_index is not None:
                preds = model(node_x, drive_x, edge_index=edge_index.to(device), current_temp=current_temp)
            else:
                preds = model(node_x, drive_x, current_temp=current_temp)
            end_t = time.perf_counter()

            latencies.append((end_t - start_t) * 1000.0 / len(y))
            all_preds.append(preds.cpu().numpy())
            all_targets.append(y.numpy())

    preds_arr = np.concatenate(all_preds, axis=0)     # (N_samples, 36)
    targets_arr = np.concatenate(all_targets, axis=0) # (N_samples, 36)

    errors = preds_arr - targets_arr                   # (N_samples, 36)
    abs_errors = np.abs(errors)

    mae = float(np.mean(abs_errors))
    rmse = float(np.sqrt(np.mean(errors ** 2)))
    max_error = float(np.max(abs_errors))
    mbe = float(np.mean(errors))

    # Overall R2 score
    r2 = float(r2_score(targets_arr.flatten(), preds_arr.flatten()))

    # Per-cell metrics
    per_cell_mae = np.mean(abs_errors, axis=0).tolist()
    per_cell_rmse = np.sqrt(np.mean(errors ** 2, axis=0)).tolist()

    worst_cell_idx = int(np.argmax(per_cell_mae))
    worst_cell_mae = float(per_cell_mae[worst_cell_idx])

    # Hotspot detection evaluation
    actual_hotspots = np.argmax(targets_arr, axis=1)    # Index of hottest cell in each sample
    pred_hotspots = np.argmax(preds_arr, axis=1)        # Index of predicted hottest cell
    hotspot_accuracy = float(np.mean(actual_hotspots == pred_hotspots) * 100.0)

    # Top-3 Hotspot evaluation
    top3_preds = np.argsort(preds_arr, axis=1)[:, -3:]   # Top 3 predicted indices
    top3_match = [actual_hotspots[i] in top3_preds[i] for i in range(len(actual_hotspots))]
    hotspot_top3_accuracy = float(np.mean(top3_match) * 100.0)

    # MAE on hottest cell specifically
    hotspot_actual_temps = np.max(targets_arr, axis=1)
    hotspot_pred_temps = preds_arr[np.arange(len(preds_arr)), actual_hotspots]
    hotspot_mae = float(np.mean(np.abs(hotspot_actual_temps - hotspot_pred_temps)))

    mean_latency = float(np.mean(latencies)) if latencies else 0.0

    return {
        "mae": mae,
        "rmse": rmse,
        "max_error": max_error,
        "mbe": mbe,
        "r2": r2,
        "per_cell_mae": per_cell_mae,
        "per_cell_rmse": per_cell_rmse,
        "worst_cell_idx": worst_cell_idx,
        "worst_cell_mae": worst_cell_mae,
        "hotspot_accuracy": hotspot_accuracy,
        "hotspot_top3_accuracy": hotspot_top3_accuracy,
        "hotspot_mae": hotspot_mae,
        "latency_ms": mean_latency,
        "sample_preds": preds_arr[:200].tolist(),
        "sample_targets": targets_arr[:200].tolist(),
    }
