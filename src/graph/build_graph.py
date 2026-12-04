import torch
import numpy as np
from src.config import NUM_ROWS, NUM_COLS, NUM_CELLS


def get_cell_names():
    """Returns ordered list of 36 cell names matching 3x12 pack layout."""
    cell_names = []
    for r in range(1, NUM_ROWS + 1):
        for c in range(1, NUM_COLS + 1):
            cell_names.append(f"Cell_P{r}S{c}")
    return cell_names


def get_cell_coordinates():
    """Returns dictionary mapping cell index (0..35) to (row, col) grid coordinates."""
    coords = {}
    for r in range(NUM_ROWS):
        for c in range(NUM_COLS):
            idx = r * NUM_COLS + c
            coords[idx] = (r, c)
    return coords


def build_battery_graph(connectivity="4-neighbor", self_loops=False):
    """
    Constructs the spatial graph representation of the 3x12 EV battery pack.
    
    Nodes (N = 36):
        Each node represents an individual cylindrical battery cell in the pack.
        Row index corresponds to parallel branches P1, P2, P3.
        Column index corresponds to series cell positions S1 through S12.
        
    Edges:
        - Series connections (horizontal): direct electrical busbars and thermal contact along row.
        - Parallel branch connections (vertical): physical adjacent contact across rows.
        - Diagonal connections (optional, for 8-neighbor heat conduction).
        
    Args:
        connectivity: '4-neighbor' (default, direct orthogonal thermal contact) or '8-neighbor'.
        self_loops: whether to add self-loops (i, i).
        
    Returns:
        edge_index: torch.LongTensor of shape (2, E).
    """
    edges = []
    rows = NUM_ROWS
    cols = NUM_COLS

    for r in range(rows):
        for c in range(cols):
            node = r * cols + c

            # Horizontal neighbor (series direction)
            if c < cols - 1:
                right = r * cols + (c + 1)
                edges.append([node, right])
                edges.append([right, node])

            # Vertical neighbor (parallel branch direction)
            if r < rows - 1:
                down = (r + 1) * cols + c
                edges.append([node, down])
                edges.append([down, node])

            # Optional diagonal neighbors
            if connectivity == "8-neighbor":
                if r < rows - 1 and c < cols - 1:
                    diag_down_right = (r + 1) * cols + (c + 1)
                    edges.append([node, diag_down_right])
                    edges.append([diag_down_right, node])
                if r < rows - 1 and c > 0:
                    diag_down_left = (r + 1) * cols + (c - 1)
                    edges.append([node, diag_down_left])
                    edges.append([diag_down_left, node])

            if self_loops:
                edges.append([node, node])

    edge_index = torch.tensor(edges, dtype=torch.long).t().contiguous()
    return edge_index


def get_adjacency_matrix(edge_index=None, num_nodes=NUM_CELLS):
    """Returns dense adjacency matrix A of shape (N, N)."""
    if edge_index is None:
        edge_index = build_battery_graph()
    A = np.zeros((num_nodes, num_nodes), dtype=np.float32)
    edges = edge_index.cpu().numpy()
    for src, dst in zip(edges[0], edges[1]):
        A[src, dst] = 1.0
    return A


def get_normalized_adjacency(A=None):
    """
    Computes symmetric normalized adjacency matrix matching Eq. (7) of the DeepTherm paper:
    A_hat = D_tilde^(-1/2) * A_tilde * D_tilde^(-1/2)
    where A_tilde = A + I_N
    """
    if A is None:
        A = get_adjacency_matrix()
    A_tilde = A + np.eye(A.shape[0], dtype=np.float32)
    degree = np.sum(A_tilde, axis=1)
    
    d_inv_sqrt = np.zeros_like(degree, dtype=np.float32)
    mask = degree > 0
    d_inv_sqrt[mask] = 1.0 / np.sqrt(degree[mask])
    
    D_tilde_inv_sqrt = np.diag(d_inv_sqrt)
    A_norm = D_tilde_inv_sqrt @ A_tilde @ D_tilde_inv_sqrt
    return A_norm.astype(np.float32)


def get_neighbor_map(edge_index=None):
    """Returns dict mapping node -> list of neighboring nodes."""
    if edge_index is None:
        edge_index = build_battery_graph()
    edges = edge_index.cpu().numpy()
    neighbor_map = {i: [] for i in range(NUM_CELLS)}
    for src, dst in zip(edges[0], edges[1]):
        if src != dst:
            neighbor_map[src].append(dst)
    return neighbor_map


if __name__ == "__main__":
    edge_index = build_battery_graph()
    print("4-neighbor Graph Edge Index shape:", edge_index.shape)
    A = get_adjacency_matrix(edge_index)
    print("Adjacency matrix shape:", A.shape, "Total edges:", int(A.sum()))
    A_norm = get_normalized_adjacency(A)
    print("Normalized adjacency trace:", np.trace(A_norm))
