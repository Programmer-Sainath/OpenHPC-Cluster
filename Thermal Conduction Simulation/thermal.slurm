#!/bin/bash
#SBATCH --job-name=thermal-mpi
#SBATCH --nodes=4
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=4
#SBATCH --time=04:00:00
#SBATCH --output=thermal-%j.out

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
module load python
module load openmpi
export NUMBA_NUM_THREADS="${SLURM_CPUS_PER_TASK}"
python -m pip install --user -r requirements.txt
srun python thermal_hpc.py --atoms 100000 --steps 100000 --threads "${SLURM_CPUS_PER_TASK}" \
  --conductivity 0.5 --left-heat-flow 0.02 --right-heat-flow -0.02 \
  --snapshot-interval 100 --output-dir "results-${SLURM_JOB_ID}"
