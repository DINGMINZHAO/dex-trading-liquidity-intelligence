
"""
Uniswap V3 historical market depth.

Price convention:
    token0 per token1 (human units).

Core arithmetic:
    Python arbitrary-precision integers.

TickMath constants and fixed-point arithmetic adapted
from Uniswap/v3-core TickMath (GPL-2.0-or-later).
"""

from bisect import bisect_right
from functools import lru_cache
from fractions import Fraction
from decimal import Decimal, localcontext
from math import isqrt

Q96 = 1 << 96
FEE_DENOMINATOR = 1_000_000

MIN_TICK = -887272
MAX_TICK = 887272

MIN_SQRT_RATIO = 4295128739

MAX_SQRT_RATIO = (
    1461446703485210103287273052203988822378723970342
)

TICK_CONSTANTS = (
    0xfffcb933bd6fad37aa2d162d1a594001,
    0xfff97272373d413259a46990580e213a,
    0xfff2e50f5f656932ef12357cf3c7fdcc,
    0xffe5caca7e10e4e61c3624eaa0941cd0,
    0xffcb9843d60f6159c9db58835c926644,
    0xff973b41fa98c081472e6896dfb254c0,
    0xff2ea16466c96a3843ec78b326b52861,
    0xfe5dee046a99a2a811c461f1969c3053,
    0xfcbe86c7900a88aedcffc83b479aa3a4,
    0xf987a7253ac413176f2b074cf7815e54,
    0xf3392b0822b70005940c7a398e4b70f3,
    0xe7159475a2c29b7443b29c7fa6e889d9,
    0xd097f3bdfd2022b8845ad8f792aa5825,
    0xa9f746462d870fdf8a65dc1f90e061e5,
    0x70d869a156d2a1b890bb3df62baf32f7,
    0x31be135f97d08fd981231505542fcfa6,
    0x9aa508b5b7a84e1c677de54f3e99bc9,
    0x5d6af8dedb81196699c329225ee604,
    0x2216e584f5fa1ea926041bedfe98,
    0x48a170391f7dc42444e8fa2,
)


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


def ceil_div(a, b):

    return (a + b - 1) // b


@lru_cache(maxsize=131072)
def sqrt_ratio_at_tick(tick):

    tick = int(tick)

    require(
        MIN_TICK <= tick <= MAX_TICK,
        "Tick outside protocol limits.",
    )

    a = abs(tick)

    ratio = 1 << 128

    for i, multiplier in enumerate(TICK_CONSTANTS):

        if a & (1 << i):

            ratio = (
                ratio * multiplier
            ) >> 128

    if tick > 0:

        ratio = (
            (1 << 256) - 1
        ) // ratio

    return ceil_div(ratio, 1 << 32)


def amount0_delta(sqrt_a, sqrt_b, liquidity, round_up):

    a, b = sorted(
        [int(sqrt_a), int(sqrt_b)]
    )

    require(
        a > 0 and liquidity >= 0,
        "Invalid token0 delta.",
    )

    numerator = (
        int(liquidity) * Q96 * (b - a)
    )

    denominator = a * b

    return (
        ceil_div(numerator, denominator)
        if round_up
        else numerator // denominator
    )


def amount1_delta(sqrt_a, sqrt_b, liquidity, round_up):

    a, b = sorted(
        [int(sqrt_a), int(sqrt_b)]
    )

    require(
        a > 0 and liquidity >= 0,
        "Invalid token1 delta.",
    )

    numerator = (
        int(liquidity) * (b - a)
    )

    return (
        ceil_div(numerator, Q96)
        if round_up
        else numerator // Q96
    )


def fee_from_net_input(amount, fee_pips):

    require(
        0 <= fee_pips < FEE_DENOMINATOR,
        "Invalid fee tier.",
    )

    return ceil_div(
        amount * fee_pips,
        FEE_DENOMINATOR - fee_pips,
    )


def target_sqrt_from_bps(current_sqrt, signed_bps):

    """
    Price convention: token0 per token1.

    Positive bps:
        buy token1 with token0.
        Native sqrt price decreases.

    Negative bps:
        sell token1 for token0.
        Native sqrt price increases.

    Integer rounding does not exceed
    the requested display-price impact.
    """

    signed_bps = int(signed_bps)

    require(
        signed_bps != 0 and signed_bps > -10000,
        "Invalid bps target.",
    )

    numerator = (
        int(current_sqrt) ** 2 * 10000
    )

    denominator = 10000 + signed_bps

    target = isqrt(
        numerator // denominator
    )

    # Ceiling square root for the decreasing
    # native-price direction.

    if (
        signed_bps > 0
        and target * target * denominator < numerator
    ):

        target += 1

    require(
        MIN_SQRT_RATIO < target < MAX_SQRT_RATIO,
        "Target outside valid swap price limits.",
    )

    require(
        target != current_sqrt,
        "Target below fixed-point resolution.",
    )

    return target


