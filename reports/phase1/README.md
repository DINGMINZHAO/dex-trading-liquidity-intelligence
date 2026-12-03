# Phase I — Market State & Execution Engine

**Research checkpoint: December 3, 2026 · Core development completed; empirical validation limitations retained**

## 1. Research objective and coverage

Reconstruct a historically queryable market state for six Ethereum Uniswap V3 pools and develop a deterministic execution environment for subsequent liquidity forecasting and quantitative execution research.

The sample spans October 1, 2025–October 1, 2026 (end exclusive, UTC): USDC/WETH (0.05%, 0.30%), USDC/USDT (0.01%, 0.05%), and WBTC/WETH (0.05%, 0.30%).

| Stage | Evidence |
|---|---|
| Data interface | PASS with documented warnings |
| Checkpoints and replay core | 324 trusted snapshots, 318 weekly partitions |
| Historical state engine | 126/126 pilot checks |
| Full-year liquidity surface | 3,738,906 events; 52,560 hourly states; 29,476,713 sparse interval rows |
| Liquidity dynamics decomposition | 436,746 nonzero active-liquidity events; 52,560 hourly reconciliations |
| Shock duration | 10,045 complete high-active-liquidity episodes |
| Market depth pilot | 19 mathematical tests; 304 historical quotes |
| Full-year market depth | 840,960 quotes; 5,088 exact reference comparisons |
| Execution simulator | 438 synthetic tests; 228 inverse checks; 76 interior checks; 304 historical scenarios |
| Empirical replay | 23,560 real swaps; 23,207 blind exact matches; 353 conditional matches; zero unresolved |

## 2. Market state and liquidity dynamics

The state engine reconstructs initialized tick liquidity and pool price from end-of-block checkpoints and ordered Swap, Mint and Burn events. Hourly snapshots exclude events at the sampling timestamp. Sparse intervals retain the exact piecewise liquidity function at each sample, while the execution engine retains initialized tick boundaries and bitmap traversal.

![Full-year liquidity surfaces](../figures/phase1/05_full_year_liquidity_surfaces_3d.png)

The annual EDA identifies substantial cross-pool heterogeneity, concentrated stablecoin liquidity and persistence in hourly active liquidity. Spatial statistics are not capital shares or executable depth. Visualization uses normalization, daily aggregation or smoothing for display only.

### Event-level decomposition and transient liquidity

Ordered event attribution distinguishes changes in active liquidity caused by price movement through the existing liquidity distribution from changes caused by LP Mint/Burn activity. The sum of absolute LP-driven changes accounts for the majority of gross active-liquidity variation in every pool; this is a mechanical decomposition, not causal inference.

![Active liquidity contributions](../figures/phase1/06_active_liquidity_contributions.png)

Using the preceding 168 hourly observations (minimum 24) and a five-times-median threshold, the event-level duration study finds 10,045 complete high-active-liquidity episodes: 9,731 with zero elapsed block-timestamp duration (96.87%) and 314 with positive duration. Of all episodes, 8,970 have a same-block Mint-start/Burn-end signature. Such signatures are compatible with transient liquidity provision, not proof of a specific JIT strategy or participant identity.

Among positive-duration episodes, fixed 60-, 15-, 5- and 1-minute sampling grids capture 68, 137, 188 and 270 episodes respectively. Even minute sampling cannot capture zero-timestamp episodes. Event-level execution state is therefore retained.

![Liquidity shock duration](../figures/phase1/08_liquidity_shock_durations.png)

![Sampling sensitivity](../figures/phase1/09_sampling_sensitivity.png)

## 3. Market depth

The market-depth engine traverses initialized ticks and empty bitmap-word boundaries, computes exact raw token amounts and per-step fee rounding, and evaluates both trading directions. Depth is the token1 quantity traded valued at the initial spot price, expressed in token0 units, not necessarily USD. Annual statistics use arithmetic relative price thresholds.

| Pool | Median +50 bps buy depth | Median -50 bps sell depth | Median hourly buy depth ratio D10/D100 |
|---|---:|---:|---:|
| USDC/WETH 0.05% | 472,580 USDC | 480,206 USDC | 10.07% |
| USDC/WETH 0.30% | 191,775 USDC | 189,454 USDC | 10.06% |
| USDC/USDT 0.01% | 13,649,524 USDC | 9,668,821 USDC | 87.95% |
| USDC/USDT 0.05% | 294,459 USDC | 196,231 USDC | 47.61% |
| WBTC/WETH 0.05% | 7.98 WBTC | 8.22 WBTC | 10.08% |
| WBTC/WETH 0.30% | 2.17 WBTC | 2.09 WBTC | 10.01% |

The lower-fee pools have larger +50 bps buy depth in 64.53%, 100%, and 75.76% of paired hours for USDC/WETH, USDC/USDT, and WBTC/WETH respectively. These comparisons use contemporaneous but not necessarily identical pool prices. Depth alone does not determine optimal routing.

The +/-50 bps depth-imbalance ACF at 24 hours is 0.078–0.104 for USDC/WETH, 0.876–0.922 for USDC/USDT, and 0.177–0.217 for WBTC/WETH. Persistence may reflect slow-changing regimes; it is not established directional alpha.

![Annual depth profiles](../figures/phase1/12_annual_depth_profiles.png)

![Depth imbalance dynamics](../figures/phase1/13_depth_imbalance_dynamics.png)

## 4. Historical execution simulator

The simulator inverts the depth problem: given a specified input or output amount and a historical pre-trade state, calculate consumed input, output, fee, final price, tick, and cost relative to initial pool spot. It supports price limits, multi-tick execution and pool-level partial fills.

