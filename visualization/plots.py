import os
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np

# Apply clean academic styling
plt.rcParams["font.sans-serif"] = "DejaVu Sans"
plt.rcParams["axes.edgecolor"] = "#cccccc"
plt.rcParams["axes.linewidth"] = 0.8


def plot_training_loss(history, title="Training vs Validation Loss", save_path=None):
    """Plots training and validation loss curves across epochs."""
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=150)
    train_loss = history.get("train_loss", [])
    val_loss = history.get("val_loss", [])
    epochs = range(1, len(train_loss) + 1)

    ax.plot(epochs, train_loss, "o-", color="#1f77b4", label="Training Loss (MSE)", linewidth=2, markersize=4)
    ax.plot(epochs, val_loss, "s-", color="#ff7f0e", label="Validation Loss (MSE)", linewidth=2, markersize=4)

    ax.set_xlabel("Epoch", fontsize=11, fontweight="bold")
    ax.set_ylabel("Loss (MSE, °C²)", fontsize=11, fontweight="bold")
    ax.set_title(title, fontsize=12, fontweight="bold", pad=12)
    ax.legend(frameon=True, facecolor="white", framealpha=0.9)
    ax.grid(True, linestyle="--", alpha=0.5)

    fig.tight_layout()
    if save_path:
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        fig.savefig(save_path, bbox_inches="tight")
    return fig


def plot_actual_vs_predicted(y_true, y_pred, cell_name="Cell_P1S1", max_points=200, save_path=None):
    """Plots actual vs predicted future temperature over time series samples."""
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
    n = min(len(y_true), max_points)
    t = np.arange(n)

    ax.plot(t, y_true[:n], label=f"Measured Ground Truth ({cell_name})", color="#2ca02c", linewidth=2.2)
    ax.plot(t, y_pred[:n], label=f"Graph-TCN Forecast (+60s)", color="#d62728", linestyle="--", linewidth=2.0)

    ax.set_xlabel("Time Step (Sample Index)", fontsize=11, fontweight="bold")
    ax.set_ylabel("Surface Temperature (°C)", fontsize=11, fontweight="bold")
    ax.set_title(f"Temperature Forecasting: Actual vs Predicted ({cell_name})", fontsize=12, fontweight="bold", pad=12)
    ax.legend(frameon=True, facecolor="white", framealpha=0.9)
    ax.grid(True, linestyle="--", alpha=0.5)

    fig.tight_layout()
    if save_path:
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        fig.savefig(save_path, bbox_inches="tight")
    return fig


def plot_error_distribution(y_true, y_pred, save_path=None):
    """Plots residual prediction error histogram and KDE."""
    errors = (np.array(y_pred) - np.array(y_true)).flatten()
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=150)

    sns.histplot(errors, bins=35, kde=True, color="#3498db", edgecolor="black", alpha=0.6, ax=ax)
    mean_err = np.mean(errors)
    std_err = np.std(errors)

    ax.axvline(0, color="black", linestyle="--", linewidth=1.5, label="Zero Bias Line")
    ax.axvline(mean_err, color="red", linestyle=":", linewidth=2, label=f"Mean Error: {mean_err:+.3f} °C")

    ax.set_xlabel("Prediction Error (°C) [Predicted - Actual]", fontsize=11, fontweight="bold")
    ax.set_ylabel("Sample Frequency", fontsize=11, fontweight="bold")
    ax.set_title(f"Prediction Error Distribution (μ={mean_err:+.3f}°C, σ={std_err:.3f}°C)", fontsize=12, fontweight="bold", pad=12)
    ax.legend(frameon=True, facecolor="white")
    ax.grid(True, linestyle="--", alpha=0.5)

    fig.tight_layout()
    if save_path:
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        fig.savefig(save_path, bbox_inches="tight")
    return fig


def plot_residuals(y_true, y_pred, save_path=None):
    """Plots residual errors vs actual temperature to verify absence of non-linear bias."""
    y_true_flat = np.array(y_true).flatten()
    y_pred_flat = np.array(y_pred).flatten()
    residuals = y_pred_flat - y_true_flat

    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=150)
    ax.scatter(y_true_flat, residuals, alpha=0.4, color="#8e44ad", edgecolors="none", s=25)
    ax.axhline(0, color="black", linestyle="--", linewidth=1.5)

    ax.set_xlabel("Measured Actual Temperature (°C)", fontsize=11, fontweight="bold")
    ax.set_ylabel("Residual Error (°C) [Pred - Actual]", fontsize=11, fontweight="bold")
    ax.set_title("Residual Error vs Actual Temperature", fontsize=12, fontweight="bold", pad=12)
    ax.grid(True, linestyle="--", alpha=0.5)

    fig.tight_layout()
    if save_path:
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        fig.savefig(save_path, bbox_inches="tight")
    return fig


def plot_scatter(y_true, y_pred, save_path=None):
    """Parity scatter plot: Predicted vs Actual Temperature with 1:1 line."""
    y_true_f = np.array(y_true).flatten()
    y_pred_f = np.array(y_pred).flatten()

    fig, ax = plt.subplots(figsize=(6, 5), dpi=150)
    ax.scatter(y_true_f, y_pred_f, alpha=0.4, color="#16a085", edgecolors="none", s=20)

    min_val = min(np.min(y_true_f), np.min(y_pred_f)) - 0.5
    max_val = max(np.max(y_true_f), np.max(y_pred_f)) + 0.5
    ax.plot([min_val, max_val], [min_val, max_val], "r--", linewidth=1.8, label="Ideal 1:1 Parity")

    ax.set_xlim([min_val, max_val])
    ax.set_ylim([min_val, max_val])
    ax.set_xlabel("Actual Measured Temperature (°C)", fontsize=11, fontweight="bold")
    ax.set_ylabel("Predicted Future Temperature (°C)", fontsize=11, fontweight="bold")
    ax.set_title("Predicted vs Actual Parity Plot", fontsize=12, fontweight="bold", pad=12)
    ax.legend(loc="upper left", frameon=True)
    ax.grid(True, linestyle="--", alpha=0.5)

    fig.tight_layout()
    if save_path:
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        fig.savefig(save_path, bbox_inches="tight")
    return fig


