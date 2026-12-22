def stage(x, y):
    if y < 80:
        return -1
    if y < 105:
        return 0
    if y < 116:
        return 1 if x > 25 else 2 if x > 14 else 3 if x > 1 else 4 if x > -5 else 5
    if y < 124 and x >= 0:
        return 3
    if y < 126 and x < 0:
        return 6
    if y < 131 and x < -5:
        return 7
    if y < 142:
        if x < -3:
            return 8
        if x < 8:
            return 9
        if x < 16:
            return 10
        if y < 132:
            return 11
        return 12
    if y < 151:
        return 13
    if y < 162:
        return 14
    if y < 174:
        return 15 if x > 5 else 16
    if y < 258:
        return 17 + int((y - 174) // 8)
    if y < 272:
        return 28 + sum(x < b for b in [70, 56, 43, 31, 20, 14])
    return 35 + int((y - 272) // 8)
