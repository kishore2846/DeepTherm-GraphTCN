import torch
import torch.nn as nn
from src.models.graph_tcn import GraphTCN
from src.models.baselines import TCNModel
from src.config import NUM_CELLS


class TemporalOnlyTCN(nn.Module):
    """
    Ablation 1: Temporal-Only TCN.
    Evaluates temporal modeling with physics features but WITHOUT graph message passing.
    """
    def __init__(self, node_features=7, drive_features=6, channels=32):
        super(TemporalOnlyTCN, self).__init__()
        self.model = TCNModel(node_features=node_features, drive_features=drive_features, channels=channels)

    def forward(self, node_x, drive_x, edge_index=None, current_temp=None):
        return self.model(node_x, drive_x, edge_index=edge_index, current_temp=current_temp)


class GraphTCNNoPhysics(nn.Module):
    """
    Ablation 2: Graph-TCN without Physics-Inspired Features.
    Uses spatial graph convolution + temporal convolution, but ONLY on raw sensor signals:
    - Node features: [T_surface, V_cell, I_cell] (3 features, omitting dT/dt, spatial gradient, vertical gradient, Joule heat)
    - Drive features: [Current, Voltage] (2 features, omitting Power, I^2, SoC, Chamber temp)
    """
    def __init__(self, channels=32):
        super(GraphTCNNoPhysics, self).__init__()
        self.model = GraphTCN(node_features=3, drive_features=2, spatial_channels=channels, temporal_channels=channels)

    def forward(self, node_x, drive_x, edge_index=None, current_temp=None):
        # Extract raw sensor subsets
        # node_x features: 0: T_surface, 4: V_cell, 5: I_cell
        raw_node_x = torch.index_select(node_x, dim=-1, index=torch.tensor([0, 4, 5], device=node_x.device))
        # drive_x features: 0: Current, 1: Voltage
        raw_drive_x = torch.index_select(drive_x, dim=-1, index=torch.tensor([0, 1], device=drive_x.device))
        return self.model(raw_node_x, raw_drive_x, edge_index=edge_index, current_temp=current_temp)


class PhysicsTCNNoGraph(nn.Module):
    """
    Ablation 3: Physics-Inspired Features with Temporal TCN, but WITHOUT Graph Convolution.
    Tests whether physics features alone suffice without topological graph message passing.
    """
    def __init__(self, node_features=7, drive_features=6, channels=32):
        super(PhysicsTCNNoGraph, self).__init__()
        self.model = TCNModel(node_features=node_features, drive_features=drive_features, channels=channels)

    def forward(self, node_x, drive_x, edge_index=None, current_temp=None):
        return self.model(node_x, drive_x, edge_index=edge_index, current_temp=current_temp)
