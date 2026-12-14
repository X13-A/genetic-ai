"""Run a simulation from the command line.

The run uses the constants of the modules and the default parameters of Simulation. Each of them can be
replaced with --config, a JSON file in the format of parameters.json (for example the parameters.json of
an earlier run), and with --set. --set has priority over --config. A constant that the module computes
from other constants (for example House.VOXEL_SIZE_M) cannot be replaced: --config ignores it, and the
module computes it again from the new values.

Examples:
    py run.py --generations 10
    py run.py --generations 10 --set Simulation.nb_agents=50 --set Agent.MAX_FOOD=6 --set Simulation.seed=0
    py run.py --generations 5 --config data/output/run_20261214_002459/parameters.json
    py run.py --generations 5 --resume data/output/run_20261214_002459/generation_009
    py run.py --list --set Agent.MAX_FOOD=6
    py run.py --generations 10 --comment "Test of a larger food reserve" --set Agent.MAX_FOOD=8
"""
import argparse
import ast
import inspect
import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "Agent"))  # The agent modules import each other by name.

# Modules with constants, in an order where each module comes after the modules that it imports.
CONSTANT_MODULES = {"Brain": ROOT / "Agent" / "Brain.py", "House": ROOT / "Agent" / "House.py",
                    "SpawnPreferences": ROOT / "Agent" / "SpawnPreferences.py",
                    "Agent": ROOT / "Agent" / "Agent.py", "Terrain": ROOT / "Terrain.py",
                    "Forest": ROOT / "Forest.py"}
DEFAULT_FOLDERS = {"maps_folder": str(ROOT / "data" / "maps"), "data_folder": str(ROOT / "data" / "trees"),
                   "output_folder": str(ROOT / "data" / "output")}


def parse_value(text):
    """A JSON value, or the text itself if it is not JSON (for example a path)."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def constant_assignments(tree):
    """The assignments of the upper case constants of a module, {name: node}."""
    return {node.targets[0].id: node for node in tree.body
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id.isupper() and not node.targets[0].id.startswith("_")}


def is_literal(node):
    """True if the value of the assignment is a literal, not computed from other names."""
    try:
        ast.literal_eval(node.value)
        return True
    except ValueError:
        return False


def load_module(name, path, tree, constants):
    """Import the module from its parsed file, with the values of constants in place of the values of the
    file. The constants computed after them, and the default arguments of the functions, use the new
    values."""
    assignments = constant_assignments(tree)
    for key, value in constants.items():
        node = assignments[key]
        if isinstance(value, list):
            value = tuple(value)  # JSON has no tuples, and the constants are tuples.
        if type(value) is int and isinstance(ast.literal_eval(node.value), float):
            value = float(value)
        node.value = ast.parse(repr(value), mode="eval").body
    ast.fix_missing_locations(tree)
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(tree, str(path), "exec"), module.__dict__)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--generations", type=int, default=1, help="Number of generations to simulate.")
    parser.add_argument("--config", type=Path, help="JSON file in the format of parameters.json.")
    parser.add_argument("--set", action="append", default=[], metavar="GROUP.NAME=VALUE",
                        help="Replace one parameter, for example Agent.MAX_FOOD=6 or Simulation.mode=individual. "
                             "The value is JSON, or a text. Use --set again for each parameter.")
    parser.add_argument("--resume", type=Path, metavar="GENERATION_FOLDER",
                        help="Continue an earlier run from this generation folder, with its parameters.")
    parser.add_argument("--list", action="store_true", help="Show all the parameters with their values, and stop.")
    parser.add_argument("--verbose", action="store_true", help="Show the progress in each generation.")
    parser.add_argument("--comment", help="Text to save in the comment.json of the run folder.")
    args = parser.parse_args()
    if args.comment is not None and not args.list:
        print(f"Comment: {args.comment}")

    trees = {name: ast.parse(path.read_text(encoding="utf-8")) for name, path in CONSTANT_MODULES.items()}
    assignments = {name: constant_assignments(tree) for name, tree in trees.items()}
    simulation_parameters = {}
    constants = {name: {} for name in CONSTANT_MODULES}

    def replace(group, name, value, from_file):
        if group == "Simulation":
            simulation_parameters[name] = value
            return
        if group not in assignments:
            raise SystemExit(f"Unknown group {group}. Groups: Simulation, {', '.join(CONSTANT_MODULES)}.")
        node = assignments[group].get(name)
        if node is None:
            raise SystemExit(f"{group} has no constant {name}.")
        if not is_literal(node):
            if from_file:
                return
            raise SystemExit(f"{group}.{name} is computed from other constants. Replace these constants.")
        constants[group][name] = value

    files = []
    if args.resume is not None:
        files.append(args.resume.parent / "parameters.json")
    if args.config is not None:
        files.append(args.config)
    for path in files:
        with open(path) as file:
            saved = json.load(file)
        if "Simulation" not in saved:  # A parameters.json of an earlier version: only the Simulation group.
            saved = {"Simulation": saved}
        for group, values in saved.items():
            for name, value in values.items():
                replace(group, name, value, from_file=True)
    for item in args.set:
        key, equal, text = item.partition("=")
        group, dot, name = key.partition(".")
        if not equal or not dot:
            raise SystemExit(f"--set {item}: the format is GROUP.NAME=VALUE.")
        replace(group, name, parse_value(text), from_file=False)

    for name, path in CONSTANT_MODULES.items():
        load_module(name, path, trees[name], constants[name])
    from Simulation import PARAMETER_MODULES, Simulation, module_parameters

    if set(PARAMETER_MODULES) != set(CONSTANT_MODULES):
        raise SystemExit("CONSTANT_MODULES of run.py is not the same as PARAMETER_MODULES of Simulation.")
    signature = {name: parameter.default for name, parameter in inspect.signature(Simulation).parameters.items()
                 if name not in ("generation_folder", "continue_run", "read_only")}
    unknown = [name for name in simulation_parameters if name not in signature]
    if unknown:
        raise SystemExit(f"Simulation has no parameter {', '.join(unknown)}. Parameters: {', '.join(signature)}.")

    if args.list:
        shown = {**signature, **DEFAULT_FOLDERS, **simulation_parameters}
        print(json.dumps({"Simulation": shown, **module_parameters()}, indent=4))
        return
    if args.resume is not None:
        simulation = Simulation.resume(args.resume, **simulation_parameters)
    else:
        simulation = Simulation(**{**DEFAULT_FOLDERS, **simulation_parameters})
    print(f"Run folder: {simulation.output_folder}")
    if args.comment is not None:
        with open(simulation.output_folder / "comment.json", "w", encoding="utf-8") as file:
            json.dump({"comment": args.comment}, file, indent=4, ensure_ascii=False)
    simulation.run(args.generations, verbose=args.verbose)


if __name__ == "__main__":
    main()
