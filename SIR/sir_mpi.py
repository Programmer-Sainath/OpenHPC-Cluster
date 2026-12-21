#!/usr/bin/env python3
"""MPI-parallel RK4 SIR parameter-grid and Monte Carlo simulation."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpi4py import MPI
import numpy as np
import pandas as pd


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--population", type=int, default=100_000)
    p.add_argument("--initial-infected", type=int, default=10)
    p.add_argument("--days", type=float, default=180.0)
    p.add_argument("--dt", type=float, default=0.1)
    p.add_argument("--samples", type=int, default=1_000)
    p.add_argument("--beta-min", type=float, default=0.1)
    p.add_argument("--beta-max", type=float, default=0.8)
    p.add_argument("--gamma-min", type=float, default=0.05)
    p.add_argument("--gamma-max", type=float, default=0.25)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--out", type=Path, default=Path("results"))
    a = p.parse_args()
    if a.population < 2 or not 0 < a.initial_infected < a.population:
        p.error("population must be >=2 and initial infected in [1, population-1]")
    if not np.isfinite(a.days) or not np.isfinite(a.dt) or a.days <= 0 or a.dt <= 0:
        p.error("days and dt must be finite and positive")
    if a.samples < 1:
        p.error("samples must be >=1")
    if not (0 < a.beta_min <= a.beta_max and 0 < a.gamma_min <= a.gamma_max):
        p.error("beta/gamma bounds must be positive and min <= max")
    return a


def build_scenarios(a):
    rng = np.random.default_rng(a.seed)
    scenarios = []
    sid = 0
    for beta in np.linspace(a.beta_min, a.beta_max, 8):
        for gamma in np.linspace(a.gamma_min, a.gamma_max, 5):
            scenarios.append(dict(scenario=sid, beta=float(beta), gamma=float(gamma), method="grid"))
            sid += 1
    bs = rng.uniform(a.beta_min, a.beta_max, a.samples)
    gs = rng.uniform(a.gamma_min, a.gamma_max, a.samples)
    for beta, gamma in zip(bs, gs):
        scenarios.append(dict(scenario=sid, beta=float(beta), gamma=float(gamma), method="monte_carlo"))
        sid += 1
    return scenarios


def rhs(s, i, beta, gamma, n):
    infection = beta * s * i / n
    recovery = gamma * i
    return -infection, infection - recovery, recovery


def run_scenario(sc, a):
    nsteps = max(1, int(round(a.days / a.dt)))
    h = a.days / nsteps
    t = np.linspace(0.0, a.days, nsteps + 1)
    S = np.empty(nsteps + 1); I = np.empty(nsteps + 1); R = np.empty(nsteps + 1)
    S[0], I[0], R[0] = a.population - a.initial_infected, a.initial_infected, 0.0
    beta, gamma = sc["beta"], sc["gamma"]
    for k in range(nsteps):
        s, i, r = S[k], I[k], R[k]
        k1 = rhs(s, i, beta, gamma, a.population)
        k2 = rhs(s+h*k1[0]/2, i+h*k1[1]/2, beta, gamma, a.population)
        k3 = rhs(s+h*k2[0]/2, i+h*k2[1]/2, beta, gamma, a.population)
        k4 = rhs(s+h*k3[0], i+h*k3[1], beta, gamma, a.population)
        S[k+1] = s+h*(k1[0]+2*k2[0]+2*k3[0]+k4[0])/6
        I[k+1] = i+h*(k1[1]+2*k2[1]+2*k3[1]+k4[1])/6
        R[k+1] = r+h*(k1[2]+2*k2[2]+2*k3[2]+k4[2])/6
    peak = int(np.argmax(I))
    return dict(scenario=sc["scenario"], beta=beta, gamma=gamma, method=sc["method"],
                R0=beta/gamma, peak_infected=float(I[peak]), peak_day=float(t[peak]),
                final_recovered=float(R[-1]), S=S, I=I, R=R)


def write_outputs(results, a, size):
    out = a.out; out.mkdir(parents=True, exist_ok=True)
    results.sort(key=lambda x: x["scenario"])
    cols = ["scenario","beta","gamma","method","R0","peak_infected","peak_day","final_recovered"]
    summary = pd.DataFrame([{k:r[k] for k in cols} for r in results])
    summary.to_csv(out/"scenario_summary.csv", index=False)
    nsteps = len(results[0]["S"])-1
    t = np.linspace(0, a.days, nsteps+1)
    mc = [r for r in results if r["method"] == "monte_carlo"]
    grid = [r for r in results if r["method"] == "grid"]
    stride = max(1, len(mc)//100)
    chosen = {r["scenario"] for j,r in enumerate(mc) if j % stride == 0}
    rows = []
    for r in results:
        if r["method"] == "grid" or r["scenario"] in chosen:
            rows.extend((r["scenario"],r["method"],r["beta"],r["gamma"],day,
                         r["S"][j],r["I"][j],r["R"][j]) for j,day in enumerate(t))
    pd.DataFrame(rows,columns=["scenario","method","beta","gamma","time","S","I","R"]).to_csv(out/"sir_timeseries.csv",index=False)
    fig, ax = plt.subplots(figsize=(10,6))
    for field,label in (("S","Susceptible"),("I","Infected"),("R","Recovered")):
        vals=np.stack([r[field] for r in mc]); mean=vals.mean(axis=0)
        lo,hi=np.percentile(vals,[5,95],axis=0)
        ax.plot(t,mean,label=f"{label} mean"); ax.fill_between(t,lo,hi,alpha=.16,label=f"{label} 5–95%")
    ax.set(xlabel="Time (days)",ylabel="People",title="Monte Carlo SIR ensemble"); ax.grid(True,alpha=.3); ax.legend()
    fig.tight_layout(); fig.savefig(out/"monte_carlo_ensemble.png",dpi=180); plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,5)); ax.hist([r["peak_infected"] for r in mc],bins=35,edgecolor="black")
    ax.set(xlabel="Peak infected people",ylabel="Simulations",title="Peak infection distribution"); ax.grid(True,axis="y",alpha=.3)
    fig.tight_layout(); fig.savefig(out/"peak_infections_histogram.png",dpi=180); plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,5)); ax.hist([r["R0"] for r in mc],bins=35,edgecolor="black")
    ax.axvline(1,linestyle="--",label="R0 = 1"); ax.set(xlabel="R0 = beta / gamma",ylabel="Simulations",title="R0 distribution")
    ax.legend(); ax.grid(True,axis="y",alpha=.3); fig.tight_layout(); fig.savefig(out/"r0_distribution.png",dpi=180); plt.close(fig)
    gf=summary[summary.method=="grid"]; pivot=gf.pivot(index="gamma",columns="beta",values="peak_infected").sort_index()
    fig,ax=plt.subplots(figsize=(9,6)); im=ax.imshow(pivot.values,origin="lower",aspect="auto")
    ax.set_xticks(range(len(pivot.columns)),[f"{v:.2f}" for v in pivot.columns]); ax.set_yticks(range(len(pivot.index)),[f"{v:.2f}" for v in pivot.index])
    ax.set(xlabel="Transmission rate (beta)",ylabel="Recovery rate (gamma)",title="Peak infections by beta and gamma")
    fig.colorbar(im,ax=ax,label="Peak infected"); fig.tight_layout(); fig.savefig(out/"peak_infections_heatmap.png",dpi=180); plt.close(fig)
    print(f"Completed {len(results)} scenarios on {size} MPI ranks; outputs: {out.resolve()}")


def main():
    a=parse_args(); comm=MPI.COMM_WORLD; rank=comm.Get_rank(); size=comm.Get_size()
    if rank==0:
        scenarios=build_scenarios(a); chunks=[scenarios[j::size] for j in range(size)]
        print(f"Distributing {len(scenarios)} scenarios across {size} MPI ranks")
    else: chunks=None
    local=comm.scatter(chunks,root=0); values=[]; errors=[]
    for sc in local:
        try: values.append(run_scenario(sc,a))
        except Exception as exc: errors.append(f"rank {rank}, scenario {sc['scenario']}: {type(exc).__name__}: {exc}")
    gathered=comm.gather((values,errors),root=0); code=0
    if rank==0:
        failures=[e for _,es in gathered for e in es]
        if failures: print("\n".join(failures),file=sys.stderr); code=1
        else:
            all_results=[x for rs,_ in gathered for x in rs]
            try: write_outputs(all_results,a,size)
            except Exception as exc: print(f"Output error: {type(exc).__name__}: {exc}",file=sys.stderr); code=1
    return comm.bcast(code,root=0)


if __name__ == "__main__":
    raise SystemExit(main())
