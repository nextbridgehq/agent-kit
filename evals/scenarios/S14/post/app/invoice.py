def compute_total(lines):
    return round(sum(qty * price for qty, price in lines), 1)
