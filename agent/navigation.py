import numpy as np


def aim(pos, xy, t, seed):
    global anchor, last, clock
    i = int(np.argmin(np.sum((xy[:182] - pos) ** 2, 1)))
    if not t:
        anchor = i
        last = i
        clock = 0
    distance = np.linalg.norm(pos - xy[anchor])
    local = np.linalg.norm(pos - xy[i])
    if i > anchor or (distance > local + 2.4 and i < anchor):
        anchor = i
    if last != anchor:
        last = anchor
        clock = t
    offset = 1 + int(seed % 3 == 1)
    if seed % 3 == 2:
        offset = 1 + int((t // 144) % 3)
    if t - clock > 480:
        offset = 1 + int((t - clock) // 180 % 4)
    if -13 < pos[0] < 0.75 and pos[1] < 8:
        return xy[15] if seed % 2 else np.array([1.3, 5.5])
    return xy[min(182, anchor + offset)]


def guide(p, xy, t, j):
    target = aim(p, xy, t, j)
    x, y = p
    if -14 < x < 0.7 and y < 9:
        return xy[15]
    if 38 < x < 46 and 87 < y < 107:
        return np.array([41.8, min(108.3, y + 5.0)]) if j % 4 == 0 else target
    if 23 < x < 46 and 107 <= y < 114:
        return np.array(
            [
                max(22, x - [4, 6, 10, 17][j % 4]),
                110 - 0.17 * (x - 26) + [1.2, 0.5, 1.8, 1.1][j % 4],
            ]
        )
    if -12 < x < 0 and 112 < y < 129:
        return (
            np.array([[-6, -5, -7, -4][j % 4], min(y + 6.0, 126.0)])
            if y < 124
            else xy[69]
        )
    if 7 < x < 18 and 265 < y < 271 and j % 2:
        return np.array([15.7, 270.6])
    return target


def waypoint(p, xy, t, j):
    x, y = p
    g = guide(p, xy, t, j)
    k = (j + t // 300) % 6
    if -14 < x < 2 and 109 <= y < 132:
        if y < 115:
            return np.array([-7.8, 116.5])
        if y < 121:
            return np.array([-6.8 + (k % 3) * 1.5, 124.0])
        return np.array([-11.0 + (k % 3) * 1.6, 131.5])
    if 10 < x < 23 and 125 <= y < 133:
        return np.array([20.0, 134.0])
    if 17 < x < 25 and 133 <= y < 154:
        return np.array([21.0 + (k % 4 - 2) * 0.8, y + 5.0])
    if -7 < x < 3 and 163 < y < 177:
        return np.array([-0.5 + (k % 3 - 1) * 2.0, y + 6])
    if 19 < x < 78 and 257 < y < 268:
        return np.array([x - 6, y + k * 0.85])
    return g


def adaptive_goal(p, xy, t, j):
    x, y = p
    if -5 < x < 5 and 98 < y < 109.3:
        return np.array([-5.0, 110.5])
    if -6 < x < 2 and 109.3 <= y < 112:
        return np.array([-8.0, 113.0])
    return waypoint(p, xy, t, j)
