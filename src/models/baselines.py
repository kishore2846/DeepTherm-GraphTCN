import torch
import torch.nn as nn
from src.config import NUM_CELLS
from src.models.graph_tcn import TemporalBlock


class PersistenceModel(nn.Module):
    """
    Persistence Baseline:
    Predicts that future cell surface temperature at t + H equals current measured temperature at t.
    Crucial benchmark for battery thermal systems characterized by significant thermal inertia.
    """

    def __init__(self):
        super(PersistenceModel, self).__init__()

    def forward(self, node_x, drive_x, edge_index=None, current_temp=None):
        if current_temp is None:
            # Fallback to feature 0 (T_surface) of the last lookback timestep
            return node_x[:, -1, :, 0]
        return current_temp


class LSTMModel(nn.Module):
    """
    Recurrent Neural Network Baseline: Multi-Cell LSTM.
    Captures temporal sequence dynamics for all 36 cells independently (without graph spatial modeling).
    """

    def __init__(
        self,
        node_features=7,
        drive_features=6,
        hidden_dim=48,
        num_layers=2,
        num_cells=NUM_CELLS,
        dropout=0.1,
        residual_delta=True
    ):
        super(LSTMModel, self).__init__()
        self.num_cells = num_cells
        self.residual_delta = residual_delta
        input_dim = node_features + drive_features

        self.lstm = nn.LSTM(
            input_size=input_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0
        )
        self.head = nn.Sequential(
            nn.Linear(hidden_dim, 32),
            nn.ReLU(),
            nn.Linear(32, 1)
        )

    def forward(self, node_x, drive_x, edge_index=None, current_temp=None):
        B, W, N, F_n = node_x.shape
        # Broadcast drive features across all cells
        drive_expanded = drive_x.unsqueeze(2).expand(-1, -1, N, -1)   # (B, W, N, F_d)
        cell_inputs = torch.cat([node_x, drive_expanded], dim=-1)      # (B, W, N, F_n + F_d)

        # Reshape to (B * N, W, Input_Dim)
        cell_inputs = cell_inputs.permute(0, 2, 1, 3).reshape(B * N, W, -1)
        lstm_out, _ = self.lstm(cell_inputs)                           # (B*N, W, hidden_dim)
        last_step = lstm_out[:, -1, :]                                 # (B*N, hidden_dim)

        delta_T = self.head(last_step).squeeze(-1).reshape(B, N)       # (B, N)
        if self.residual_delta and current_temp is not None:
            return current_temp + delta_T
        return delta_T


class GRUModel(nn.Module):
    """
    Gated Recurrent Unit (GRU) Baseline.
    Efficient gated temporal modeling for multi-cell EV battery forecasting.
    """

    def __init__(
        self,
        node_features=7,
        drive_features=6,
        hidden_dim=48,
        num_layers=2,
        num_cells=NUM_CELLS,
        dropout=0.1,
        residual_delta=True
    ):
        super(GRUModel, self).__init__()
        self.num_cells = num_cells
        self.residual_delta = residual_delta
        input_dim = node_features + drive_features

        self.gru = nn.GRU(
            input_size=input_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0
        )
        self.head = nn.Sequential(
            nn.Linear(hidden_dim, 32),
            nn.ReLU(),
            nn.Linear(32, 1)
        )

    def forward(self, node_x, drive_x, edge_index=None, current_temp=None):
        B, W, N, F_n = node_x.shape
        drive_expanded = drive_x.unsqueeze(2).expand(-1, -1, N, -1)
        cell_inputs = torch.cat([node_x, drive_expanded], dim=-1)

        cell_inputs = cell_inputs.permute(0, 2, 1, 3).reshape(B * N, W, -1)
        gru_out, _ = self.gru(cell_inputs)
        last_step = gru_out[:, -1, :]

        delta_T = self.head(last_step).squeeze(-1).reshape(B, N)
        if self.residual_delta and current_temp is not None:
            return current_temp + delta_T
        return delta_T


