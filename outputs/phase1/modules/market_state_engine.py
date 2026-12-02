
from pathlib import Path
from bisect import bisect_left, bisect_right
from functools import lru_cache
from dataclasses import dataclass
from fractions import Fraction
import json

import pandas as pd
import replay_core


@dataclass
class MarketState:

    pool: str
    block_number: int
    log_index: int | None
    side: str
    checkpoint_block: int
    replayed_events: int

    tick: int
    sqrt_price_x96: int
    active_liquidity: int

    token0: str
    token1: str
    decimals0: int
    decimals1: int
    fee_tier: int
    tick_spacing: int

    ticks: dict

    @property
    def price_token1_per_token0(self):

        return Fraction(
            self.sqrt_price_x96 ** 2
            * 10 ** self.decimals0,
            (2 ** 192) * 10 ** self.decimals1,
        )

    @property
    def price_token0_per_token1(self):

        return 1 / self.price_token1_per_token0

    def liquidity_distribution(self):

        rows = []
        cumulative = 0
        indices = sorted(self.ticks)

        for i, tick in enumerate(indices):

            gross, net = self.ticks[tick]
            cumulative += net

            if i + 1 < len(indices):

                rows.append({
                    "tick_lower": tick,
                    "tick_upper": indices[i + 1],
                    "liquidity_gross": gross,
                    "liquidity_net": net,
                    "liquidity": cumulative,
                    "is_active": (
                        tick <= self.tick
                        < indices[i + 1]
                    ),
                })

        result = pd.DataFrame(
            rows,
            dtype=object,
        )

        return result


class HistoricalMarketStateEngine:

    ENTITIES = ("swaps", "mints", "burns")

    TICK_SPACING = {
        100: 1,
        500: 10,
        3000: 60,
        10000: 200,
    }

    def __init__(self, root):

        self.root = Path(root)
        self.raw = self.root / "data/raw"

        self.registry = json.loads(
            (
                self.root
                / "outputs/phase1/data"
                / "checkpoint_registry.json"
            ).read_text()
        )

        self.config = json.loads(
            (
                self.root
                / "data/metadata/acquisition_config.json"
            ).read_text()
        )

        self.pools = self.registry["pools"]

    def coverage(self, pool):

        info = self.pools[pool]

        return (
            info["initial_block"],
            info["last_block"],
        )

    def load_snapshot(self, pool, block):

        replay_core.RAW = self.raw

        return replay_core.load_snapshot(
            pool, block
        )

    @lru_cache(maxsize=2)
    def _load_week(self, pool, week_index):

        marker = self.pools[pool][
            "weekly_markers"
        ][week_index]

        dates = pd.date_range(
            marker["start"],
            marker["end_exclusive"],
            freq="D",
            inclusive="left",
        )

        frames = []

        for entity in self.ENTITIES:

            daily_frames = []

            for day in dates:

                path = (
                    self.raw / entity / pool
                    / f"{day.date()}.parquet"
                )

                df = pd.read_parquet(path)

                df["event_type"] = entity

                daily_frames.append(df)

            entity_df = pd.concat(
                daily_frames,
                ignore_index=True,
            )

            if len(entity_df) != marker["counts"][entity]:
                raise RuntimeError(
                    f"Event count mismatch: "
                    f"{pool}, {week_index}, {entity}"
                )

            frames.append(entity_df)

        events = pd.concat(
            frames,
            ignore_index=True,
        )

        keys = ["block_number", "log_index"]

        if events[keys].isna().any().any():
            raise RuntimeError("Missing event keys.")

        if events.duplicated(keys).any():
            raise RuntimeError("Duplicate event keys.")

        events = events.sort_values(
            keys, kind="stable"
        ).reset_index(drop=True)

        if not events["block_number"].gt(
            marker["base_block"]
        ).all():
            raise RuntimeError("Baseline overlap.")

        if not events["block_number"].le(
            marker["target_block"]
        ).all():
            raise RuntimeError("Target block exceeded.")

        return events

    def _build_state(
        self,
        pool,
        block,
        log_index,
        side,
        base_block,
        events,
    ):

        ticks, initial_pool = self.load_snapshot(
            pool, base_block
        )

        current_tick, sqrt_price = replay_core.replay(
            ticks,
            initial_pool,
            events,
        )

        active = sum(
            values[1]
            for idx, values in ticks.items()
            if idx <= current_tick
        )

        metadata = self.config[
            "selected_pools"
        ][pool]["metadata"]

        fee = int(metadata["feeTier"])

        return MarketState(
            pool=pool,
            block_number=block,
            log_index=log_index,
            side=side,
            checkpoint_block=base_block,
            replayed_events=len(events),
            tick=current_tick,
            sqrt_price_x96=sqrt_price,
            active_liquidity=active,
            token0=metadata["token0"]["symbol"],
            token1=metadata["token1"]["symbol"],
            decimals0=int(
                metadata["token0"]["decimals"]
            ),
            decimals1=int(
                metadata["token1"]["decimals"]
            ),
            fee_tier=fee,
            tick_spacing=self.TICK_SPACING[fee],
            ticks={
                idx: tuple(values)
                for idx, values in ticks.items()
            },
        )

    def get_state(
        self,
        pool,
        block_number,
        log_index=None,
        side="after",
    ):

        if pool not in self.pools:
            raise KeyError(f"Unknown pool: {pool}")

        if side not in {"before", "after"}:
            raise ValueError(
                "side must be before or after."
            )

        block = int(block_number)

        first, last = self.coverage(pool)

        if not first <= block <= last:
            raise ValueError(
                f"Block outside trusted coverage: "
                f"{first} to {last}"
            )

        blocks = self.pools[pool]["trusted_blocks"]

        if log_index is None:

            if side != "after":
                raise ValueError(
                    "Without log_index, query is "
                    "end-of-block only."
                )

            idx = bisect_right(blocks, block) - 1

        else:

            log_index = int(log_index)

            if log_index < 0:
                raise ValueError(
                    "log_index must be nonnegative."
                )

            # Checkpoints represent end-of-block states.
            # Intra-block queries must use an earlier block.

            idx = bisect_left(blocks, block) - 1

            if idx < 0:
                raise ValueError(
                    "No earlier checkpoint for "
                    "intra-block query."
                )

        base = blocks[idx]

        if base == block and log_index is None:

            events = pd.DataFrame()

        else:

            week = self._load_week(pool, idx)

            if log_index is None:

                mask = week["block_number"] <= block

            else:

                earlier_blocks = (
                    week["block_number"] < block
                )

                same_block = (
                    week["block_number"] == block
                )

                if side == "before":

                    earlier_logs = (
                        week["log_index"] < log_index
                    )

                else:

                    earlier_logs = (
                        week["log_index"] <= log_index
                    )

                mask = earlier_blocks | (
                    same_block & earlier_logs
                )

            events = week.loc[mask]

        return self._build_state(
            pool,
            block,
            log_index,
            side,
            base,
            events,
        )