def human_amount(raw, decimals):

    with localcontext() as ctx:

        ctx.prec = 100

        return format(
            Decimal(int(raw)).scaleb(-int(decimals)),
            "f",
        )


def human_fraction(value):

    value = Fraction(value)

    with localcontext() as ctx:

        ctx.prec = 80

        return format(
            Decimal(value.numerator)
            / Decimal(value.denominator),
            "f",
        )


class MarketDepthEngine:

    def __init__(self, state):

        self.state = state

        self.sqrt_price = int(
            state.sqrt_price_x96
        )

        self.tick = int(state.tick)

        self.liquidity = int(
            state.active_liquidity
        )

        self.spacing = int(state.tick_spacing)

        self.fee = int(state.fee_tier)

        require(
            self.spacing > 0,
            "Invalid tick spacing.",
        )

        self.net = {}

        for tick, values in state.ticks.items():

            tick = int(tick)

            gross, net = map(int, values)

            require(
                gross >= abs(net),
                "Invalid initialized tick.",
            )

            if gross == 0:

                require(
                    net == 0,
                    "Zero gross with nonzero net.",
                )

                continue

            require(
                tick % self.spacing == 0,
                "Misaligned initialized tick.",
            )

            self.net[tick] = net

        self.indices = sorted(self.net)

        cumulative = 0

        for tick in self.indices:

            cumulative += self.net[tick]

            require(
                cumulative >= 0,
                "Negative interval liquidity.",
            )

        require(
            cumulative == 0,
            "Liquidity net does not telescope.",
        )

        reconstructed = sum(
            net
            for tick, net in self.net.items()
            if tick <= self.tick
        )

        require(
            reconstructed == self.liquidity,
            "Active liquidity mismatch.",
        )

        require(
            sqrt_ratio_at_tick(self.tick)
            <= self.sqrt_price
            <= sqrt_ratio_at_tick(self.tick + 1),
            "Tick and sqrt price inconsistent.",
        )

    def next_boundary(self, tick, zero_for_one):

        """
        Reproduce the single-word search boundary
        using sorted initialized ticks.

        Keep empty bitmap-word boundaries:
        they can affect per-step rounding.
        """

        compressed = tick // self.spacing

        k = bisect_right(
            self.indices, tick
        )

        if zero_for_one:

            word_edge = (
                (compressed // 256)
                * 256
                * self.spacing
            )

            candidate = (
                self.indices[k - 1]
                if k > 0
                else word_edge
            )

            next_tick = max(
                word_edge, candidate
            )

        else:

            word_edge = (
                ((compressed + 1) // 256 * 256 + 255)
                * self.spacing
            )

            candidate = (
                self.indices[k]
                if k < len(self.indices)
                else word_edge
            )

            next_tick = min(
                word_edge, candidate
            )

        next_tick = max(
            MIN_TICK,
            min(MAX_TICK, next_tick),
        )

        return (
            next_tick,
            next_tick in self.net,
        )

    def depth_to_sqrt(self, target_sqrt):

        """
        Integrate a static pool state to a price limit.

        Models fully traversed swap steps with sufficient
        remaining input. Returns token amounts consumed,
        not a guarantee that an exact-input order with
        precisely that budget reaches the limit.

        No external execution costs or future LP changes.
        """

        target = int(target_sqrt)

        require(
            MIN_SQRT_RATIO < target < MAX_SQRT_RATIO,
            "Invalid target sqrt price.",
        )

        require(
            target != self.sqrt_price,
            "Target equals starting price.",
        )

        zero_for_one = target < self.sqrt_price

        sqrt_price = self.sqrt_price
        tick = self.tick
        liquidity = self.liquidity

        amount_in = 0
        amount_out = 0
        total_fee = 0

        steps = 0
        initialized_crossings = 0
        bitmap_crossings = 0
        zero_liquidity_segments = 0

        # Independent continuous integral oracle.
        ideal_in = Fraction(0)
        ideal_out = Fraction(0)

        while sqrt_price != target:

            steps += 1

            require(
                steps <= 2_000_000,
                "Unexpected swap-step limit.",
            )

            next_tick, initialized = (
                self.next_boundary(
                    tick, zero_for_one
                )
            )

            boundary_sqrt = sqrt_ratio_at_tick(
                next_tick
            )

            step_target = (
                max(target, boundary_sqrt)
                if zero_for_one
                else min(target, boundary_sqrt)
            )

            if zero_for_one:

                require(
                    step_target <= sqrt_price,
                    "Nonmonotonic decreasing price.",
                )

            else:

                require(
                    step_target >= sqrt_price,
                    "Nonmonotonic increasing price.",
                )

            a, b = sorted(
                [sqrt_price, step_target]
            )

            exact0 = Fraction(
                liquidity * Q96 * (b - a),
                a * b,
            )

            exact1 = Fraction(
                liquidity * (b - a),
                Q96,
            )

            if zero_for_one:

                step_in = amount0_delta(
                    a, b, liquidity, True
                )

                step_out = amount1_delta(
                    a, b, liquidity, False
                )

                ideal_in += exact0
                ideal_out += exact1

            else:

                step_in = amount1_delta(
                    a, b, liquidity, True
                )

                step_out = amount0_delta(
                    a, b, liquidity, False
                )

                ideal_in += exact1
                ideal_out += exact0

            step_fee = fee_from_net_input(
                step_in, self.fee
            )

            amount_in += step_in
            amount_out += step_out
            total_fee += step_fee

            if liquidity == 0 and a != b:

                zero_liquidity_segments += 1

            previous_tick = tick

            sqrt_price = step_target

            if sqrt_price == boundary_sqrt:

                if initialized:

                    net = self.net[next_tick]

                    liquidity += (
                        -net
                        if zero_for_one
                        else net
                    )

                    initialized_crossings += 1

                else:

                    bitmap_crossings += 1

                tick = (
                    next_tick - 1
                    if zero_for_one
                    else next_tick
                )

                require(
                    liquidity >= 0,
                    "Negative liquidity after crossing.",
                )

                require(
                    tick != previous_tick or a != b,
                    "Swap traversal made no progress.",
                )

        # Integer rounding bounds against the
        # continuous weighted integral.

        require(
            0 <= amount_in - ideal_in < steps,
            "Input rounding bound violated.",
        )

        require(
            0 <= ideal_out - amount_out < steps,
            "Output rounding bound violated.",
        )

        theoretical_fee = Fraction(
            amount_in * self.fee,
            FEE_DENOMINATOR - self.fee,
        )

        require(
            0 <= total_fee - theoretical_fee < steps,
            "Fee rounding bound violated.",
        )

        return {
            "zero_for_one": zero_for_one,

            "sqrt_price_start_x96":
                str(self.sqrt_price),

            "sqrt_price_target_x96":
                str(target),

            "net_input_raw":
                str(amount_in),

            "fee_raw":
                str(total_fee),

            "gross_input_raw":
                str(amount_in + total_fee),

            "output_raw":
                str(amount_out),

            "swap_steps":
                steps,

            "initialized_tick_crossings":
                initialized_crossings,

            "empty_bitmap_boundary_crossings":
                bitmap_crossings,

            "zero_liquidity_segments":
                zero_liquidity_segments,

            "continuous_input_rounding_error_raw":
                float(amount_in - ideal_in),

            "continuous_output_rounding_error_raw":
                float(ideal_out - amount_out),
        }

    def depth(self, signed_bps):

        state = self.state

        signed_bps = int(signed_bps)

        target = target_sqrt_from_bps(
            self.sqrt_price, signed_bps
        )

        result = self.depth_to_sqrt(target)

        buy = result["zero_for_one"]

        d0 = int(state.decimals0)
        d1 = int(state.decimals1)

        net_input = int(result["net_input_raw"])
        gross_input = int(result["gross_input_raw"])
        output = int(result["output_raw"])
        fee = int(result["fee_raw"])

        input_decimals = d0 if buy else d1
        output_decimals = d1 if buy else d0

        price_start = Fraction(
            Q96 ** 2 * 10 ** d1,
            self.sqrt_price ** 2 * 10 ** d0,
        )

        price_target = Fraction(
            Q96 ** 2 * 10 ** d1,
            target ** 2 * 10 ** d0,
        )

        actual_bps = (
            price_target / price_start - 1
        ) * 10000

        # Comparable depth in token0 units:
        # token1 traded, valued at initial spot price.
        #
        # Sell side uses net token1 input,
        # excluding the swap fee.

        traded_token1_raw = (
            output if buy else net_input
        )

        mark_notional = (
            Fraction(traded_token1_raw, 10 ** d1)
            * price_start
        )

        quote_cash_flow = (
            Fraction(gross_input, 10 ** d0)
            if buy
            else Fraction(output, 10 ** d0)
        )

        result.update({
            "pool": state.pool,

            "block_number": state.block_number,
            "log_index": state.log_index,
            "state_side": state.side,

            "direction": "buy" if buy else "sell",

            "requested_bps": signed_bps,
            "actual_bps": float(actual_bps),

            "token0": state.token0,
            "token1": state.token1,

            "input_token":
                state.token0 if buy else state.token1,

            "output_token":
                state.token1 if buy else state.token0,

            "net_input":
                human_amount(net_input, input_decimals),

            "gross_input":
                human_amount(gross_input, input_decimals),

            "fee":
                human_amount(fee, input_decimals),

            "output":
                human_amount(output, output_decimals),

            "price_start":
                human_fraction(price_start),

            "price_target":
                human_fraction(price_target),

            "mark_notional_token0":
                human_fraction(mark_notional),

            "quote_cash_flow_token0":
                human_fraction(quote_cash_flow),

            "active_liquidity_raw":
                str(self.liquidity),
        })

        return result

    def profile(self, bps_levels):

        return [
            self.depth(sign * int(bps))
            for sign in [-1, 1]
            for bps in sorted(set(bps_levels))
        ]
