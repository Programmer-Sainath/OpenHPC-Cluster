#!/usr/bin/env python3
"""Hybrid MPI + Numba Monte Carlo thermal-conduction lattice."""
from __future__ import annotations
import argparse, json, os, time
from pathlib import Path
import numpy as np
from mpi4py import MPI
from numba import njit, prange, set_num_threads


@njit(cache=True)
def seed_numba(seed):
    np.random.seed(seed)


@njit(parallel=True, cache=True)
def collision_step(energy, probability):
    n=energy.size
    # Pair-index loops use unit-stride prange, as required by Numba.
    for pair in prange(n//2):
        i=2*pair
        if np.random.random()<probability:
            total=energy[i]+energy[i+1]; fraction=np.random.random()
            energy[i]=fraction*total; energy[i+1]=(1.0-fraction)*total
    for pair in prange((n-1)//2):
        i=2*pair+1
        if np.random.random()<probability:
            total=energy[i]+energy[i+1]; fraction=np.random.random()
            energy[i]=fraction*total; energy[i+1]=(1.0-fraction)*total


@njit(cache=True)
def apply_boundary_flux(energy,left_q,right_q):
    actual_left=left_q
    if energy[0]+actual_left<0: actual_left=-energy[0]
    energy[0]+=actual_left
    last=energy.size-1; actual_right=right_q
    if energy[last]+actual_right<0: actual_right=-energy[last]
    energy[last]+=actual_right
    return actual_left,actual_right


def parse_args():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--atoms",type=int,default=100_000)
    p.add_argument("--steps",type=int,default=100_000)
    p.add_argument("--conductivity",type=float,default=.5,help="Collision probability [0,1], not SI conductivity")
    p.add_argument("--initial-temperature",type=float,default=300.)
    p.add_argument("--left-heat-flow",type=float,default=.02)
    p.add_argument("--right-heat-flow",type=float,default=-.02)
    p.add_argument("--threads",type=int,default=int(os.environ.get("NUMBA_NUM_THREADS","4")))
    p.add_argument("--seed",type=int,default=20261124)
    p.add_argument("--snapshot-interval",type=int,default=100)
    p.add_argument("--output-dir",type=Path,default=Path("results"))
    a=p.parse_args()
    if a.atoms<2 or a.steps<1: p.error("atoms must be >=2 and steps >=1")
    if not np.isfinite(a.conductivity) or not 0<=a.conductivity<=1: p.error("conductivity probability must be in [0,1]")
    if not np.isfinite(a.initial_temperature) or a.initial_temperature<0: p.error("initial temperature must be finite and non-negative")
    if a.threads<1 or a.snapshot_interval<1: p.error("threads and snapshot interval must be >=1")
    if not np.isfinite(a.left_heat_flow) or not np.isfinite(a.right_heat_flow): p.error("boundary heat increments must be finite")
    return a


def run_replica(a,rank):
    set_num_threads(a.threads); seed=a.seed+rank*1_000_003; seed_numba(seed)
    energy=np.full(a.atoms,a.initial_temperature,dtype=np.float64)
    history=np.empty(((a.steps+a.snapshot_interval-1)//a.snapshot_interval,4),dtype=np.float64)
    j=0; left_total=right_total=0.; initial_total=float(energy.sum())
    start=time.perf_counter()
    for step in range(1,a.steps+1):
        collision_step(energy,a.conductivity)
        ql,qr=apply_boundary_flux(energy,a.left_heat_flow,a.right_heat_flow)
        left_total+=ql; right_total+=qr
        if step%a.snapshot_interval==0 or step==a.steps:
            history[j]=step,energy.mean(),energy.min(),energy.max(); j+=1
    elapsed=time.perf_counter()-start; history=history[:j]
    expected=initial_total+left_total+right_total
    error=float(energy.sum()-expected)
    metrics={"rank":rank,"seed":seed,"atoms":a.atoms,"steps":a.steps,
      "conductivity_collision_probability":a.conductivity,"threads":a.threads,
      "elapsed_seconds":elapsed,"initial_total_energy":initial_total,
      "final_total_energy":float(energy.sum()),"left_energy_added":left_total,
      "right_energy_added":right_total,"conservation_error":error,
      "final_mean_temperature":float(energy.mean()),"final_min_temperature":float(energy.min()),
      "final_max_temperature":float(energy.max())}
    return energy,history,metrics


def main():
    a=parse_args(); comm=MPI.COMM_WORLD; rank=comm.Get_rank(); size=comm.Get_size()
    if a.threads>int(os.environ.get("SLURM_CPUS_PER_TASK",a.threads)) and rank==0:
        print("WARNING: Numba threads exceed SLURM_CPUS_PER_TASK")
    a.output_dir.mkdir(parents=True,exist_ok=True)
    if rank==0: print(f"Starting {size} replicas: {a.atoms:,} sites x {a.steps:,} steps; {a.threads} threads/rank")
    try:
        energy,history,metrics=run_replica(a,rank)
        np.savetxt(a.output_dir/f"history_rank{rank:04d}.csv",history,delimiter=",",
          header="step,mean_temperature,min_temperature,max_temperature",comments="")
        np.savetxt(a.output_dir/f"profile_rank{rank:04d}.csv",energy,delimiter=",",
          header="final_temperature",comments="")
        with open(a.output_dir/f"metrics_rank{rank:04d}.json","w") as f: json.dump(metrics,f,indent=2)
        result=(energy,metrics,None)
    except Exception as exc: result=(None,None,f"rank {rank}: {type(exc).__name__}: {exc}")
    gathered=comm.gather(result,root=0)
    if rank==0:
        errors=[x[2] for x in gathered if x[2] is not None]
        if errors: raise RuntimeError("\n".join(errors))
        profiles=np.stack([x[0] for x in gathered]); metrics=[x[1] for x in gathered]
        mean=profiles.mean(axis=0); std=profiles.std(axis=0,ddof=1) if size>1 else np.zeros(a.atoms)
        np.savetxt(a.output_dir/"ensemble_mean_profile.csv",mean,delimiter=",",header="mean_final_temperature",comments="")
        np.savetxt(a.output_dir/"ensemble_std_profile.csv",std,delimiter=",",header="std_final_temperature",comments="")
        summary={"mpi_ranks":size,"threads_per_rank":a.threads,"total_cpu_threads_requested":size*a.threads,
          "atoms_per_replica":a.atoms,"steps_per_replica":a.steps,"replicas":size,
          "mean_elapsed_seconds_per_replica":float(np.mean([m["elapsed_seconds"] for m in metrics])),
          "max_elapsed_seconds":float(np.max([m["elapsed_seconds"] for m in metrics])),
          "mean_final_temperature_across_replicas":float(np.mean([m["final_mean_temperature"] for m in metrics])),
          "replica_metrics":metrics}
        with open(a.output_dir/"ensemble_summary.json","w") as f: json.dump(summary,f,indent=2)
        print(f"Completed. Mean replica runtime: {summary['mean_elapsed_seconds_per_replica']:.2f}s; results: {a.output_dir.resolve()}")


if __name__=="__main__": main()
