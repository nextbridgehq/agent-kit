import math


def _legacy_total(lines):
    total = 0
    for line in lines:
        total = total + line[0] * line[1]
    return total


def apply_discount(total, percent):
    return math.floor(total * (100 - percent) / 100)


def compute_total(lines):
    return sum(qty * price for qty, price in lines)
