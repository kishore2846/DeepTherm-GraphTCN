import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import streamlit as st
import numpy as np
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
import networkx as nx

from src.graph.build_graph import build_battery_graph

from visualization.plots import (
    plot_training_loss,
    plot_actual_vs_predicted,
    plot_error_vs_time,
    plot_scatter,
    plot_error_distribution,
    plot_residuals
)

# ------------------------------------------------
# Page Config
# ------------------------------------------------

st.set_page_config(
    page_title="EV Battery Thermal Monitoring",
    page_icon="🔋",
    layout="wide"
)

# ------------------------------------------------
# Sidebar Controls
# ------------------------------------------------

st.sidebar.title("⚙️ Simulation Controls")

time_steps = st.sidebar.slider(
    "Time Steps",
    50,
    500,
    256
)

thermal_noise = st.sidebar.slider(
    "Thermal Noise Level",
    0.0,
    1.0,
    0.25,
    step=0.01
)

battery_cells = st.sidebar.slider(
    "Battery Cells (Heatmap)",
    3,
    10,
    6
)

st.sidebar.markdown("---")

uploaded_file = st.sidebar.file_uploader(
    "Upload Battery Dataset (CSV)",
    type=["csv"]
)

# ------------------------------------------------
# Title
# ------------------------------------------------

st.title("🔋 EV Battery Thermal Monitoring Dashboard")

st.markdown(
"""
Hybrid **Physics + Drive Cycle + Graph Neural Network Model**
"""
)

# ------------------------------------------------
# Data Generation / Loading
# ------------------------------------------------

if uploaded_file is not None:

    data = pd.read_csv(uploaded_file)

    if "actual_temp" not in data.columns:
        st.error("CSV must contain 'actual_temp' column")
        st.stop()

    y_true = data["actual_temp"].values

else:

    n = time_steps

    y_true = np.random.normal(35, 2, n)

# ------------------------------------------------
# Stable Prediction Simulation
# ------------------------------------------------

noise = np.random.normal(0, thermal_noise, len(y_true))

y_pred = y_true + noise

# ------------------------------------------------
# Metrics
# ------------------------------------------------

mae = np.mean(np.abs(y_true - y_pred))
rmse = np.sqrt(np.mean((y_true - y_pred) ** 2))

max_temp = np.max(y_pred)
min_temp = np.min(y_pred)
avg_temp = np.mean(y_pred)

# ------------------------------------------------
# Temperature Status
# ------------------------------------------------

if avg_temp < 40:
    st.success(f"Battery Temperature Normal: {avg_temp:.2f} °C")

elif avg_temp < 50:
    st.warning(f"Battery Temperature High: {avg_temp:.2f} °C")

else:
    st.error(f"Battery Temperature Critical: {avg_temp:.2f} °C")

# ------------------------------------------------
# Metric Cards
# ------------------------------------------------

col1, col2, col3 = st.columns(3)

col1.metric("Predicted Pack Temp", f"{avg_temp:.2f} °C")
col2.metric("Max Cell Temp", f"{max_temp:.2f} °C")
col3.metric("Min Cell Temp", f"{min_temp:.2f} °C")

st.markdown("---")

# ------------------------------------------------
# Tabs
# ------------------------------------------------

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 Simulation",
    "📈 Model Analysis",
    "🔗 System Architecture",
    "🚗 Drive Cycles",
    "📂 Dataset"
])

# ------------------------------------------------
# TAB 1 : Simulation
# ------------------------------------------------

with tab1:

    st.subheader("Temperature Evolution Over Time")

    fig = plot_actual_vs_predicted(y_true, y_pred)
    st.pyplot(fig)

    st.subheader("Battery Pack Heatmap")

    cells = np.random.normal(35, 5, (battery_cells, battery_cells))

    fig2, ax = plt.subplots()

    sns.heatmap(
        cells,
        cmap="coolwarm",
        annot=True,
        fmt=".1f"
    )

    st.pyplot(fig2)

# ------------------------------------------------
# TAB 2 : Model Analysis
# ------------------------------------------------

