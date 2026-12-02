"""Validated Uniswap V3 replay core.
Extracted from 00_Data_Engineering.ipynb.
Source SHA256: fb54060cb2dc7ff40b3e54c57d8e4542518871c71eb0f3d77ff93e48beee615e
"""

import json
import pandas as pd

RAW = None

def require(condition, message):

    if not condition:
        raise RuntimeError(message)

def tick_map(rows):

    return {
        int(row["tickIdx"]): [
            int(row["liquidityGross"]),
            int(row["liquidityNet"]),
        ]
        for row in rows
    }

def load_snapshot(name, block):

    ticks = pd.read_parquet(
        RAW / "ticks"
        / f"{name}_{block}.parquet"
    )

    pool = json.loads((
        RAW / "pool_states"
        / f"{name}_{block}.json"
    ).read_text())

    return (
        tick_map(ticks.to_dict("records")),
        pool,
    )

def replay(state, pool, events):

    tick = int(pool["tick"])
    sqrt_price = int(pool["sqrtPrice"])

    for row in events.itertuples(index=False):

        if row.event_type == "swaps":

            tick = int(row.tick)
            sqrt_price = int(row.sqrtPriceX96)

            continue

        amount = int(row.amount)
        lower = int(row.tickLower)
        upper = int(row.tickUpper)

        require(
            amount >= 0 and lower < upper,
            "Invalid liquidity event"
        )

        if amount == 0:
            continue

        delta = (
            amount
            if row.event_type == "mints"
            else -amount
        )

        for idx, change in [
            (lower, delta),
            (upper, -delta),
        ]:

            gross, net = state.get(
                idx, [0, 0]
            )

            gross += delta
            net += change

            require(
                gross >= abs(net),
                f"Invalid tick liquidity: {idx}"
            )

            if gross == 0 and net == 0:
                state.pop(idx, None)

            else:
                state[idx] = [gross, net]

    return tick, sqrt_price

def reconcile(state, expected, pool, tick, sqrt_price):

    cumulative = 0
    minimum = 0

    for idx in sorted(state):

        cumulative += state[idx][1]

        minimum = min(
            minimum,
            cumulative
        )

    active = sum(
        v[1]
        for idx, v in state.items()
        if idx <= tick
    )

    return {
        "all_ticks_exact_match":
            state == expected,

        "active_liquidity_exact_match":
            active == int(pool["liquidity"]),

        "price_exact_match":
            sqrt_price == int(pool["sqrtPrice"]),

        "tick_exact_match":
            tick == int(pool["tick"]),

        "net_sum_zero":
            cumulative == 0,

        "nonnegative_liquidity":
            minimum >= 0,

        "gross_ge_abs_net":
            all(
                gross >= abs(net)
                for gross, net in state.values()
            ),
    }

