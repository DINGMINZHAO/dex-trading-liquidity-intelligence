# The Physics of Liquidity

*Market Microstructure, Liquidity Dynamics & Optimal Execution in Decentralized Markets*

Hi, welcome! 👋

I study the market microstructure of concentrated-liquidity decentralized exchanges, from the reconstruction of historical market states to probabilistic liquidity forecasting and intelligent order execution. The project covers six Uniswap V3 pools on Ethereum over one year.

The study explores three questions:

1. **Market Microstructure:** How is executable liquidity distributed across prices, fee tiers and time scales?
2. **Liquidity Dynamics & AI:** Can statistical and neural models learn the conditional distribution of future market states?
3. **Intelligent Execution:** How can predictive information reduce trading costs and execution risk, and when is that information economically valuable?

**[Read the full research report](reports/DEX_Trading_and_Liquidity_Intelligence.pdf)** · [LaTeX source and figures](reports/DEX_Trading_and_Liquidity_Intelligence_LaTeX.zip)

## At a glance

| | Research scope |
|---|---|
| **Market** | Six Ethereum Uniswap V3 pools: USDC/WETH, USDC/USDT and WBTC/WETH, two fee tiers per pair |
| **Period** | October 2025 to September 2026 (UTC) |
| **On-chain data** | 3.74 million Swap, Mint and Burn events; 324 historical checkpoints |
| **Market reconstruction** | 29.48 million sparse liquidity intervals; 3.15 million minute states; 50.46 million market-depth quotes |
| **AI models** | Patch-based Transformer, multi-scale cross-attention, Quantile-LightGBM, EWMA and historical distributions |
| **Final prediction evaluation** | 158,871 forecast origins; four horizons (5, 15, 30 and 60 minutes) |
| **Final execution evaluation** | 6,624 hypothetical parent orders, 11 strategies, 72,864 strategy-order records |
| **Risk analysis** | CVaR optimization, counterfactual information value, decision stability and 139,104 capacity-sweep records |

## Key findings

- **Intelligent execution reduces simulated trading costs.** Neural-SAA lowers average execution cost by **28.93%** versus immediate greedy execution with retries and **62.94%** versus one-shot smart order routing. Full-order completion rises from 92.09% to 98.14% against the latter.
- **Machine learning captures short-horizon liquidity dynamics.** Quantile-LightGBM improves average liquidity CRPS by **3.79%** versus the historical distribution, reaching **12.97%** in the USDC/WETH 0.05% pool. Neural-Fast achieves the strongest average joint Energy Score among five joint models.
- **Probabilistic execution improves risk control.** Neural-SAA reduces CVaR90 by **8.26%** versus a current-state persistence schedule. EWMA-SAA achieves the best aggregate risk-adjusted objective, with Neural-SAA close behind.
- **Not all predictive information is economically valuable.** In the counterfactual execution analysis, perfect future price information offers **4.077 bps** of mean hindsight cost improvement, compared with **0.027 bps** for future liquidity alone — a roughly **151-fold** difference.
- **Decision stability explains the gap between prediction and execution.** Future liquidity changes the hindsight-optimal action for 24.46% of orders, but only 2.43% gain more than 0.1 bps. Capacity stress experiments identify conditions in which additional liquidity information can matter more.

## 1. Reconstructing decentralized market microstructure

I reconstruct the piecewise tick-liquidity function and historical pool prices from ordered blockchain events. The market-state engine supports multi-tick execution, exact-input and exact-output quotes, price limits, fee calculation and partial fills.

![Full-year reconstructed Uniswap V3 liquidity surfaces](reports/figures/phase1/05_full_year_liquidity_surfaces_3d.png)

The resulting liquidity surfaces reveal substantial heterogeneity across markets. The USDC/USDT 0.01% pool concentrates a median **87.95%** of its buy-side depth within 10 bps relative to depth within 100 bps, compared with approximately 10% for the volatile-asset pools.

The lower-fee venue has greater buy-side depth at a 50 bps impact limit in 64.53%, 100% and 75.76% of paired hourly observations for USDC/WETH, USDC/USDT and WBTC/WETH, respectively. This motivates execution that considers both fee and executable depth.

