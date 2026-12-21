# Thermal simulation – generated sample results

## Run configuration
- 10,000 sites per replica
- 2,000 time steps per replica
- 4 independent Monte Carlo replicas (distinct deterministic seeds)
- 2 Numba threads per replica
- Initial site energy/normalised temperature: 300
- Pair-collision probability: 0.5
- Left boundary energy increment: +0.02 per step
- Right boundary energy increment: -0.02 per step
- Snapshot interval: 20 steps

## Execution qualification
The same `run_replica` numerical kernel from `thermal_hpc.py` was executed locally for four sequential replicas. The environment did not have an MPI runtime or mpi4py, so this is **not an MPI/multi-node run**. The requested production target of 100,000 sites x 100,000 steps was not run; these are reduced-scale validation/sample results.

## Key results
- Mean final temperature: 300.0 in all four replicas.
- Initial total energy per replica: 3,000,000 normalized energy units.
- Final total energy per replica: 3,000,000 normalized energy units.
- Net boundary energy: approximately zero (+40 at left and -40 at right over the run).
- Absolute conservation error: 0.0 in all four replicas at reported precision.

The model redistributes energy stochastically, so individual site temperatures fluctuate strongly. Its current `conductivity` parameter is a dimensionless collision probability, not thermal conductivity in W/(m K). Temperature/energy are normalized with unit heat capacity per site. These results should not be presented as calibrated copper/aluminium/iron data or as a validated physical temperature gradient.

## Files
CSV profiles and histories, per-replica JSON metrics, ensemble summary, and PNG plots are included.
