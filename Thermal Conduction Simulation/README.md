# Supplementary thermal conduction lattice (MPI + Numba)

A one-dimensional stochastic energy-exchange lattice intended for HPC experiments. Each site represents an energy-bearing cell (a coarse-grained atom/site), not a fully resolved atomistic molecular-dynamics particle.

## Model

Neighbouring sites undergo random pair collisions. Each collision redistributes the pair's combined energy, conserving energy locally. Alternating even/odd pair passes avoid overlapping writes. Boundary energy increments can heat or cool either end. Each MPI rank runs an independent Monte Carlo replica; Numba parallelizes pair operations within a rank.

The default target is 100,000 sites for 100,000 time steps. Energy is normalized with unit heat capacity per site. The `--conductivity` option is a collision probability in [0,1], **not** SI thermal conductivity. A material-specific conductivity calibration would require a separate measured or derived mapping and validation.

## Setup and run

Install dependencies in a virtual environment with an MPI-compatible `mpi4py`:

```bash
python3 -m venv ~/venvs/thermal-hpc
source ~/venvs/thermal-hpc/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Small test:

```bash
export NUMBA_NUM_THREADS=2
mpirun -np 2 python thermal_hpc.py --atoms 1000 --steps 100 --threads 2 --snapshot-interval 10 --output-dir smoke-results
python plot_results.py --input-dir smoke-results
```

Submit the full-size Slurm example using `sbatch thermal.slurm`. It requests four nodes, one MPI rank per node, and four Numba threads per rank, aligning with a four-physical-core-per-node inventory. Verify your actual cluster hardware and module names before submission.

## Outputs

Each rank writes its time history, final profile, and JSON metrics. Rank 0 gathers profiles and writes ensemble mean/std profiles and a summary JSON. The plotting utility creates a mean-temperature history and final ensemble profile plot.

## Interpretation and limitations

The model is a stochastic energy-exchange lattice, not atomistic molecular dynamics. It omits interatomic potentials, phonons, lattice geometry, electron transport, phase changes, and material-specific heat capacities. A realistic metal model requires a validated mapping from microscopic transport to collision dynamics, material-specific parameters, and comparison against experimental or trusted reference data. The conservation diagnostic checks numerical energy accounting against applied boundary increments; it does not establish physical validity.
