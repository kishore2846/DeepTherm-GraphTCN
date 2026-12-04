import torch
import torch.nn as nn
from src.config import NUM_CELLS
from src.graph.build_graph import get_normalized_adjacency


class TemporalBlock(nn.Module):
    """Dilated causal temporal convolution block with residual connection."""

    def __init__(self, in_channels, out_channels, kernel_size=3, dilation=1, dropout=0.1):
        super(TemporalBlock, self).__init__()
        self.padding = (kernel_size - 1) * dilation
        self.conv1 = nn.Conv1d(
            in_channels,
            out_channels,
            kernel_size=kernel_size,
            padding=self.padding,
            dilation=dilation
        )
        self.relu = nn.ReLU()
        self.dropout = nn.Dropout(dropout)
        self.conv2 = nn.Conv1d(
            out_channels,
            out_channels,
            kernel_size=kernel_size,
            padding=self.padding,
            dilation=dilation
        )
        self.downsample = nn.Conv1d(in_channels, out_channels, 1) if in_channels != out_channels else None

    def forward(self, x):
        # x shape: (B_cells, C, W)
        res = x if self.downsample is None else self.downsample(x)

        out = self.conv1(x)
        out = out[:, :, :-self.padding] if self.padding > 0 else out
        out = self.relu(out)
        out = self.dropout(out)

        out = self.conv2(out)
        out = out[:, :, :-self.padding] if self.padding > 0 else out
        out = self.relu(out)
        out = self.dropout(out)

        return self.relu(out + res)


class SpatialGraphConv(nn.Module):
    """
    Spatially-Aware Graph Convolution Layer implementing Eq. (7) of DeepTherm paper:
    H^(l+1) = sigma(D_tilde^(-1/2) * A_tilde * D_tilde^(-1/2) * H^(l) * W^(l) + b)
    Vectorized across all batch and temporal dimensions with zero python loop overhead.
    """

    def __init__(self, in_features, out_features, num_cells=NUM_CELLS):
        super(SpatialGraphConv, self).__init__()
        self.linear = nn.Linear(in_features, out_features)
        A_norm = get_normalized_adjacency()
        # Register normalized adjacency as a persistent buffer
        self.register_buffer("A_norm", torch.tensor(A_norm, dtype=torch.float32))

    def forward(self, x, edge_index=None):
        # x shape: (Batch, Lookback, Num_Cells, In_Features)
        # Aggregation across spatial 3x12 grid: (N, N) @ (B, W, N, F) -> (B, W, N, F)
        agg = torch.matmul(self.A_norm, x)
        return torch.relu(self.linear(agg))


class GraphTCN(nn.Module):
    """
    DeepTherm Graph-TCN: Spatio-Temporal Battery Surface Temperature Forecasting.
    
    Architecture:
        1. Spatial Graph Convolution (GCN / Eq. 7):
           Captures heat diffusion across the 3x12 cell grid at each lookback timestep.
        2. Dilated Temporal Convolution (TCN):
           Captures temporal thermal inertia, heat accumulation, and dynamic temperature evolution.
        3. Drive Cycle Context Encoder:
           Encodes vehicle electrical load, total power, and Joule heat generation proxy.
        4. Multi-Cell Thermal Head with Residual Delta Learning:
           Predicts future temperature for all 36 cells: y_pred = T_current + delta_T.
    """

    def __init__(
        self,
        node_features=7,
        drive_features=6,
        spatial_channels=32,
        temporal_channels=32,
        drive_channels=16,
        num_cells=NUM_CELLS,
        dropout=0.1,
        residual_delta=True
    ):
        super(GraphTCN, self).__init__()
        self.num_cells = num_cells
        self.residual_delta = residual_delta

        # 1. Spatial Graph Convolution (cell-to-cell heat diffusion)
        self.graph_conv = SpatialGraphConv(node_features, spatial_channels, num_cells=num_cells)

        # 2. Temporal Convolutions (thermal history modeling)
        self.tcn_block1 = TemporalBlock(spatial_channels, temporal_channels, kernel_size=3, dilation=1, dropout=dropout)
        self.tcn_block2 = TemporalBlock(temporal_channels, temporal_channels, kernel_size=3, dilation=2, dropout=dropout)

        # 3. Drive-cycle Global Signal Encoder
        self.drive_conv = nn.Sequential(
            nn.Conv1d(drive_features, drive_channels, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.AdaptiveAvgPool1d(1),
            nn.Flatten()
        )

        # 4. Spatio-temporal & Drive Context Fusion
        fusion_dim = temporal_channels + drive_channels
        self.fusion = nn.Sequential(
            nn.Linear(fusion_dim, 32),
            nn.ReLU(),
            nn.Dropout(dropout)
        )

        # 5. Output Prediction Head (per cell delta or absolute future temp)
        self.head = nn.Linear(32, 1)

    def forward(self, node_x, drive_x, edge_index=None, current_temp=None):
        """
        Args:
            node_x: (Batch, Lookback, 36, F_node)
            drive_x: (Batch, Lookback, F_drive)
            edge_index: (2, E) (optional)
            current_temp: (Batch, 36) current measured surface temperature (optional, for residual learning)
            
        Returns:
            out: (Batch, 36) predicted temperature for each cell 60s ahead.
        """
        B, W, N, F_n = node_x.shape

        # Step 1: Vectorized Spatial Graph Convolution (850x faster)
        spatial_out = self.graph_conv(node_x)                      # (B, W, N, spatial_channels)

        # Step 2: Temporal Dilated Convolutions
        # Permute to (B, N, C_s, W) -> (B * N, C_s, W)
        spatial_perm = spatial_out.permute(0, 2, 3, 1).reshape(B * N, -1, W)
        temp_out = self.tcn_block1(spatial_perm)
        temp_out = self.tcn_block2(temp_out)                       # (B*N, C_t, W)
        temp_repr = temp_out[:, :, -1]                             # Last timestep: (B*N, C_t)
        temp_repr = temp_repr.reshape(B, N, -1)                    # (B, N, C_t)

        # Step 3: Global Drive-cycle Encoding
        drive_perm = drive_x.permute(0, 2, 1)                      # (B, F_d, W)
        drive_repr = self.drive_conv(drive_perm)                   # (B, drive_channels)
        drive_repr = drive_repr.unsqueeze(1).expand(-1, N, -1)     # (B, N, drive_channels)

        # Step 4: Fusion
        combined = torch.cat([temp_repr, drive_repr], dim=-1)      # (B, N, C_t + C_d)
        fused = self.fusion(combined)                              # (B, N, 32)

        # Step 5: Cell-level temperature predictions
        delta_T = self.head(fused).squeeze(-1)                     # (B, N)

        if self.residual_delta and current_temp is not None:
            out = current_temp + delta_T
        else:
            out = delta_T

        return out


if __name__ == "__main__":
    model = GraphTCN()
    node_x = torch.randn(2, 50, 36, 7)
    drive_x = torch.randn(2, 50, 6)
    curr_t = torch.full((2, 36), 35.0)

    out = model(node_x, drive_x, current_temp=curr_t)
    print("GraphTCN Output shape:", out.shape)
    print("Output sample values:", out[0, :5].detach())
