"""Invoice totals (user is mid-edit here)."""

def compute_total(lines):
    return sum(qty * price for qty, price in lines)
