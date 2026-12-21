#!/usr/bin/env python3
"""Plot ensemble thermal profiles and rank-zero history."""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--input-dir",type=Path,default=Path("results"))
    a=p.parse_args()
    mean_path=a.input_dir/"ensemble_mean_profile.csv"
    history_path=a.input_dir/"history_rank0000.csv"
    mean=np.loadtxt(mean_path,delimiter=",",skiprows=1)
    history=np.loadtxt(history_path,delimiter=",",skiprows=1)
    if history.ndim==1: history=history.reshape(1,-1)
    x=np.arange(mean.size)
    fig,ax=plt.subplots(figsize=(10,5)); ax.plot(x,mean)
    ax.set(xlabel="Lattice site",ylabel="Mean final temperature",title="Final ensemble temperature profile")
    ax.grid(True,alpha=.3); fig.tight_layout()
    fig.savefig(a.input_dir/"ensemble_temperature_profile.png",dpi=180); plt.close(fig)
    fig,ax=plt.subplots(figsize=(10,5)); ax.plot(history[:,0],history[:,1],label="Mean")
    ax.fill_between(history[:,0],history[:,2],history[:,3],alpha=.2,label="Min–max")
    ax.set(xlabel="Step",ylabel="Temperature",title="Rank 0 temperature history")
    ax.grid(True,alpha=.3); ax.legend(); fig.tight_layout()
    fig.savefig(a.input_dir/"mean_temperature_history.png",dpi=180); plt.close(fig)


if __name__=="__main__": main()
