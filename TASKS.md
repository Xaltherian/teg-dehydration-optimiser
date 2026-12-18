# Tasks

The order I'm working in. **DONE** items are the plumbing (environment, test harness, helpers); they were set up with Claude Code, an AI coding assistant, and their commits say so. Items marked **DEV** are the engineering, which I do myself. Hours are my estimates before starting.

Plumbing: about 5 hours. Engineering: about 53 hours.

## Plumbing (DONE)

- [x] **DONE** uv project on Python 3.12, ruff, pytest, GitHub Actions CI.
- [x] **DONE** `teg/dwsim_runner.py`: opens a DWSIM file, sets named inputs, solves, reads named outputs, logs one CSV row per run (failures too). Tested on DWSIM's own Cavett sample, not on a TEG flowsheet.
- [x] **DONE** `teg/sampling.py`: Latin hypercube over the ranges in `config/study.toml`.
- [x] **DONE** `teg/plots.py`: design coverage, run status, response and parity plots. No data.
- [x] **DONE** `unity/`: empty Unity 6 project (URP) and `LookupTable.cs`, which reads a CSV into a dictionary, with Edit Mode tests.

## Engineering (DEV)

1. **DEV** Read up before touching DWSIM. (4 h)
   - Read first: GPSA Engineering Data Book, Section 20 (Dehydration); Mukherjee and Diwekar, ACS Sustainable Chem. Eng. 2021, 9(3), 1213-1228; the gas dehydration chapter of Kidnay, Parrish and McCartney, *Fundamentals of Natural Gas Processing*.
   - Done when: `docs/notes.md` lists the unit's main variables, what each one trades off, and the usual design constraints, each with a citation.

2. **DEV** Choose the property package and justify it. (4 h)
   - Read first: DWSIM's property package documentation; the PR/RKS BTEX paper linked in the README.
   - Done when: `docs/property-package.md` compares the packages DWSIM offers for TEG, water and BTEX, picks one, and checks it against one published TEG-water data point or water-content chart, with the size of the gap stated.

3. **DEV** Build the flowsheet in the DWSIM GUI: absorber, flash tank, lean/rich exchanger, regenerator with reboiler, stripping gas, lean-TEG recycle. (8 h)
   - Read first: GPSA Section 20 process descriptions; DWSIM's absorber and distillation column docs.
   - Done when: `flowsheets/teg.dwxmz` solves at a base case I can defend, and `docs/flowsheet.md` has a screenshot and the base-case inputs with their sources.

4. **DEV** Check mass-balance closure for water, TEG and BTEX. (3 h)
   - Read first: any material-balance chapter of an intro chemical engineering text (for example Himmelblau and Riggs).
   - Done when: `docs/flowsheet.md` has in/out totals per component and a tolerance I chose and justified; the flowsheet meets it.

5. **DEV** Pick the inputs, their ranges, the outputs and the dry-gas water spec. (3 h)
   - Use `uv run python -m teg.dwsim_runner props flowsheets/teg.dwxmz` to find tags and property IDs.
   - Done when: `config/study.toml` is filled in from `config/study.template.toml`, and every range and the water spec has a reason and a source in `docs/notes.md`.

6. **DEV** Test recycle convergence in batch runs. (3 h)
   - Run a small design with and without `--keep-state` and look at the failures.
   - Done when: I've decided between reopening the file each run and keeping state, and, if the recycle won't converge reliably, switched to the fallback in the README (fixed lean-TEG purity, absorber and regenerator modelled apart). Decision written down with the evidence.

7. **DEV** Run the full design. (3 h)
   - Read first: McKay, Beckman and Conover, Technometrics 21(2), 239-245 (1979), on Latin hypercube sampling.
   - Done when: the run log is committed, I've chosen and justified the number of runs, and failed runs are explained, not just dropped.

8. **DEV** Choose and train the surrogate. (6 h)
   - Read first: Forrester, Sobester and Keane, *Engineering Design via Surrogate Modelling* (Wiley, 2008), chapters 1 and 2.
   - Done when: a held-out test shows the surrogate's error for each output, I've said why I picked the model and the error measure, and parity plots are in `docs/`.

9. **DEV** Optimise: reboiler duty against BTEX vented, subject to the water spec. (5 h)
   - Read first: Deb et al., "A fast and elitist multiobjective genetic algorithm: NSGA-II", IEEE Trans. Evol. Comput. 6(2), 182-197 (2002).
   - Done when: I've chosen a method, produced the Pareto front, and written what the front says about the trade-off.

10. **DEV** Re-run the chosen points in DWSIM. (2 h)
    - Done when: the picks are run through `teg.dwsim_runner`, and the surrogate's prediction against DWSIM's answer is reported for each one.

11. **DEV** Build the Unity view. (8 h)
    - Read first: Unity Manual pages on TextAsset and UI Toolkit.
    - Done when: a scene shows the unit; moving the glycol rate (and any other inputs I choose) updates water content, duty and BTEX from a table exported by the surrogate and read with `LookupTable`. How the table is laid out is my call.

12. **DEV** Write Results and Limitations in the README. (4 h)
    - Done when: every number in the README comes from a run in this repo, and Limitations covers the property package, the convergence choice and the surrogate's error.
