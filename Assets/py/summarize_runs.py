"""Write RUNS_SUMMARY.md: a summary of all the runs of an output folder.

For each run: its comment, its number of generations, the parameters that are not the default values of
the code, the first and last values of generations.csv, and notes from its files (earlier version of
the code, run not complete, wood check, failure modes, runs with the same parameters or results). The
text of RUNS_REMARKS.md in the output folder, if it exists, goes at the start of the summary.

    py summarize_runs.py
    py summarize_runs.py --output data/output
"""
import argparse
import csv
import json
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent
# Parameters that are not shown in the changed parameters.
HIDDEN = {("Simulation", "maps_folder"), ("Simulation", "data_folder"), ("Simulation", "output_folder"),
          ("Simulation", "seed")}
# Constants of the wood range rule: a run without them is from before this rule.
WOOD_RULE = ("MIN_WOOD_PERCENT", "MAX_WOOD_PERCENT", "KILL_LOW_WOOD_HOUSE", "KILL_HIGH_WOOD_HOUSE")


def read_csv(path):
    with open(path, newline="") as file:
        return list(csv.DictReader(file))


def text(value):
    if value is None:
        return "null"
    return f"{value:g}" if isinstance(value, float) else str(value)


def read_run(folder, defaults):
    """The comment, the parameters and the results of a run folder."""
    run = {"name": folder.name}
    comment = folder / "comment.json"
    run["comment"] = json.loads(comment.read_text(encoding="utf-8"))["comment"] if comment.exists() else ""
    parameters = json.loads((folder / "parameters.json").read_text())
    if "Simulation" not in parameters:  # A run of an earlier version: only the Simulation group.
        parameters = {"Simulation": parameters}
    run["parameters"] = parameters
    run["changed"], run["missing"] = [], []
    for group, values in defaults.items():
        for name, default in values.items():
            if (group, name) in HIDDEN:
                continue
            if name not in parameters.get(group, {}):
                run["missing"].append(f"{group}.{name}")
            elif parameters[group][name] != default:
                run["changed"].append(f"`{group}.{name} = {text(parameters[group][name])}`")
    # A generation folder without stats.csv is still being written.
    generations = sorted(g for g in folder.glob("generation_*") if (g / "stats.csv").exists())
    run["generations"] = len(generations)
    summary = folder / "generations.csv"
    run["summary"] = read_csv(summary)[:len(generations)] if summary.exists() else []
    run["last"] = read_csv(generations[-1] / "stats.csv") if generations else []
    run["hours_since_change"] = (time.time() - max(p.stat().st_mtime for p in folder.rglob("*"))) / 3600
    return run


def evolution(run):
    """The values of generations.csv that do not depend on the scale of the fitness."""
    return tuple((r["food_mean"], r["house_wood_mean"], r["standing_trees"]) for r in run["summary"])


def parameters_key(run):
    return json.dumps(run["parameters"], sort_keys=True)


def find_twins(runs):
    """Add to each run the runs with the same parameters (same_results or other_results), and the runs
    with other parameters but the same evolution (same_evolution)."""
    by_parameters, by_evolution = defaultdict(list), defaultdict(list)
    for run in runs:
        for name in ("maps_folder", "data_folder", "output_folder"):
            run["parameters"]["Simulation"].pop(name, None)
        by_parameters[parameters_key(run)].append(run["name"])
        if run["generations"] > 1:
            by_evolution[evolution(run)].append(run["name"])
    for run in runs:
        same = [name for name in by_parameters[parameters_key(run)] if name != run["name"]]
        twins = by_evolution.get(evolution(run), []) if run["generations"] > 1 else []
        run["same_results"] = [name for name in same if name in twins]
        run["other_results"] = [name for name in same if name not in twins]
        run["same_evolution"] = [name for name in twins if name != run["name"] and name not in same]


def names(runs):
    return ", ".join(f"`{name}`" for name in runs)