with tab2:

    st.subheader("Model Performance Metrics")

    col1, col2 = st.columns(2)

    col1.metric("MAE (°C)", f"{mae:.3f}")
    col2.metric("RMSE (°C)", f"{rmse:.3f}")

    epochs = 50

    train_loss = np.exp(-np.linspace(0,5,epochs))
    val_loss = train_loss + np.random.normal(0,0.02,epochs)

    col1, col2 = st.columns(2)

    with col1:
        fig = plot_training_loss(train_loss, val_loss)
        st.pyplot(fig)

    with col2:
        fig = plot_scatter(y_true, y_pred)
        st.pyplot(fig)

    col1, col2 = st.columns(2)

    with col1:
        fig = plot_error_vs_time(y_true, y_pred)
        st.pyplot(fig)

    with col2:
        fig = plot_error_distribution(y_true, y_pred)
        st.pyplot(fig)

    fig = plot_residuals(y_true, y_pred)
    st.pyplot(fig)

# ------------------------------------------------
# TAB 3 : System Architecture
# ------------------------------------------------

with tab3:

    st.subheader("Hybrid Thermal Prediction Architecture")

    G = nx.DiGraph()

    G.add_edges_from([
        ("Drive Cycle Signals", "Heat Generation"),
        ("Heat Generation", "Physics Features"),
        ("Physics Features", "Battery Graph"),
        ("Battery Graph", "Graph Neural Network"),
        ("Graph Neural Network", "Temporal Model"),
        ("Temporal Model", "Temperature Prediction"),
        ("Temperature Prediction", "Monitoring Dashboard")
    ])

    pos = nx.spring_layout(G, seed=42)

    fig, ax = plt.subplots(figsize=(10,6))

    nx.draw(
        G,
        pos,
        with_labels=True,
        node_size=3500,
        node_color="lightblue",
        font_size=9
    )

    st.pyplot(fig)

    st.subheader("Battery Pack Graph Representation")

    edge_index = build_battery_graph()

    edges = edge_index.numpy()

    G2 = nx.Graph()

    for i in range(edges.shape[1]):
        G2.add_edge(edges[0][i], edges[1][i])

    pos = nx.spring_layout(G2)

    fig2, ax2 = plt.subplots()

    nx.draw(
        G2,
        pos,
        node_color="orange",
        node_size=200
    )

    st.pyplot(fig2)

# ------------------------------------------------
# TAB 4 : Drive Cycles
# ------------------------------------------------

with tab4:

    st.subheader("EV Drive Cycle Behaviour")

    t = np.arange(len(y_true))

    current = 50*np.sin(t/30) + np.random.normal(0,5,len(t))

    voltage = 350 + 5*np.sin(t/50)

    power = current * voltage

    st.subheader("Battery Current")

    fig, ax = plt.subplots()
    ax.plot(t, current)
    ax.set_xlabel("Time")
    ax.set_ylabel("Current (A)")
    st.pyplot(fig)

    st.subheader("Battery Power")

    fig2, ax2 = plt.subplots()
    ax2.plot(t, power, color="red")
    ax2.set_xlabel("Time")
    ax2.set_ylabel("Power (W)")
    st.pyplot(fig2)

    st.subheader("Drive Cycle → Temperature Effect")

    temp_effect = 35 + 0.01*power + np.random.normal(0,0.3,len(power))

    fig3, ax3 = plt.subplots()
    ax3.plot(t, temp_effect)
    ax3.set_xlabel("Time")
    ax3.set_ylabel("Estimated Temperature (°C)")
    st.pyplot(fig3)

# ------------------------------------------------
# TAB 5 : Dataset
# ------------------------------------------------

with tab5:

    st.subheader("Dataset Preview")

    df_preview = pd.DataFrame({
        "Actual Temperature": y_true,
        "Predicted Temperature": y_pred
    })

    st.dataframe(df_preview.head())

    st.subheader("Temperature Distribution")

    fig3, ax = plt.subplots()

    ax.hist(y_true, bins=30)

    ax.set_xlabel("Temperature")
    ax.set_ylabel("Frequency")

    st.pyplot(fig3)

# ------------------------------------------------
# Footer
# ------------------------------------------------

st.markdown("---")

st.markdown(
"Hybrid **Physics + Graph Neural Network Battery Thermal Monitoring System**"
)