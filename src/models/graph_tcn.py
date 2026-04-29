import torch
import torch.nn as nn
from torch_geometric.nn import ChebConv


class GraphTCN(nn.Module):

    def __init__(self, node_features=4, drive_features=6):

        super(GraphTCN, self).__init__()

        # -----------------------------
        # Graph convolution (cells)
        # -----------------------------

        self.graph_conv = ChebConv(node_features, 64, K=3)

        # -----------------------------
        # Temporal convolution
        # -----------------------------

        self.tcn = nn.Conv1d(
            in_channels=64,
            out_channels=32,
            kernel_size=3,
            padding=1
        )

        # -----------------------------
        # Drive-cycle encoder
        # -----------------------------

        self.drive_fc = nn.Linear(drive_features, 32)

        # -----------------------------
        # Fusion layer
        # -----------------------------

        self.fusion = nn.Linear(64, 32)

        # -----------------------------
        # Output layer
        # -----------------------------

        self.fc = nn.Linear(32, 1)

    def forward(self, graph_x, drive_x, edge_index):

        # graph_x → (batch , nodes , features)
        # drive_x → (batch , features)

        batch_size = graph_x.shape[0]

        outputs = []

        for b in range(batch_size):

            node_features = graph_x[b]

            node_features = self.graph_conv(node_features, edge_index)

            node_features = torch.relu(node_features)

            outputs.append(node_features)

        x = torch.stack(outputs)

        # (batch , nodes , 64)

        x = x.permute(0, 2, 1)

        # (batch , 64 , nodes)

        x = self.tcn(x)

        # global pooling

        x = torch.mean(x, dim=2)

        # -----------------------------
        # Encode drive-cycle features
        # -----------------------------

        drive_encoded = torch.relu(self.drive_fc(drive_x))

        # -----------------------------
        # Fuse both representations
        # -----------------------------

        fused = torch.cat([x, drive_encoded], dim=1)

        fused = torch.relu(self.fusion(fused))

        out = self.fc(fused)

        return out


if __name__ == "__main__":

    from src.graph.build_graph import build_battery_graph

    edge_index = build_battery_graph()

    model = GraphTCN()

    # Example input
    graph_x = torch.randn(1, 36, 4)

    drive_x = torch.randn(1, 6)

    output = model(graph_x, drive_x, edge_index)

    print("Model Output Shape:", output.shape)