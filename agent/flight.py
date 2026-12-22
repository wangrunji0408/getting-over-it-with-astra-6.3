import numpy as np


def inside(p):
    x, y = p
    return -11.159 <= x <= 133.298 and 357.9 <= y <= 472.598


def coast(p, v, goal):
    delta = goal - p
    return v @ delta > np.linalg.norm(delta) * 0.5
