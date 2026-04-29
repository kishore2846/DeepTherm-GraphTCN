import torch


def build_battery_graph():

    edges = []

    rows = 3
    cols = 12

    for r in range(rows):
        for c in range(cols):

            node = r * cols + c

            # horizontal connection (series)
            if c < cols - 1:
                right = r * cols + (c + 1)
                edges.append([node, right])
                edges.append([right, node])

            # vertical connection (parallel branch)
            if r < rows - 1:
                down = (r + 1) * cols + c
                edges.append([node, down])
                edges.append([down, node])

    edge_index = torch.tensor(edges).t().contiguous()

    print("Graph Created")
    print("Edge Index Shape:", edge_index.shape)

    return edge_index


if __name__ == "__main__":

    edge_index = build_battery_graph()

    print(edge_index[:, :10])