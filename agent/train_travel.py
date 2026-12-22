import time
from pathlib import Path

import numpy as np
import torch as t
from general_policy import K, encode
from torch import nn

dst = Path.cwd()

F = np.load(dst / "field.npz")["field"]


def features(a):
    return np.vstack([encode(b, F) for b in np.array_split(a, 1 + len(a) // 5000)])


def model():
    return nn.Sequential(
        nn.Linear(111, 320),
        nn.SiLU(),
        nn.Linear(320, 320),
        nn.SiLU(),
        nn.Linear(320, 320),
        nn.SiLU(),
        nn.Linear(320, 4 * K),
    )


def density(o, y):
    d = (o[:, :, 1:] - y[:, None, :]).square().sum(-1)
    return (o[:, :, 0].log_softmax(-1) - d / (2 * 0.16**2)).logsumexp(-1)


def save(net, name):
    arrays = {}
    for i, layer in enumerate(net[::2]):
        arrays["w" + str(i)] = layer.weight.detach().numpy().T.copy()
        arrays["b" + str(i)] = layer.bias.detach().numpy()
    np.savez(dst / (name + ".npz"), **arrays)


t.manual_seed(191)
name = "travel1"
data = np.load(dst / "clean191.npz")


def keys(z):
    return np.ascontiguousarray(z + np.float32(0)).view("V92").ravel()


groups = [
    (data[g], data[g + "_w"], p)
    for g, p in zip(
        ["chain", "red", "segments", "verified", "terrain"], [18, 4, 13, 16, 4]
    )
]
add = np.load(dst / "strict_add.npz")
z = add["rows"]
idx = add["idx"]
seg = np.repeat(idx[:, 0], idx[:, 1])
mask = ~np.isin(keys(z), keys(np.vstack([v[0] for v in groups])))
mask &= (z[:, 22] != 0) | (abs(z[:, 6:18]).max(1) > 0.001)
ix = np.unique(keys(z[mask]), return_index=True)[1]
z = z[mask][ix]
seg = seg[mask][ix]
w = np.maximum(100, np.bincount(seg)[seg]) ** -0.55
groups.append((z, w, 5))
roll = [np.load(dst / (n + "_good.npz")) for n in ["recoveryData1", "originRecover1"]]
fresh = np.vstack([d["rows"] for d in roll])
k, adv = np.vstack([d["values"] for d in roll]).T
importance = (np.clip(adv, 2, 14) / 4) ** 1.3
count = np.bincount(k.astype(int), importance)
weights = importance / np.maximum(count[k.astype(int)], 150) ** 0.65
groups.append((fresh, weights, 40))
assert sum(g[2] for g in groups) == 100
print("new", len(z), "segments", len(set(seg)), flush=True)
a = np.vstack([g[0] for g in groups])
assert np.isfinite(a).all() and all(w is None or len(w) == len(z) for z, w, _ in groups)
print("rows", len(a), [len(g[0]) for g in groups], flush=True)
net = model()
x = t.from_numpy(features(a))
y = t.from_numpy(a[:, 20:23] / 3)
opt = t.optim.AdamW(net.parameters(), lr=0.0018)
for ep in range(14):
    start = time.monotonic()
    if ep in (9, 12):
        opt.param_groups[0]["lr"] *= 0.3
    offset = 0
    batch = []
    for z, w, pct in groups:
        n = 10240 * pct
        ix = (
            t.randperm(len(z))[:n]
            if w is None
            else t.multinomial(t.as_tensor(w), n, True)
        )
        batch.append(ix + offset)
        offset += len(z)
    order = t.cat(batch)
    total = 0
    for ix in order[t.randperm(len(order))].split(2048):
        loss = -density(net(x[ix]).view(-1, K, 4), y[ix]).mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
        total += float(loss.detach())
    print(ep + 1, total / 500, round(time.monotonic() - start, 2), flush=True)
save(net, name)