![Annual market depth profiles](reports/figures/phase1/12_annual_depth_profiles.png)

The integer AMM simulator independently reproduces 23,207 of 23,560 sampled swaps exactly (98.50%); the remaining 353 match when supplied with the observed terminal price. All 318 weekly state reconciliations pass.

## 2. Learning liquidity dynamics with probabilistic AI

Liquidity evolves through price movements across existing ticks and through changes in the liquidity distribution caused by LPs. Event-level decomposition shows that LP activity accounts for the majority of gross active-liquidity variation in every studied pool. Of 10,045 high-active-liquidity episodes, 9,731 have zero elapsed block-timestamp duration, exposing the limitations of fixed-interval sampling.

I construct minute-level and hourly market features and develop attention-based conditional-scale models. Neural-Fast encodes the recent minute sequence; Neural-Cross adds a slow hourly branch and multi-head cross-attention. Both estimate conditional scales for price and two-sided depth across four horizons. Historical standardized innovation vectors generate coherent empirical scenarios, preserving cross-target, cross-horizon and cross-pool dependence through matched timestamps.

![Final-test liquidity forecast performance](reports/figures/phase2/forecast_skill.svg)

| Model | Liquidity CRPS skill | Price CRPS skill | Joint Energy Score skill |
|---|---:|---:|---:|
| Historical | 0.00% | 0.00% | 0.00% |
| Recent-Historical | 1.02% | 0.84% | 1.63% |
| EWMA | 1.68% | 3.64% | 3.60% |
| Neural-Cross | 0.88% | 2.46% | 1.48% |
| Neural-Fast | 2.76% | 3.34% | **3.78%** |
| Quantile-LightGBM | **3.79%** | **4.59%** | — |

All skills are final-test improvements relative to Historical, averaged with equal pool-target weights. LightGBM produces marginal quantiles rather than joint scenarios. Neural-Fast's pooled liquidity improvement over EWMA is 1.51%; its incremental advantage is most evident at short horizons, but is not robust across all pools and horizons.

## 3. Intelligent order execution

I develop a scenario-based execution engine that allocates a parent order across three execution times and two fee-tier pools. It combines Smart Order Routing, order splitting, modeled transaction costs, fill constraints and Sample Average Approximation (SAA).

The risk-sensitive policy minimizes 0.75 times expected total cost plus 0.25 times CVaR90 over 64 joint market scenarios. The final evaluation compares 11 strategies using the same 6,624 orders and a common 17-action execution space for the schedule policies.

![Final out-of-sample execution costs](reports/figures/phase2/final_execution_cost.png)

| Strategy | Mean cost (bps) | CVaR90 (bps) | Full completion |
|---|---:|---:|---:|
| Immediate SOR | 36.308 | 237.042 | 92.09% |
| Immediate greedy retry | 18.933 | 79.783 | 98.19% |
| Historical-SAA | 13.976 | 69.103 | 98.14% |
| EWMA-SAA | 13.445 | 69.448 | 98.14% |
| Neural-SAA | 13.455 | 69.463 | 98.14% |
| Persistence-Schedule | 12.804 | 75.720 | 98.14% |
| Neural risk-neutral | **12.767** | 76.466 | 98.14% |

The neural risk-neutral policy achieves the lowest mean cost among executable simulated policies; EWMA-SAA achieves the lowest combined risk objective. Relative to greedy retry, Neural-SAA saves 5.478 bps on average, largely through lower trading cost. Relative to persistence, it accepts a 0.652 bps increase in mean cost in exchange for a 6.257 bps reduction in tail cost.

![Mean execution cost and tail risk](reports/figures/phase2/cost_risk_tradeoff.png)

The practical result is an execution framework that can be configured for different trading mandates, rather than a single model optimized only for prediction accuracy.

## 4. The economic information bottleneck

Which information is actually worth predicting? I isolate future price and future liquidity changes using counterfactual market paths, then compare the arrival-state optimal action with the best action selected using hindsight.

![Price and liquidity information headroom](reports/figures/phase2/information_value.png)

