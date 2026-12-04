import os
import sys
import json
import numpy as np
import matplotlib.pyplot as plt

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.config import RESULTS_DIR, VIS_OUTPUT_DIR
from visualization.plots import (
    plot_training_loss,
    plot_actual_vs_predicted,
    plot_error_distribution,
    plot_residuals,
    plot_scatter,
    plot_pack_3x12_heatmap,
    plot_per_cell_error,
    plot_baseline_comparison,
    plot_ablation_comparison
)


def generate_all_plots():
    os.makedirs(VIS_OUTPUT_DIR, exist_ok=True)
    print(f"Generating research-quality plots in: {VIS_OUTPUT_DIR}")

    # Load results
    comp_file = os.path.join(RESULTS_DIR, "model_comparison.json")
    ablation_file = os.path.join(RESULTS_DIR, "ablation_study.json")
    hist_file = os.path.join(RESULTS_DIR, "training_histories.json")

    if not os.path.exists(comp_file):
        print(f"Results file {comp_file} not found yet.")
        return

    with open(comp_file, "r") as f:
        comp_data = json.load(f)

    with open(ablation_file, "r") as f:
        ablation_data = json.load(f)

    with open(hist_file, "r") as f:
        hist_data = json.load(f)

    # 1. Training vs Validation Loss
    if "Graph-TCN (Proposed)" in hist_data:
        p1 = os.path.join(VIS_OUTPUT_DIR, "fig1_training_val_loss.png")
        plot_training_loss(hist_data["Graph-TCN (Proposed)"], title="Graph-TCN Training & Validation Loss", save_path=p1)
        print("Saved Fig 1: Training & Val Loss")

    # Extract sample predictions from Proposed model
    if "Graph-TCN (Proposed)" in comp_data:
        m = comp_data["Graph-TCN (Proposed)"]
        preds = np.array(m.get("sample_preds", []))
        targets = np.array(m.get("sample_targets", []))

        if len(preds) > 0 and len(targets) > 0:
            # 2. Actual vs Predicted Temperature
            p2 = os.path.join(VIS_OUTPUT_DIR, "fig2_actual_vs_predicted.png")
            plot_actual_vs_predicted(targets[:, 16], preds[:, 16], cell_name="Cell_P2S5", save_path=p2)
            print("Saved Fig 2: Actual vs Predicted")

            # 3. Residual Error Plot
            p3 = os.path.join(VIS_OUTPUT_DIR, "fig3_residual_plot.png")
            plot_residuals(targets, preds, save_path=p3)
            print("Saved Fig 3: Residuals")

            # 4. Error Distribution Histogram
            p4 = os.path.join(VIS_OUTPUT_DIR, "fig4_error_distribution.png")
            plot_error_distribution(targets, preds, save_path=p4)
            print("Saved Fig 4: Error Distribution")

            # 5. Scatter Parity Plot
            p5 = os.path.join(VIS_OUTPUT_DIR, "fig5_parity_scatter.png")
            plot_scatter(targets, preds, save_path=p5)
            print("Saved Fig 5: Parity Scatter")

            # 6. Battery Pack 3x12 Heatmap
            p6_actual = os.path.join(VIS_OUTPUT_DIR, "fig6_pack_actual_heatmap.png")
            p6_pred = os.path.join(VIS_OUTPUT_DIR, "fig6_pack_pred_heatmap.png")
            p6_err = os.path.join(VIS_OUTPUT_DIR, "fig6_pack_error_heatmap.png")

            plot_pack_3x12_heatmap(targets[50], title="Measured Actual Surface Temperature (+60s Ground Truth)", cmap="inferno", save_path=p6_actual)
            plot_pack_3x12_heatmap(preds[50], title="Graph-TCN Predicted Surface Temperature (+60s Forecast)", cmap="inferno", save_path=p6_pred)
            plot_pack_3x12_heatmap(preds[50] - targets[50], title="Prediction Error Heatmap (Pred - Actual, °C)", cmap="coolwarm", vmin=-0.5, vmax=0.5, save_path=p6_err)
            print("Saved Fig 6: Pack 3x12 Heatmaps")

            # 7. Per-Cell Prediction Error
            if "per_cell_mae" in m:
                p7 = os.path.join(VIS_OUTPUT_DIR, "fig7_per_cell_error.png")
                plot_per_cell_error(m["per_cell_mae"], save_path=p7)
                print("Saved Fig 7: Per-Cell Error")

    # 8. Baseline Model Comparison (MAE)
    p8 = os.path.join(VIS_OUTPUT_DIR, "fig8_baseline_comparison_mae.png")
    plot_baseline_comparison(comp_data, metric="mae", save_path=p8)
    print("Saved Fig 8: Baseline Comparison MAE")

    # 9. Baseline Model Comparison (Hotspot Accuracy)
    p9 = os.path.join(VIS_OUTPUT_DIR, "fig9_baseline_hotspot_accuracy.png")
    plot_baseline_comparison(comp_data, metric="hotspot_accuracy", save_path=p9)
    print("Saved Fig 9: Hotspot Accuracy Comparison")

    # 10. Ablation Study Comparison
    p10 = os.path.join(VIS_OUTPUT_DIR, "fig10_ablation_study.png")
    plot_ablation_comparison(ablation_data, metric="mae", save_path=p10)
    print("Saved Fig 10: Ablation Study")

    print("\nAll 10 publication figures generated successfully!")


if __name__ == "__main__":
    generate_all_plots()
