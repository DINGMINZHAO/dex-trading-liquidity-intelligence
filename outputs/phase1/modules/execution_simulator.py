
"""
Static Uniswap V3 pool swap arithmetic.

Supports exact-input / exact-output quotes,
initialized ticks, bitmap boundaries and price limits.

Not an EVM or mempool simulator.
"""

from fractions import Fraction
import market_depth_engine as md

Q = md.Q96
F = md.FEE_DENOMINATOR
U256 = (1 << 256) - 1


def require(ok, message):

    if not ok:
        raise ValueError(message)


def tick_at_sqrt(s):

    lo, hi = md.MIN_TICK, md.MAX_TICK

    while lo < hi:

        mid = (lo + hi + 1) // 2

        if md.sqrt_ratio_at_tick(mid) <= s:
            lo = mid
        else:
            hi = mid - 1

    return lo


def next_sqrt(s, L, amount, zero_for_one, exact_in):

    require(
        L > 0 and amount >= 0,
        "Invalid partial step",
    )

    if not amount:
        return s

    N = L * Q

    if exact_in:

        if zero_for_one:

            product = amount * s

            if product <= U256 and N + product <= U256:

                return md.ceil_div(
                    N * s,
                    N + product,
                )

            denominator = N // s + amount

            require(
                denominator <= U256,
                "Amount0 denominator overflow",
            )

            return md.ceil_div(
                N, denominator
            )

        return s + amount * Q // L

    if zero_for_one:

        delta = md.ceil_div(
            amount * Q, L
        )

        require(
            s > delta,
            "Token1 output exceeds virtual reserve",
        )

        return s - delta

    product = amount * s

    require(
        product <= U256 and N > product,
        "Token0 output exceeds virtual reserve",
    )

    return md.ceil_div(
        N * s,
        N - product,
    )


def swap_step(
    s,
    target,
    L,
    remaining,
    fee,
    zero_for_one,
    exact_in,
):

    input_delta = (
        md.amount0_delta
        if zero_for_one
        else md.amount1_delta
    )

    output_delta = (
        md.amount1_delta
        if zero_for_one
        else md.amount0_delta
    )

    if exact_in:

        usable = remaining * (F - fee) // F

        need = input_delta(
            s, target, L, True
        )

        end = (
            target
            if usable >= need
            else next_sqrt(
                s, L, usable,
                zero_for_one, True,
            )
        )

    else:

        available = output_delta(
            s, target, L, False
        )

        end = (
            target
            if remaining >= available
            else next_sqrt(
                s, L, remaining,
                zero_for_one, False,
            )
        )

    net = input_delta(s, end, L, True)
    out = output_delta(s, end, L, False)

    if not exact_in:
        out = min(out, remaining)

    charge = (
        remaining - net
        if exact_in and end != target
        else md.fee_from_net_input(net, fee)
    )

    require(
        net >= 0 and out >= 0 and charge >= 0,
        "Invalid amounts",
    )

    require(
        min(s, target) <= end <= max(s, target),
        "Step price outside bounds",
    )

    require(
        net + charge <= remaining
        if exact_in else out <= remaining,
        "Specified amount exceeded",
    )

    return end, net, out, charge


