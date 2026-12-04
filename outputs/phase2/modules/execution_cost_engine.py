
import numpy as np

BPS_LEVELS = np.array(
    [1, 5, 10, 25, 50, 100, 200, 500],
    dtype=float,
)

LEFT_BPS = np.r_[0.0, BPS_LEVELS[:-1]] / 10000
RIGHT_BPS = BPS_LEVELS / 10000


def curve_quote(price, depth, quantity, side, fee):

    price = np.asarray(price, dtype=np.float64)
    depth = np.asarray(depth, dtype=np.float64)
    quantity = np.asarray(quantity, dtype=np.float64)

    price, quantity = np.broadcast_arrays(
        price, quantity
    )

    depth = np.broadcast_to(
        depth, price.shape + (8,)
    )

    if not np.isfinite(price).all():
        raise ValueError("Nonfinite spot price.")

    if not np.isfinite(depth).all():
        raise ValueError("Nonfinite depth.")

    if (
        (price <= 0).any()
        or (depth < 0).any()
        or (quantity < 0).any()
    ):
        raise ValueError("Invalid market state or order.")

    if side not in ("buy", "sell"):
        raise ValueError("Invalid side.")

    if not 0 <= fee < 1:
        raise ValueError("Invalid fee.")

    # Depth is net token1 traded marked in token0.
    # Convert to actual token1 order-size units.

    knots = depth / price[..., None]

    if side == "sell":
        knots = knots / (1 - fee)

    tolerance = 1e-12 * np.maximum(
        knots[..., -1:], 1.0
    )

    if (
        np.diff(knots, axis=-1) < -tolerance
    ).any():
        raise ValueError("Nonmonotonic depth curve.")

    knots = np.maximum.accumulate(
        knots, axis=-1
    )

    left_qty = np.concatenate(
        [np.zeros_like(knots[..., :1]), knots[..., :-1]],
        axis=-1,
    )

    width = knots - left_qty

    take = np.minimum(
        np.maximum(
            quantity[..., None] - left_qty, 0.0
        ),
        width,
    )

    # Integrate a piecewise-linear marginal
    # price-impact curve in quantity space.

    slope_term = np.divide(
        take ** 2,
        width,
        out=np.zeros_like(take),
        where=width > 0,
    )

    impact_integral = np.sum(
        LEFT_BPS * take
        + 0.5 * (RIGHT_BPS - LEFT_BPS) * slope_term,
        axis=-1,
    )

    # Bounds: monotonic marginal prices remain
    # between the two adjacent price knots.

    impact_low = np.sum(
        LEFT_BPS * take, axis=-1
    )

    impact_high = np.sum(
        RIGHT_BPS * take, axis=-1
    )

    filled = np.minimum(
        take.sum(axis=-1),
        quantity,
    )

    if side == "buy":

        cash = (
            price * (filled + impact_integral)
            / (1 - fee)
        )

        low = (
            price * (fee * filled + impact_low)
            / (1 - fee)
        )

        high = (
            price * (fee * filled + impact_high)
            / (1 - fee)
        )

    else:

        cash = (
            price * (1 - fee)
            * (filled - impact_integral)
        )

        low = price * (
            fee * filled + (1 - fee) * impact_low
        )

        high = price * (
            fee * filled + (1 - fee) * impact_high
        )

    return {
        "filled": filled,
        "cash_token0": cash,
        "unfilled": np.maximum(
            quantity - filled, 0
        ),
        "local_cost_lower_token0": low,
        "local_cost_upper_token0": high,
    }


def reconstruct_depth(
    current_depth,
    log_change_50,
    epsilon,
    fallback_shape,
):

    current_depth = np.asarray(
        current_depth, dtype=np.float64
    )

    log_change_50 = np.asarray(
        log_change_50, dtype=np.float64
    )

    anchor = current_depth[..., 4]

    future_anchor = np.maximum(
        (anchor + epsilon)
        * np.exp(log_change_50)
        - epsilon,
        0.0,
    )

    # Use a training-only reference shape if
    # current 50bps depth is exactly zero.

    shape = np.divide(
        current_depth,
        anchor[..., None],
        out=np.zeros_like(current_depth),
        where=anchor[..., None] > 0,
    )

    shape = np.where(
        anchor[..., None] > 0,
        shape,
        fallback_shape,
    )

    return (
        shape * future_anchor[..., None]
    )


def route_cost(
    price_a, depth_a,
    price_b, depth_b,
    quantity, fraction_a,
    reference_price,
    side, fee_a, fee_b,
    penalty_bps=600.0,
):

    if not 0 <= fraction_a <= 1:
        raise ValueError("Invalid route fraction.")

    a = curve_quote(
        price_a, depth_a,
        quantity * fraction_a,
        side, fee_a,
    )

    b = curve_quote(
        price_b, depth_b,
        quantity * (1 - fraction_a),
        side, fee_b,
    )

    filled = a["filled"] + b["filled"]

    cash = (
        a["cash_token0"]
        + b["cash_token0"]
    )

    unfilled = np.maximum(
        quantity - filled, 0
    )

    if side == "buy":
        trading_cost = cash - reference_price * filled
    else:
        trading_cost = reference_price * filled - cash

    marked_order = reference_price * quantity

    shortfall_cost = (
        unfilled * reference_price
        * penalty_bps / 10000
    )

    return {
        "filled": filled,
        "cash_token0": cash,
        "unfilled_fraction": unfilled / quantity,
        "full_fill": (
            unfilled <= 1e-10 * quantity
        ),
        "trading_cost_bps": (
            10000 * trading_cost / marked_order
        ),
        "penalized_cost_bps": (
            10000 * (trading_cost + shortfall_cost)
            / marked_order
        ),
    }


def empirical_crps(actual, scenarios):

    actual = np.asarray(actual, dtype=float)

    scenarios = np.asarray(
        scenarios, dtype=float
    )

    if scenarios.ndim != 2:
        raise ValueError("Expected origin x scenario matrix.")

    if len(actual) != len(scenarios):
        raise ValueError("Scenario alignment mismatch.")

    if not np.isfinite(scenarios).all():
        raise ValueError("Nonfinite scenarios.")

    m = scenarios.shape[1]

    ordered = np.sort(
        scenarios, axis=1
    )

    weights = (
        2 * np.arange(1, m + 1) - m - 1
    )

    first = np.mean(
        np.abs(
            scenarios - actual[:, None]
        ),
        axis=1,
    )

    second = (
        ordered @ weights
    ) / (m * m)

    return np.maximum(first - second, 0.0)
