import numpy as np


def features(a):
    pos = a[:, :2]
    w = np.array([0.09, 0.25, 0.56, 1.1, 2.2, 4.5], dtype="f")
    phi = (pos[:, :, None] * w).reshape(len(a), -1)
    z = a / np.array([55, 220, 2, 2, 2, 2, 6, 8, 16, 16, 2, 2, 2], dtype="f")
    return np.c_[
        z.clip(-4, 4),
        np.sin(phi),
        np.cos(phi),
        z[:, 2:4] * z[:, 10:12],
        z[:, 6:8] * z[:, 10:12],
    ]


def predict(model, a):
    h = features(a)
    for i in range(4):
        h = h @ model["w" + str(i)] + model["b" + str(i)]
        if i < 3:
            h = np.maximum(h, 0)
    return h


if __name__ == "__main__":
    from pathlib import Path

    import torch
    from torch import nn

    torch.set_num_threads(6)
    torch.manual_seed(307)
    root = Path.cwd()
    z = np.load(root / "outcomes1.npz")["a"].astype("f")
    x = torch.from_numpy(features(z[:, :13]))
    y = torch.from_numpy(z[:, 13:].copy())
    del z
    net = nn.Sequential(
        nn.Linear(x.shape[1], 128),
        nn.ReLU(),
        nn.Linear(128, 128),
        nn.ReLU(),
        nn.Linear(128, 96),
        nn.ReLU(),
        nn.Linear(96, 3),
    )
    opt = torch.optim.AdamW(net.parameters(), lr=0.002)
    n = len(x) - 50000
    for epoch in range(10):
        if epoch == 7:
            opt.param_groups[0]["lr"] = 0.0006
        for j in torch.randperm(n).split(4096):
            loss = (net(x[j]) - y[j]).square().mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
        with torch.no_grad():
            print(epoch, (net(x[n:]) - y[n:]).square().mean(0), flush=True)
        params = {}
        for i, m in enumerate(net[::2]):
            params["w" + str(i)] = m.weight.detach().numpy().T.copy()
            params["b" + str(i)] = m.bias.detach().numpy()
        np.savez(root / "risk1.npz", **params)