class TCNModel(nn.Module):
    """
    Standard Temporal Convolutional Network (TCN) Baseline.
    Temporal dilated causal convolutions without spatial graph connectivity.
    """

    def __init__(
        self,
        node_features=7,
        drive_features=6,
        channels=32,
        num_cells=NUM_CELLS,
        dropout=0.1,
        residual_delta=True
    ):
        super(TCNModel, self).__init__()
        self.num_cells = num_cells
        self.residual_delta = residual_delta
        input_dim = node_features + drive_features

        self.in_proj = nn.Conv1d(input_dim, channels, kernel_size=1)
        self.tcn1 = TemporalBlock(channels, channels, kernel_size=3, dilation=1, dropout=dropout)
        self.tcn2 = TemporalBlock(channels, channels, kernel_size=3, dilation=2, dropout=dropout)
        self.head = nn.Sequential(
            nn.Linear(channels, 32),
            nn.ReLU(),
            nn.Linear(32, 1)
        )

    def forward(self, node_x, drive_x, edge_index=None, current_temp=None):
        B, W, N, F_n = node_x.shape
        drive_expanded = drive_x.unsqueeze(2).expand(-1, -1, N, -1)
        cell_inputs = torch.cat([node_x, drive_expanded], dim=-1)      # (B, W, N, F_total)

        # Reshape to (B * N, F_total, W) for Conv1d
        cell_inputs = cell_inputs.permute(0, 2, 3, 1).reshape(B * N, -1, W)
        x = self.in_proj(cell_inputs)
        x = self.tcn1(x)
        x = self.tcn2(x)
        last_step = x[:, :, -1]                                        # (B*N, channels)

        delta_T = self.head(last_step).squeeze(-1).reshape(B, N)
        if self.residual_delta and current_temp is not None:
            return current_temp + delta_T
        return delta_T


class CNNBiLSTMModel(nn.Module):
    """
    Hybrid CNN-BiLSTM Baseline (often cited in battery thermal literature).
    Combines 1D CNN for local temporal feature extraction with Bidirectional LSTM for sequence context.
    """

    def __init__(
        self,
        node_features=7,
        drive_features=6,
        cnn_channels=32,
        lstm_hidden=32,
        num_cells=NUM_CELLS,
        dropout=0.1,
        residual_delta=True
    ):
        super(CNNBiLSTMModel, self).__init__()
        self.num_cells = num_cells
        self.residual_delta = residual_delta
        input_dim = node_features + drive_features

        self.cnn = nn.Sequential(
            nn.Conv1d(input_dim, cnn_channels, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.Dropout(dropout)
        )
        self.bilstm = nn.LSTM(
            input_size=cnn_channels,
            hidden_size=lstm_hidden,
            batch_first=True,
            bidirectional=True
        )
        self.head = nn.Sequential(
            nn.Linear(lstm_hidden * 2, 32),
            nn.ReLU(),
            nn.Linear(32, 1)
        )

    def forward(self, node_x, drive_x, edge_index=None, current_temp=None):
        B, W, N, F_n = node_x.shape
        drive_expanded = drive_x.unsqueeze(2).expand(-1, -1, N, -1)
        cell_inputs = torch.cat([node_x, drive_expanded], dim=-1)

        cell_inputs = cell_inputs.permute(0, 2, 3, 1).reshape(B * N, -1, W) # (B*N, In_dim, W)
        cnn_feat = self.cnn(cell_inputs).permute(0, 2, 1)                  # (B*N, W, cnn_channels)
        lstm_out, _ = self.bilstm(cnn_feat)                                # (B*N, W, lstm_hidden*2)
        last_step = lstm_out[:, -1, :]

        delta_T = self.head(last_step).squeeze(-1).reshape(B, N)
        if self.residual_delta and current_temp is not None:
            return current_temp + delta_T
        return delta_T
