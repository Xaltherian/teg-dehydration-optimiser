# TEG dehydration: surrogate model and optimiser

Natural gas leaves the well wet. Before it goes into a pipeline, a triethylene glycol (TEG) unit dries it: lean glycol soaks up water in an absorber, and a reboiler boils the water back out. The same regenerator also vents benzene, toluene, ethylbenzene and xylenes (BTEX) picked up from the gas.

This project asks one question:

**Which TEG circulation rate, reboiler temperature and stripping-gas rate meet a set dry-gas water spec with the least reboiler duty and the least BTEX vented?**

## Why this question

- Mukherjee and Diwekar studied the same trade-off with machine-learning surrogates. They found BTEX can be cut by choosing circulation rate, reboiler temperature, stripping-gas flow and absorber pressure well: [ACS Sustainable Chem. Eng. 2021, 9(3), 1213-1228](https://pubs.acs.org/doi/10.1021/acssuschemeng.0c06951). A follow-up added model uncertainty: [Energies 2021, 14, 6177](https://www.vri-custom.org/pdfpapers/energies-14-06177-v2.pdf).
- Gas processors in the UAE are putting money into real-time optimisation of this kind of unit. See ADNOC Gas, [Integrated Report 2025](https://www.adnocgas.ae/-/media/gas/investor-relation/2026/adnoc-gas_integrated-report-2025_final_english.ashx).
- I want to do it with free tools only, so anyone can rerun it.

## Plan

1. Build the absorber, flash and regenerator flowsheet in [DWSIM](https://dwsim.org/), an open-source process simulator.
2. Drive DWSIM from Python through its [automation API](https://dwsim.org/help/main/161-automation.html) to run a designed set of cases, and log every run, including the ones that fail to converge.
3. Fit a surrogate model to those runs.
4. Run a multi-objective optimisation on the surrogate (reboiler duty against BTEX, at the water spec), then re-run the chosen points in DWSIM to check them.
5. Build a small **Unity** 3D view of the unit, driven by the surrogate, so you can move the glycol rate and watch water content, duty and BTEX respond.

## How to run

You need [uv](https://docs.astral.sh/uv/). DWSIM runs only on Windows here; the code was tested with DWSIM 9.0.5, installed with `winget install --id DanWBR.DWSIM -e`.

```
uv sync
uv run pytest                     # DWSIM tests skip if DWSIM isn't installed
uv run python -m teg.dwsim_runner props flowsheets/teg.dwxmz          # list object tags
uv run python -m teg.dwsim_runner props flowsheets/teg.dwxmz "<tag>"  # one object's property IDs
uv run python -m teg.dwsim_runner run config/study.toml -n <runs> --seed <seed> --out runs/<name>.csv
```

`config/study.template.toml` shows how to name the inputs, their ranges and the outputs. If DWSIM is somewhere other than `%LOCALAPPDATA%\DWSIM`, set `DWSIM_PATH`. The Unity project in `unity/` opens with Unity 6000.6.8f1. What's done and what's left is in [TASKS.md](TASKS.md).

## Known limits, before I start

- Peng-Robinson describes TEG-water poorly. The literature uses specialised models (for example [this PR/RKS comparison](https://www.researchgate.net/publication/220274659_Computer_Simulation_of_BTEX_Emissions_in_Natural_Gas_Dehydration_Using_PR_and_RKS_Equation_of_State_With_Different_Predictive_Mixing_Rules)), so I'll present trends, not design values.
- The lean-glycol recycle may not converge reliably in batch runs. If it doesn't, I'll fix lean-TEG purity as an input and model the absorber and regenerator separately.

## Results

To be written.

## Limitations

To be written.

## Status

Started December 2026. So far this repo holds the question, the sources, the plan, and the plumbing: a DWSIM batch runner, sampling and plot helpers, and an empty Unity project. The flowsheet, results and write-up will land here as I do them; [TASKS.md](TASKS.md) has the order. No numbers appear here until they come out of a run.

## Tools and licences

DWSIM (GPL-3.0), Python, Unity. This repo's own code is MIT (see LICENSE).
