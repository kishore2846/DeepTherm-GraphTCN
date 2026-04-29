import matplotlib.pyplot as plt
import numpy as np


# 1️⃣ Training Loss Curve
def plot_training_loss(train_loss, val_loss):
    plt.figure()
    plt.plot(train_loss, label="Training Loss")
    plt.plot(val_loss, label="Validation Loss")
    plt.xlabel("Epoch")
    plt.ylabel("Loss")
    plt.title("Training vs Validation Loss")
    plt.legend()
    plt.grid(True)
    return plt


# 2️⃣ Actual vs Predicted Temperature
def plot_actual_vs_predicted(y_true, y_pred):
    plt.figure()
    plt.plot(y_true, label="Actual Temperature")
    plt.plot(y_pred, label="Predicted Temperature")
    plt.xlabel("Time / Sample")
    plt.ylabel("Temperature (°C)")
    plt.title("Actual vs Predicted Core Temperature")
    plt.legend()
    plt.grid(True)
    return plt


# 3️⃣ Error vs Time
def plot_error_vs_time(y_true, y_pred):
    error = np.array(y_pred) - np.array(y_true)

    plt.figure()
    plt.plot(error)
    plt.xlabel("Time / Sample")
    plt.ylabel("Prediction Error (°C)")
    plt.title("Prediction Error vs Time")
    plt.grid(True)
    return plt


# 4️⃣ Predicted vs Actual Scatter
def plot_scatter(y_true, y_pred):
    plt.figure()
    plt.scatter(y_true, y_pred, alpha=0.6)

    min_val = min(min(y_true), min(y_pred))
    max_val = max(max(y_true), max(y_pred))

    plt.plot([min_val, max_val], [min_val, max_val], linestyle='--')

    plt.xlabel("Actual Temperature")
    plt.ylabel("Predicted Temperature")
    plt.title("Predicted vs Actual Temperature")
    plt.grid(True)
    return plt


# 5️⃣ Error Distribution Histogram
def plot_error_distribution(y_true, y_pred):
    error = np.array(y_pred) - np.array(y_true)

    plt.figure()
    plt.hist(error, bins=30)
    plt.xlabel("Prediction Error (°C)")
    plt.ylabel("Frequency")
    plt.title("Error Distribution")
    plt.grid(True)
    return plt


# 6️⃣ Residual Plot
def plot_residuals(y_true, y_pred):
    residuals = np.array(y_true) - np.array(y_pred)

    plt.figure()
    plt.scatter(y_true, residuals, alpha=0.6)
    plt.axhline(0)

    plt.xlabel("Actual Temperature")
    plt.ylabel("Residual Error")
    plt.title("Residual Plot")
    plt.grid(True)
    return plt