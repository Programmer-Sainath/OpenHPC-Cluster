# Supplementary SIR epidemic simulation (MPI)

This directory contains an MPI implementation of the supplied deterministic SIR parameter-scan and Monte Carlo workload. It is supplementary to the six archived workloads in the root README; it does not alter that workload index or its count.

## Model and parallel design

The model is the standard deterministic SIR system:

\[
\frac{dS}{dt}=-\beta\frac{SI}{N},\qquad
\frac{dI}{dt}=\beta\frac{SI}{N}-\gamma I,\qquad
\frac{dR}{dt}=\gamma I.
\]

Each scenario is integrated with classical fourth-order Runge–Kutta (RK4). The workload contains an 8-by-5 beta/gamma grid plus the requested number of random Monte Carlo beta/gamma pairs. Rank 0 creates the complete scenario list from the supplied seed, distributes disjoint scenarios to MPI ranks, gathers their results, and alone writes the output files. This is scenario-level MPI parallelism; it does not spatially decompose a single epidemic trajectory.

The random beta/gamma scenario list is generated on rank 0 and is independent of the MPI rank count. Floating-point results should be numerically consistent across rank counts because each scenario is integrated independently, although output ordering is normalized by scenario ID.

## Environment

Use Python and an `mpi4py` installation built against the same Open MPI runtime used by Slurm. The repository's archived environment is Rocky Linux 9 with Open MPI; verify the currently loaded modules before running.

```bash
python3 -m venv ~/venvs/sir-mpi
source ~/venvs/sir-mpi/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If the cluster uses modules, load the matching Python and Open MPI modules before installing or importing `mpi4py`. Do not install packages globally on the cluster.

## Run

Small local sanity run:

```bash
mpirun -np 2 python sir_mpi.py --population 10000 --initial-infected 10 \
  --days 30 --dt 0.2 --samples 20 --out smoke-results
```

Submit the four-node example from this directory:

```bash
sbatch sir_mpi.sbatch
```

The batch file requests four nodes and four MPI ranks per node, matching the repository's archived four-physical-core compute nodes. Adjust the allocation to the actual current Slurm configuration before submitting elsewhere. The wall-time request is a starting point, not a measured guarantee.

## Outputs

Rank 0 writes the following under the directory selected by `--out`:

- `scenario_summary.csv`: one row per beta/gamma grid or Monte Carlo scenario.
- `sir_timeseries.csv`: every grid trace plus a deterministic subset of Monte Carlo traces.
- `monte_carlo_ensemble.png`: means and 5th–95th percentile bands computed from all Monte Carlo traces.
- `peak_infections_histogram.png`: Monte Carlo peak-infection distribution.
- `r0_distribution.png`: distribution of \(R_0=\beta/\gamma\).
- `peak_infections_heatmap.png`: grid peak infections over beta and gamma.

No generated results or performance claims are committed as benchmark evidence. Run on the target cluster and preserve the Slurm output and accounting data before reporting timings.

## Numerical and scientific scope

This is a deterministic compartmental ODE model with parameter uncertainty represented by Monte Carlo sampling. It is not an agent-based or stochastic infection-event simulation. RK4 accuracy depends on the chosen time step; repeat with smaller `--dt` to assess time-step sensitivity. The model assumes homogeneous mixing and constant beta/gamma within each scenario, and does not include age structure, contact networks, births, deaths, waning immunity, or interventions.
