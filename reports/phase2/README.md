# Phase II — Liquidity Dynamics & Optimal Execution

The final research covers October 1, 2025 through October 1, 2026 (end exclusive, UTC). The frozen final evaluation covers July–September 2026.

## Research artifacts

- [02_full_year_minute_state.json](02_full_year_minute_state.json): minute-level state reconstruction.
- [03_multiscale_dynamics.json](03_multiscale_dynamics.json): multi-resolution dynamics.
- [06_probabilistic_dynamics.json](06_probabilistic_dynamics.json): development-period probabilistic forecasting.
- [08_optimal_execution.json](08_optimal_execution.json): development-period execution.
- [10_frozen_protocol.json](10_frozen_protocol.json): frozen economic protocol.
- [10_final_validation.json](10_final_validation.json): final counterfactual and deterministic execution analysis.
- [105_interface_audit.json](105_interface_audit.json): frozen model and execution interface audit.
- [105b_frozen_probabilistic_inference.json](105b_frozen_probabilistic_inference.json): frozen final predictive performance.
- [105_frozen_model_validation.json](105_frozen_model_validation.json): final matched execution results.

## Reproduction

The [Phase II notebook](../../notebooks/02_Liquidity_Dynamics_and_Optimal_Execution.ipynb) preserves the original 19 code cells, including recovery patches, to document the completed experiment. Runtime outputs and transient Colab metadata were removed. The public copy has not been independently rerun after sanitization. Some recovery patches are retained for provenance, not intended as a clean sequential pipeline; review their prerequisites and saved checkpoints before using them.

The original runtime uses /content/drive/MyDrive/DEX_Liquidity_Intelligence with Phase I reconstructed data, raw indexed events and checkpoints, Phase II minute states, model artifacts, and frozen protocol outputs. These large inputs and trained weights are not included in this repository. Install Python dependencies, restore the research directory and follow the original cell dependencies to reproduce the experiments. A GPU is recommended for neural training and original frozen inference reproduction. No API credentials are included in the public notebook.

The final JSON reports and LaTeX package retain the summarized results and figure sources. The homepage forecast SVG is derived from the depth rows of statistical_summary.task_summary in 105_frozen_model_validation.json. Other Phase II homepage PNG figures come from the original final validation runs.

The earlier Q3 dashboard is retained for historical compatibility but is not the focus of the final study. The previous project README is archived in [README_Q3_and_Phase_I.md](../README_Q3_and_Phase_I.md).