class ExecutionSimulator:

    def __init__(self, state):

        self.state = state

        self.depth = md.MarketDepthEngine(
            state
        )

    def quote(
        self,
        amount_raw,
        zero_for_one,
        exact_in=True,
        sqrt_limit=None,
    ):

        e, state = self.depth, self.state

        amount_raw = int(amount_raw)

        require(
            0 < amount_raw < 1 << 255,
            "Invalid specified amount",
        )

        s, tick, L = (
            e.sqrt_price,
            e.tick,
            e.liquidity,
        )

        require(
            0 <= L < 1 << 128,
            "Invalid active liquidity",
        )

        if sqrt_limit is None:

            sqrt_limit = (
                md.MIN_SQRT_RATIO + 1
                if zero_for_one
                else md.MAX_SQRT_RATIO - 1
            )

        limit = int(sqrt_limit)

        require(
            md.MIN_SQRT_RATIO < limit < s
            if zero_for_one
            else s < limit < md.MAX_SQRT_RATIO,
            "Invalid directional price limit",
        )

        remaining = amount_raw

        net_total = out_total = fees = 0
        steps = crosses = empty = gaps = 0

        while remaining > 0 and s != limit:

            before = (s, tick, remaining)

            nxt, initialized = (
                e.next_boundary(
                    tick,
                    zero_for_one,
                )
            )

            boundary = md.sqrt_ratio_at_tick(nxt)

            target = (
                max(limit, boundary)
                if zero_for_one
                else min(limit, boundary)
            )

            end, net, out, fee = swap_step(
                s,
                target,
                L,
                remaining,
                e.fee,
                zero_for_one,
                exact_in,
            )

            remaining -= (
                net + fee
                if exact_in
                else out
            )

            net_total += net
            out_total += out
            fees += fee

            steps += 1

            gaps += int(
                L == 0 and end != s
            )

            if end == boundary:

                if initialized:

                    L += (
                        -e.net[nxt]
                        if zero_for_one
                        else e.net[nxt]
                    )

                    crosses += 1

                else:

                    empty += 1

                tick = (
                    nxt - 1
                    if zero_for_one
                    else nxt
                )

            elif end != s:

                tick = tick_at_sqrt(end)

            s = end

            require(
                0 <= L < 1 << 128,
                "Invalid crossed liquidity",
            )

            require(
                (s, tick, remaining) != before
                and steps <= 2_000_000,
                "No progress",
            )

        gross = net_total + fees

        require(
            gross < 1 << 255
            and out_total < 1 << 255,
            "Swap amount outside int256",
        )

        require(
            amount_raw - remaining
            == (gross if exact_in else out_total),
            "Amount reconciliation",
        )

        require(
            L == sum(
                v for k, v in e.net.items()
                if k <= tick
            ),
            "Final active liquidity mismatch",
        )

        d0 = int(state.decimals0)
        d1 = int(state.decimals1)

        p0 = Fraction(
            Q * Q * 10**d1,
            e.sqrt_price**2 * 10**d0,
        )

        p1 = Fraction(
            Q * Q * 10**d1,
            s**2 * 10**d0,
        )

        avg_net = avg_gross = None
        impact = fee_cost = total_cost = None

        # Execution cost is evaluated against
        # the INITIAL pool spot price.

        if net_total and out_total:

            if zero_for_one:

                avg_net = Fraction(
                    net_total * 10**d1,
                    out_total * 10**d0,
                )

                avg_gross = Fraction(
                    gross * 10**d1,
                    out_total * 10**d0,
                )

                impact = (
                    avg_net / p0 - 1
                ) * 10000

                total_cost = (
                    avg_gross / p0 - 1
                ) * 10000

            else:

                avg_net = Fraction(
                    out_total * 10**d1,
                    net_total * 10**d0,
                )

                avg_gross = Fraction(
                    out_total * 10**d1,
                    gross * 10**d0,
                )

                impact = (
                    1 - avg_net / p0
                ) * 10000

                total_cost = (
                    1 - avg_gross / p0
                ) * 10000

            fee_cost = total_cost - impact

        return dict(

            pool=state.pool,

            block_number=state.block_number,
            log_index=state.log_index,

            direction=(
                "buy" if zero_for_one else "sell"
            ),

            mode=(
                "exact_input"
                if exact_in else "exact_output"
            ),

            input_token=(
                state.token0
                if zero_for_one else state.token1
            ),

            output_token=(
                state.token1
                if zero_for_one else state.token0
            ),

            specified_raw=str(amount_raw),
            remaining_raw=str(remaining),

            filled=remaining == 0,

            fill_fraction=float(
                Fraction(
                    amount_raw - remaining,
                    amount_raw,
                )
            ),

            stop_reason=(
                "amount_filled"
                if remaining == 0
                else "price_limit"
            ),

            net_input_raw=str(net_total),
            gross_input_raw=str(gross),
            output_raw=str(out_total),
            fee_raw=str(fees),

            amount0_raw=str(
                gross if zero_for_one else -out_total
            ),

            amount1_raw=str(
                -out_total if zero_for_one else gross
            ),

            sqrt_price_start_x96=str(e.sqrt_price),
            sqrt_price_end_x96=str(s),
            sqrt_limit_x96=str(limit),

            tick_end=tick,

            active_liquidity_end_raw=str(L),

            swap_steps=steps,
            initialized_tick_crossings=crosses,
            empty_bitmap_boundary_crossings=empty,
            zero_liquidity_segments=gaps,

            spot_price=float(p0),
            terminal_price=float(p1),

            terminal_impact_bps=float(
                (p1 / p0 - 1) * 10000
            ),

            average_price_net=(
                None if avg_net is None
                else float(avg_net)
            ),

            average_price_gross=(
                None if avg_gross is None
                else float(avg_gross)
            ),

            price_impact_cost_bps=(
                None if impact is None
                else float(impact)
            ),

            fee_cost_bps=(
                None if fee_cost is None
                else float(fee_cost)
            ),

            total_cost_bps=(
                None if total_cost is None
                else float(total_cost)
            ),

            gross_input=md.human_amount(
                gross,
                d0 if zero_for_one else d1,
            ),

            output=md.human_amount(
                out_total,
                d1 if zero_for_one else d0,
            ),

            fee=md.human_amount(
                fees,
                d0 if zero_for_one else d1,
            ),
        )