def plot_pack_3x12_heatmap(temps_36, title="Battery Pack 3x12 Surface Temperature (°C)", cmap="coolwarm", save_path=None, vmin=None, vmax=None):
    """
    Renders the exact 3x12 physical battery pack layout:
    Rows: Parallel branches P1, P2, P3
    Cols: Series positions S1 through S12
    """
    grid = np.array(temps_36).reshape(3, 12)
    fig, ax = plt.subplots(figsize=(11, 3.8), dpi=150)

    sns.heatmap(
        grid,
        annot=True,
        fmt=".1f",
        cmap=cmap,
        ax=ax,
        cbar_kws={"label": "Temperature (°C)"},
        xticklabels=[f"S{i}" for i in range(1, 13)],
        yticklabels=["P1", "P2", "P3"],
        linewidths=0.5,
        linecolor="#dddddd",
        vmin=vmin,
        vmax=vmax
    )

    ax.set_title(title, fontsize=12, fontweight="bold", pad=12)
    ax.set_xlabel("Series Cell Position (Columns S1 - S12)", fontsize=10, fontweight="bold")
    ax.set_ylabel("Parallel Branch", fontsize=10, fontweight="bold")

    fig.tight_layout()
    if save_path:
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        fig.savefig(save_path, bbox_inches="tight")
    return fig


def plot_per_cell_error(per_cell_mae, save_path=None):
    """Bar chart of MAE for each of the 36 cells, highlighting the worst-performing cell."""
    fig, ax = plt.subplots(figsize=(12, 4.5), dpi=150)
    cells = [f"P{(i//12)+1}S{(i%12)+1}" for i in range(36)]
    errors = np.array(per_cell_mae)

    worst_idx = np.argmax(errors)
    colors = ["#e74c3c" if i == worst_idx else "#3498db" for i in range(36)]

    ax.bar(cells, errors, color=colors, edgecolor="black", linewidth=0.5)
    ax.axhline(np.mean(errors), color="#2c3e50", linestyle="--", linewidth=1.5, label=f"Mean Pack MAE: {np.mean(errors):.3f} °C")

    ax.set_xticks(range(36))
    ax.set_xticklabels(cells, rotation=90, fontsize=8)
    ax.set_ylabel("MAE (°C)", fontsize=11, fontweight="bold")
    ax.set_title(f"Per-Cell Prediction Error Across Pack (Worst Cell: {cells[worst_idx]} - {errors[worst_idx]:.3f} °C)", fontsize=12, fontweight="bold", pad=12)
    ax.legend(frameon=True)
    ax.grid(True, axis="y", linestyle="--", alpha=0.5)

    fig.tight_layout()
    if save_path:
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        fig.savefig(save_path, bbox_inches="tight")
    return fig


def plot_baseline_comparison(comp_dict, metric="mae", save_path=None):
    """Bar plot comparing proposed model against baseline models."""
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
    models = list(comp_dict.keys())
    values = [comp_dict[m][metric] for m in models]

    metric_names = {
        "mae": "Mean Absolute Error (MAE, °C)",
        "rmse": "Root Mean Squared Error (RMSE, °C)",
        "max_error": "Maximum Absolute Error (°C)",
        "hotspot_accuracy": "Hotspot Detection Accuracy (%)"
    }

    colors = ["#2ecc71" if "Proposed" in m else "#95a5a6" for m in models]
    bars = ax.bar(models, values, color=colors, edgecolor="black", width=0.55)

    for bar, val in zip(bars, values):
        fmt = f"{val:.1f}%" if "accuracy" in metric else f"{val:.3f}"
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.01 * max(values), fmt, ha="center", va="bottom", fontsize=9, fontweight="bold")

    ax.set_ylabel(metric_names.get(metric, metric.upper()), fontsize=11, fontweight="bold")
    ax.set_title(f"Model Comparison: {metric_names.get(metric, metric.upper())}", fontsize=12, fontweight="bold", pad=12)
    ax.set_xticklabels(models, rotation=25, ha="right", fontsize=9)
    ax.grid(True, axis="y", linestyle="--", alpha=0.5)

    fig.tight_layout()
    if save_path:
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        fig.savefig(save_path, bbox_inches="tight")
    return fig


def plot_ablation_comparison(ablation_dict, metric="mae", save_path=None):
    """Bar plot comparing Full Graph-TCN against ablation variants."""
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
    models = list(ablation_dict.keys())
    values = [ablation_dict[m][metric] for m in models]

    colors = ["#27ae60" if "Proposed" in m else "#e67e22" for m in models]
    bars = ax.bar(models, values, color=colors, edgecolor="black", width=0.55)

    for bar, val in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.01 * max(values), f"{val:.3f}", ha="center", va="bottom", fontsize=9, fontweight="bold")

    ax.set_ylabel("MAE (°C)", fontsize=11, fontweight="bold")
    ax.set_title("Ablation Study: Component Contribution (MAE)", fontsize=12, fontweight="bold", pad=12)
    ax.set_xticklabels(models, rotation=25, ha="right", fontsize=9)
    ax.grid(True, axis="y", linestyle="--", alpha=0.5)

    fig.tight_layout()
    if save_path:
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        fig.savefig(save_path, bbox_inches="tight")
    return fig
