# Phase I — Market State & Execution Engine

**Research checkpoint: December 2, 2026 · In progress**

This update extends the original two-pool Q3 study to six Ethereum Uniswap V3 pools over October 1, 2025 to October 1, 2026 (end exclusive, UTC). It develops an event-driven representation of historical liquidity and examines its empirical structure before designing execution and forecasting models.

## Completed work

| Stage | Result |
|---|---|
| Data interface | PASS with documented warnings; six pools and historical data schemas audited |
| Trusted checkpoint registry and replay core | 318 weekly records, 324 trusted snapshots; seven pilot reconciliation checks passed |
| Historical market state engine | 126/126 sampled validation checks passed across six pools; block and log-index queries |
| Liquidity surface pilot | 168 hourly observations; 35,231 events; seven exact reconciliation checks |
| Full-year reconstruction | 318/318 weekly reconciliations; 3,738,906 source events; 52,560 hourly states |
| Full-year EDA | 29,476,713 sparse interval records; 111.001 MiB of reconstructed state data; PASS |

The historical state is reconstructed from trusted end-of-block snapshots and ordered Swap, Mint and Burn events. Liquidity is stored in sparse tick intervals with exact raw integer values. The hourly samples exclude events at the sampling timestamp. The event-level query engine retains finer-grained state access; hourly snapshots do not capture all intra-hour changes.

## Main empirical observations

| Pool | Maximum active L / annual median | 1h log-active-L ACF | Median local concentration | Observed high-L episodes |
|---|---:|---:|---:|---:|
| USDC/WETH 0.05% | 32.92 | 0.955 | 10.46% | 28 |
| USDC/WETH 0.30% | 13.10 | 0.971 | 10.28% | 2 |
| USDC/USDT 0.01% | 3.90 | 0.973 | 98.34% | 1 |
| USDC/USDT 0.05% | 2.07 | 0.973 | 81.61% | 7 |
| WBTC/WETH 0.05% | 120.05 | 0.891 | 12.01% | 15 |
| WBTC/WETH 0.30% | 5.99 | 0.988 | 10.61% | 1 |

Local concentration measures the share of integrated liquidity in the ±50 log-price-bps band within ±500 log-price bps of the current market price. This is a spatial statistic, not capital share or executable depth. High-L episodes are consecutive hourly observations at least five times the preceding 168-hour rolling median (minimum 24 preceding observations); these are not measured event-level durations.

The results indicate substantial cross-pool heterogeneity, strong persistence in sampled active liquidity and occasional extreme values. Stablecoin pools show especially concentrated liquidity near the market price. High autocorrelation is not evidence of out-of-sample forecasting performance; extreme observations do not by themselves establish a heavy-tailed distribution.

## Figures

All annual visualizations are descriptive. Normalization uses each pool's positive median active liquidity over the full sample. Daily aggregation and smoothing are used only for display, never as inputs to execution or quantitative decisions.

### Absolute-price liquidity surfaces

![Absolute price liquidity heatmaps](../figures/phase1/01_absolute_liquidity_heatmaps.png)

### Market-centered liquidity surfaces

![Relative price liquidity heatmaps](../figures/phase1/02_relative_liquidity_heatmaps.png)

### Spatial profiles

![Cross-pool liquidity profiles](../figures/phase1/03_cross_pool_liquidity_profiles.png)

### Active liquidity dynamics

![Active liquidity dynamics](../figures/phase1/04_active_liquidity_dynamics.png)

### Full-year 3D surfaces

![Full-year liquidity surfaces](../figures/phase1/05_full_year_liquidity_surfaces_3d.png)

## Proposed mechanism decomposition (not yet implemented)

Active liquidity can change either because the market price crosses an existing liquidity interval or because LPs modify the liquidity distribution through Mint and Burn.

At two sampled times, an algebraic decomposition is

```text
Delta active L = [L(P_t, t-1) - L(P_{t-1}, t-1)]
               + [L(P_t, t)   - L(P_t, t-1)]
```

The first term moves the price while holding the previous surface fixed; the second updates the surface at the new price. This endpoint decomposition is ordering-dependent. Ordered event-level attribution can distinguish actual Swap-driven and Mint/Burn-driven changes. Neither this decomposition nor a forecasting model has been empirically evaluated yet.

## Reproducibility and files

- [Data engineering notebook](../../notebooks/00_Data_Engineering.ipynb): historical acquisition and audits; requires the configured The Graph API credential for acquisition.
- [Market state notebook](../../notebooks/01_Market_State_Engine.ipynb): eight cells, in execution order, covering today's work.
- [Replay core](../../outputs/phase1/modules/replay_core.py) and [market state engine](../../outputs/phase1/modules/market_state_engine.py): generated Python modules.
- [Full-year reconstruction report](07_full_year_liquidity_surface.txt), [EDA report](08_liquidity_surface_eda.txt), [cross-pool CSV](cross_pool_summary.csv): machine-readable results.
- The numbered reports in this directory record the intermediate validation steps.

Both public notebooks omit execution outputs and transient Colab metadata. The original acquisition notebook's cell order is preserved for AST extraction; the market-state notebook is arranged in logical execution order. Published notebook file hashes therefore differ from the original private copies.

The notebooks use a Google Drive project directory and assume access to the original datasets, acquisition configuration, validation reports and weekly acquisition checkpoints. These data files are not included in Git. API keys should remain in Colab Secrets or environment configuration. Existing research data must be restored before running the market-state notebook.

## Next steps

1. Investigate liquidity shock durations and distinguish price-movement effects from LP reallocation using event ordering.
2. Determine whether finer sampling is justified by observed durations.
3. Develop token-denominated market depth and the multi-tick historical execution simulator.
4. Validate simulated execution against observed swaps before any predictive or trading model.

No AI forecasting, strategy backtest or execution validation result is claimed in this checkpoint. Source data come from The Graph and are not independently reconciled against full RPC logs; weekly endpoint agreement alone cannot establish complete event capture. Gas, MEV and external market prices remain outside the current analysis.