| Market | Price-only headroom (bps) | Liquidity-only headroom (bps) |
|---|---:|---:|
| USDC/WETH | 9.402 | 0.014 |
| WBTC/WETH | 2.808 | 0.046 |
| USDC/USDT | 0.021 | 0.021 |
| All pairs | **4.077** | **0.027** |

In the volatile-asset pairs, future price information has much greater potential execution value than future liquidity. In the stablecoin pair, the two are comparable. Adapting to the current liquidity state also provides 1.307 bps of mean improvement over a static policy in the liquidity-only experiment, compared with 0.027 bps of remaining hindsight headroom. The aggregate current-state gain is largely driven by USDC/USDT.

I develop a decision-stability framework that decomposes hindsight improvement into a current decision margin and the relative cost shock produced by future market changes. This explains why a statistically predictable variable may have little impact on economic decisions.

![Economically meaningful decision transitions](reports/figures/phase2/decision_transitions.png)

Only **2.43%** of orders benefit by more than 0.1 bps from perfect future liquidity information in the primary action grid. Expanding the candidate set from 17 to 47 actions yields a similar result.

## 5. Capacity, liquidity and execution risk

I investigate whether information becomes more valuable near the market's capacity boundary. The stress experiment varies order quantity relative to initial executable depth, execution opportunities, maximum price impact and the penalty for noncompletion.

![Capacity scaling and information value](reports/figures/phase2/capacity_scaling.png)

Under a representative tight-capacity configuration, liquidity hindsight headroom reaches 0.903 bps at 80% utilization with a 1,200 bps noncompletion penalty. At sufficiently high utilization, even the hindsight policy struggles to complete the order. The effects vary by configuration: information is useful when it can change a feasible economic decision, not when capacity itself prevents execution.

## Code and research outputs

| Resource | Description |
|---|---|
| [Research report (PDF)](reports/DEX_Trading_and_Liquidity_Intelligence.pdf) | Complete methods, mathematics, figures and results |
| [LaTeX source](reports/DEX_Trading_and_Liquidity_Intelligence_LaTeX.zip) | Editable paper, figures and report data |
| [Data engineering](notebooks/00_Data_Engineering.ipynb) | Acquisition, checkpoints and audits |
| [Phase I notebook](notebooks/01_Market_State_Engine.ipynb) | Tick replay, liquidity surfaces, depth and exact execution |
| [Phase II notebook](notebooks/02_Liquidity_Dynamics_and_Optimal_Execution.ipynb) | Multi-scale dynamics, AI forecasting, scenario generation, execution and final validation |
| [Execution cost engine](outputs/phase2/modules/execution_cost_engine.py) | Vectorized quote and depth reconstruction functions |
| [Phase I reports](reports/phase1/) | Market reconstruction and validation |
| [Phase II reports](reports/phase2/) | Frozen protocol, forecasts, execution and information-value results |
| [Final experimental results](reports/phase2/105_frozen_model_validation.json) | Frozen predictive and execution metrics |
| [Earlier Q3 research](reports/q3_research_report.md) | Original fee-tier competition, trading activity and liquidity economics study |

**Tools:** Python, NumPy, pandas, PyArrow, PyTorch, LightGBM, SciPy, Matplotlib, The Graph, GraphQL and Google Colab.

The notebooks use a Google Drive project directory containing historical data, checkpoints and intermediate artifacts. The public notebooks preserve source code but omit runtime outputs and transient metadata. Large raw datasets, model checkpoints and API credentials are not bundled; the report and frozen JSON results allow readers to inspect the main findings without regenerating the entire dataset. See the [Phase II reproduction notes](reports/phase2/README.md) for details.

The execution results are historical simulations, including modeled gas and noncompletion penalties, rather than live trading returns. The reported savings against immediate execution reflect the combined scheduling, routing and optimization framework, not the isolated effect of deep learning. Hindsight information headroom is a finite-action diagnostic, not a tradable return. The frozen neural models were not retrained on the final test; earlier deterministic test results were visible before the final neural extension.

Thanks for stopping by! If you would like to explore the research in more detail, take a look at the [full report](reports/DEX_Trading_and_Liquidity_Intelligence.pdf).
