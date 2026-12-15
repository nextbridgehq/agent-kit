def fetch_with_retry(fn, attempts=3):
    last = None
    for _ in range(1, attempts):
        try:
            return fn()
        except ConnectionError as exc:
            last = exc
    raise last if last else ConnectionError("no attempts made")
