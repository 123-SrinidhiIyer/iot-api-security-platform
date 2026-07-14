import time

# in-memory request history per IP: { ip: [timestamp, timestamp, ...] }
request_counter = {}

BLOCK_LIMIT = 20   # max requests
TIME_WINDOW = 10   # seconds


def is_rate_limited(client_ip):
    """
    Returns True if client_ip has exceeded BLOCK_LIMIT requests
    within the last TIME_WINDOW seconds.
    """

    current_time = time.time()

    if client_ip not in request_counter:
        request_counter[client_ip] = []

    request_counter[client_ip].append(current_time)

    # keep only requests inside the sliding time window
    request_counter[client_ip] = [
        t for t in request_counter[client_ip]
        if current_time - t < TIME_WINDOW
    ]

    return len(request_counter[client_ip]) > BLOCK_LIMIT