The pilot covers 19 historical states and 304 hypothetical orders (152 exact-input and 152 exact-output), with 288 fully specified amounts filled and 16 partial fills at the chosen 500 bps terminal price limit. A completed exact-input amount can yield zero output for tiny orders. Router constraints may cause a real transaction to revert.

At the middle historical USDC/WETH state, a hypothetical 1 million USDC exact-input purchase in the 0.05% pool has a total cost of 61.03 bps, including 56.00 bps average price-impact cost. The cost in the 0.30% pool at its own sampled state is 172.07 bps. These are counterfactual quotes, not realized trading profits or a common-price venue ranking.

![Execution cost curves](../figures/phase1/14_execution_cost_curves.png)

![Cost decomposition](../figures/phase1/15_execution_cost_decomposition.png)

## 5. Empirical execution validation

Replay the full indexed event history, using strictly pre-swap states and advancing with observed post-swap states to avoid propagation of simulation errors. Sample up to 64 uniform swaps, eight largest absolute token0 amounts and eight largest tick displacements per pool-week, then deduplicate while retaining sample flags.

Blind replay tests observed executed input and output separately without supplying the observed terminal price. An exact match requires both signed raw token amounts, sqrtPriceX96 and final tick to match. For blind failures, conditional replay uses the observed terminal price as a hypothetical limit.

| Pool | Sample | Blind matches | Conditional matches |
|---|---:|---:|---:|
| USDC/WETH 0.05% | 3,979 | 3,861 | 118 |
| USDC/WETH 0.30% | 3,904 | 3,802 | 102 |
| USDC/USDT 0.01% | 4,060 | 4,039 | 21 |
| USDC/USDT 0.05% | 3,840 | 3,836 | 4 |
| WBTC/WETH 0.05% | 3,926 | 3,856 | 70 |
| WBTC/WETH 0.30% | 3,851 | 3,813 | 38 |
| **Total** | **23,560** | **23,207 (98.50%)** | **353 (1.50%)** |

![Empirical execution validation](../figures/phase1/16_empirical_validation.png)

The 20,332 random-sample observations yield a population-weighted blind match estimate of 97.75%, using pool-week sampling weights. All six pools exceed 95% blind matching in both large-order and large-tick-move stress samples. The empirical pipeline status is PASS, while strict validation status is REVIEW_REQUIRED because not every swap matches blindly. The additional conditional matches are evidence of arithmetic compatibility, not independent prediction or identification of the original order mode or price limit. No unresolved sample, data-conversion issue or candidate exception was reported.

## 6. Reproducibility

- [Data engineering notebook](../../notebooks/00_Data_Engineering.ipynb) — acquisition and audits.
- [Market-state and execution notebook](../../notebooks/01_Market_State_Engine.ipynb) — all 14 cells in logical execution order.
- Core modules: [Replay](../../outputs/phase1/modules/replay_core.py), [Market state](../../outputs/phase1/modules/market_state_engine.py), [Market depth](../../outputs/phase1/modules/market_depth_engine.py), [Execution simulator](../../outputs/phase1/modules/execution_simulator.py).
- Numbered reports: [Reconstruction](07_full_year_liquidity_surface.txt), [EDA](08_liquidity_surface_eda.txt), [Decomposition](09_active_liquidity_decomposition.txt), [Shock duration](10_liquidity_shock_duration.txt), [Depth pilot](11_market_depth_engine.txt), [Annual depth](12_full_year_market_depth.txt), [Execution pilot](13_execution_simulator.txt), [Empirical validation](14_empirical_execution_validation.txt).
- Summary data: [Liquidity EDA](cross_pool_summary.csv), [Decomposition](cross_pool_decomposition.csv), [Shock duration](cross_pool_duration_summary.csv), [Depth pilot](cross_pool_depth_pilot.csv), [Annual depth](annual_depth_statistics.csv), [Fee-tier comparison](cross_fee_tier_comparison.csv), [Execution scenarios](execution_scenario_summary.csv), [Validation](cross_pool_validation_summary.csv), [Sample breakdown](sample_breakdown.csv).
- [All Phase I figures](../figures/phase1/).

The public notebooks omit execution outputs and transient Colab metadata. The acquisition notebook preserves its source cell order for AST extraction. The research notebook is arranged in logical execution order. Original data and acquisition checkpoints must be restored in the configured Google Drive project directory before execution. Large datasets, caches, individual validation records and API credentials are excluded from Git. The public notebook has not been independently rerun after sanitization.

The integer arithmetic follows the [Uniswap V3 core](https://github.com/Uniswap/v3-core) implementation, including TickMath constants (upstream GPL-2.0-or-later), SqrtPriceMath, SwapMath, TickBitmap and the pool swap loop. Refer to the upstream source files for original copyright and licensing terms.

## 7. Limitations and next research questions

The input is an indexed Subgraph dataset rather than independent RPC logs. Weekly endpoint agreement cannot establish complete event capture. Original transaction parameters and raw per-swap active liquidity are unavailable. Hourly depth omits intra-block transient liquidity. The deterministic simulator does not reproduce all EVM revert conditions, gas, MEV, routing, block inclusion or dynamic participant responses.

Phase II will investigate predictive liquidity dynamics and execution decisions only after defining testable hypotheses, data feasibility, statistical baselines and economic objectives. A slow liquidity field plus transient event-driven pulses is a research hypothesis, not an estimated model. No AI forecast, trading strategy or realized economic advantage is claimed in Phase I.
