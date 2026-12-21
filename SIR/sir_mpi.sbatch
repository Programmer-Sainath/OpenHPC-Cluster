#!/bin/bash
#SBATCH --job-name=sir-mpi
#SBATCH --nodes=4
#SBATCH --ntasks-per-node=4
#SBATCH --cpus-per-task=1
#SBATCH --time=00:30:00
#SBATCH --output=sir-mpi-%j.out

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
module load python
module load openmpi
python -m pip install --user -r requirements.txt
srun python sir_mpi.py --population 100000 --initial-infected 10 \
  --days 180 --dt 0.1 --samples 1000 --seed 42 --out "results-${SLURM_JOB_ID}"
