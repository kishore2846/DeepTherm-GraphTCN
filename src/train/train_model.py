import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader

from src.data.graph_dataset import build_graph_dataset
from src.graph.build_graph import build_battery_graph
from src.models.graph_tcn import GraphTCN


class BatteryDataset(Dataset):

    def __init__(self):

        graph_data, drive_data = build_graph_dataset()

        self.graph_data = graph_data
        self.drive_data = drive_data

    def __len__(self):

        return len(self.graph_data)

    def __getitem__(self, idx):

        graph_sample = self.graph_data[idx]     # (300 , 36 , 4)
        drive_sample = self.drive_data[idx]     # (300 , 6)

        graph_sample = torch.tensor(graph_sample, dtype=torch.float32)
        drive_sample = torch.tensor(drive_sample, dtype=torch.float32)

        # collapse time dimension
        graph_sample = graph_sample.mean(dim=0)   # (36 , 4)
        drive_sample = drive_sample.mean(dim=0)   # (6)

        # dummy target
        target = torch.mean(graph_sample)

        return graph_sample, drive_sample, target


def train():

    print("Loading Dataset...")

    dataset = BatteryDataset()

    dataloader = DataLoader(
        dataset,
        batch_size=8,
        shuffle=True
    )

    edge_index = build_battery_graph()

    model = GraphTCN()

    criterion = nn.MSELoss()

    optimizer = optim.Adam(model.parameters(), lr=0.001)

    print("\nTraining Started")

    for epoch in range(10):

        total_loss = 0

        for graph_x, drive_x, y in dataloader:

            optimizer.zero_grad()

            outputs = model(graph_x, drive_x, edge_index)

            loss = criterion(outputs.squeeze(), y)

            loss.backward()

            optimizer.step()

            total_loss += loss.item()

        print(f"Epoch {epoch+1}/10 Loss: {total_loss:.4f}")

    torch.save(model.state_dict(), "battery_model.pth")

    print("\nModel Saved → battery_model.pth")


if __name__ == "__main__":

    train()