def notes(run):
    out = []
    if not run["generations"]:
        out.append("No generation finished.")
    elif run["generations"] < 10:
        out.append(f"Only {run['generations']} generation" + ("s" if run["generations"] > 1 else "")
                   + (" (it may still run)." if run["hours_since_change"] < 1 else "."))
    wood_rule = [name for name in run["missing"] if name.split(".")[1] in WOOD_RULE]
    if wood_rule:
        out.append("Before the wood range rule: the fitness is only the highest wind speed.")
    other = [name for name in run["missing"] if name not in wood_rule]
    if other:
        out.append("Earlier version, without " + names(other) + ".")
    if run["summary"] and all(float(r["food_mean"]) == 0 for r in run["summary"]):
        out.append("No food eaten in any generation.")
    last = run["last"]
    if last:
        no_wood = sum(float(r["house_wood"]) == 0 for r in last)
        if no_wood > len(last) / 2:
            out.append(f"{no_wood} of {len(last)} houses have no wood in the last generation.")
        if "house_wood_check" in last[0]:
            checks = Counter(r["house_wood_check"] for r in last)
            out.append(f"Wood check of the last generation: {checks['ok']} ok, {checks['low']} low, "
                       f"{checks['high']} high.")
        modes = Counter(r["failure_mode"] for r in last if "failure_mode" in r)
        if modes:
            out.append("Failure modes: " + ", ".join(f"{m} {n}" for m, n in modes.most_common()) + ".")
    if run["same_results"]:
        out.append("Same parameters, seed and results as " + names(run["same_results"]) + ".")
    if run["other_results"]:
        out.append("Same parameters and seed as " + names(run["other_results"])
                   + ", but other results: the code or the data was not the same.")
    if run["same_evolution"]:
        out.append("Same agents, food, wood and trees in each generation as " + names(run["same_evolution"])
                   + ": only the fitness values differ.")
    return out


def values(run):
    """The first → last values of generations.csv, as table cells."""
    if not run["summary"]:
        return "| | | | | |"
    first, last = run["summary"][0], run["summary"][-1]
    cells = [f"{float(first[key]):.1f} → {float(last[key]):.1f}"
             for key in ("fitness_mean", "fitness_max", "food_mean", "house_wood_mean")]
    cells.append(f"{first['standing_trees']} → {last['standing_trees']}")
    return "| " + " | ".join(cells) + " |"


def experiment(run):
    """The first line of the comment without its value: "Impact of min_speed (here = 0.1)" gives
    "Impact of min_speed"."""
    first_line = run["comment"].splitlines()[0] if run["comment"] else ""
    return re.split(r"\(here|=|:", first_line)[0].strip(" ,") or "Runs without a comment"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "output", help="Folder of the runs.")
    args = parser.parse_args()

    listed = subprocess.run([sys.executable, str(ROOT / "run.py"), "--list"], capture_output=True, text=True,
                            check=True)
    defaults = json.loads(listed.stdout)
    runs = [read_run(folder, defaults) for folder in sorted(args.output.glob("run_*"))
            if folder.is_dir() and (folder / "parameters.json").exists()]
    find_twins(runs)
    experiments = defaultdict(list)
    for run in runs:
        experiments[experiment(run)].append(run)

    lines = ["# Summary of the runs", "",
             f"Runs of `{args.output.name}`, on {time.strftime('%Y-%m-%d %H:%M')}. For each run: its comment, "
             "the parameters that are not the default values of the code at this date (seed and folders not "
             "shown), and the first → last generation values of `generations.csv`.", "",
             "Columns: fitness mean and max (m/s), food eaten (mean), wood in the house (mean), standing trees.",
             "", "The notes under each table come from the files of the runs.", ""]
    remarks = args.output / "RUNS_REMARKS.md"
    if remarks.exists():
        lines += remarks.read_text(encoding="utf-8").splitlines() + [""]
    for title, group in experiments.items():
        lines += [f"## {title}", "",
                  "| Run | Comment | Gens | Changed parameters | Fitness mean | Fitness max | Food | House wood "
                  "| Trees |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for run in group:
            comment = run["comment"].replace("\n", " / ").replace("|", "\\|")
            lines.append(f"| `{run['name']}` | {comment} | {run['generations']} | "
                         f"{', '.join(run['changed']) or 'none'} " + values(run))
        lines.append("")
        lines += [f"- `{run['name']}`: " + " ".join(notes(run)) for run in group if notes(run)]
        lines.append("")
    path = args.output / "RUNS_SUMMARY.md"
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"{len(runs)} runs in {len(experiments)} experiments: {path}")


if __name__ == "__main__":
    main()
