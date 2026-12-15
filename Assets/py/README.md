# Run a simulation

`run.py` starts a simulation from the command line. This file describes how to use it, and gives all
the parameters that you can change. `data/README.md` describes the files that a run saves.

## Quick start

In the folder `Assets/py`:

```
py run.py --generations 10
```

Without options, the run uses the values of the code: the constants of the modules and the default
parameters of `Simulation`. It saves the run in `data/output/run_YYYYMMDD_HHMMSS/`, and writes all the
values that it used in the `parameters.json` of the run.

## Options

| Option | Meaning |
|---|---|
| `--generations N` | Number of generations to simulate. Default: 1. |
| `--set GROUP.NAME=VALUE` | Replace one parameter. Use `--set` again for each parameter. |
| `--config FILE` | Replace the parameters with the values of a JSON file in the format of `parameters.json`. |
| `--resume FOLDER` | Continue the run of a generation folder, with the parameters of that run. |
| `--list` | Show all the parameters with their values, after the replacements, and stop. |
| `--verbose` | Show the progress in each generation. |
| `--comment TEXT` | Save the text in `comment.json`, in the run folder. |
| `--help` | Show the options. |

Examples:

```
py run.py --generations 10 --set Simulation.nb_agents=50 --set Simulation.seed=0
py run.py --generations 10 --set Agent.MAX_FOOD=6 --set Agent.STARTING_FOOD=5
py run.py --generations 10 --set Simulation.action_duration=null --set Simulation.mode=individual
py run.py --generations 10 --set Forest.TREE_REPRODUCTION_AGE=[5,5,5,5,5,5]
py run.py --generations 5 --config data/output/run_20261214_002459/parameters.json
py run.py --generations 5 --resume data/output/run_20261214_002459/generation_009
py run.py --list --set House.HOUSE_SIZE=32
py run.py --generations 10 --set House.KILL_HIGH_WOOD_HOUSE=false --set House.MAX_WOOD_PERCENT=1.5
py run.py --generations 10 --comment "Test of a larger food reserve" --set Agent.MAX_FOOD=8
```

In PowerShell, put a value with spaces, brackets or quotes between single quotes:
`--set 'Forest.TREE_REPRODUCTION_AGE=[5, 5, 5, 5, 5, 5]'`.

## How the values are replaced

### Groups

`GROUP` is `Simulation` or a module: `Agent`, `Brain`, `Forest`, `House`, `SpawnPreferences`,
`Terrain`. They are the groups of `parameters.json`. `NAME` is a parameter of `Simulation` (lower
case), or a constant of the module (upper case). The names are case sensitive.

### Values

- The value is read as JSON: `6`, `0.5`, `-0.7`, `true`, `null`, `[1, 2, 3]`, `"text"`.
- If it is not JSON, the value is the text itself: `individual`, `data/maps`.
- A JSON list replaces a tuple of the code.
- An integer replaces a decimal constant as a decimal: `Agent.MAX_FOOD=6` gives `6.0`.

### Priority

From the highest priority to the lowest:

1. `--set`;
2. `--config`;
3. `--resume` (the `parameters.json` of the run);
4. the code.

A `--config` file can have only some groups and some names. The `parameters.json` of an earlier
run is a valid `--config` file: the new run uses the same values, in a new run folder, from
generation 0.

### When the values are used

`run.py` puts the new values in the modules before Python runs them. Thus all the code uses the new
values, also:

- the modules that import a constant from another module (`from Agent import MAX_FOOD`);
- the default arguments of the functions (`min_speed=MIN_SPEED`);
- the constants that a module computes from other constants (see [Computed constants](#computed-constants)).

### Errors

The run stops with an error, before the simulation, if:

- a group is not known;
- a module has no constant with this name, or `Simulation` has no parameter with this name;
- `--set` replaces a computed constant;
- the format of `--set` is not `GROUP.NAME=VALUE`.

`run.py` does not check the values. A value that does not agree with the data (for example a
`Forest.TREE_REPRODUCTION_AGE` with fewer values than the species) stops the run during the
simulation.

### Resume

`--resume generation_009` loads the agents and the forest of that generation, and simulates the next
generations from `generation_010`. It uses the `Simulation` parameters and the constants of the
`parameters.json` of the earlier run, not the values of the code. `--set` and `--config` can change
them. In that case, the run shows a warning with the constants that are not the same as in the earlier
run.

The new generations go in the folder of the earlier run if:

- all the parameters and constants are the same as in its `parameters.json`;
- `generation_009` is the last generation of that run.

If not, they go in a new run folder. Do not resume the same run in two terminals at the same time.

Do not change a parameter that changes the shape of the saved data (`Brain.NEAREST_TREES_OBSERVED`,
`Brain.HIDDEN_SIZE`, `Brain.TREE_TYPES`, `House.HOUSE_SIZE`) in a resume: the saved agents do not
agree with the new shapes.

### Runs in parallel

Each run uses one processor core. To use more cores, start more runs at the same time, for example in
different terminals. Runs that start in the same second get the folders `run_..._2`, `run_..._3`, and
so on.

### Summary of the runs

`summarize_runs.py` writes `RUNS_SUMMARY.md` in the output folder: one table for each experiment (the
runs whose comments start with the same text, before `(here`, `=` or `:`). For each run, the table gives
its comment, its number of generations, the parameters that are not the default values, and the first
and last values of `generations.csv`. Notes under the table tell when a run is from an earlier version,
not complete, or has the same parameters or results as another run. Write your own remarks in
`RUNS_REMARKS.md` in the output folder: the summary starts with them.

```
py summarize_runs.py
py summarize_runs.py --output data/output
```

## Parameters

All the parameters that you can change, with their default values. `run.py --list` gives the same
list, with the values after the replacements.

### Simulation

The parameters of the `Simulation` constructor. One iteration is one second, and one generation is
one year: `number_of_days * day_duration` iterations.

| Name | Default | Unit | Meaning |
|---|---|---|---|
| `maps_folder` | `data/maps` | path | Folder of `island_mask.png`, `height.png`, `slope.png` and `wind_mean.png`. |
| `data_folder` | `data/trees` | path | Folder of `trees.csv` and `species.json`. |
| `output_folder` | `data/output` | path | Folder of the run folders. |
| `nb_agents` | `100` | agents | Number of agents in each generation. |
| `number_of_days` | `5` | days | Days in one generation. |
| `day_duration` | `86400` | iterations | Iterations in one day. |
| `brain_cycle_duration` | `60` | iterations | Interval between two learning updates of the brains. |
| `fruit_cycle_duration` | `1440` | iterations | Interval between two fruit growths, and between two records of the forest. |
| `wood_cycle_duration` | `86400` | iterations | Interval between two growths of the age and the wood of the trees, and between two reproductions of the trees. |
| `record_interval` | `10` | iterations | Interval between two records of the agents. |
| `action_duration` | `30` | iterations | Most iterations with the same action, then the agent decides again. `null`: the agent keeps its action until it is finished. |
| `best_fraction` | `0.2` | fraction | Part of the agents, with the best fitness, that are the parents of the next generation. |
| `wind_direction` | `0.0` | degrees | Direction of the test wind of the houses. 0 is +x, 90 is +z. |
| `mode` | `"global"` | | `"global"`: all the agents update together, faster. `"individual"`: each agent updates alone. The two modes give the same results. |
| `seed` | `null` | | Seed of the random generator. `null`: a different random seed for each run. Use an integer to get the same results again. |

`fruit_cycle_duration` and `wood_cycle_duration` must not be larger than the length of a generation.
Use values that divide the length of a generation: the growth of a cycle is a fixed part of a year.

### Agent

| Name | Default | Unit | Meaning |
|---|---|---|---|
| `MAX_FOOD` | `5.0` | food | Most food that an agent can have. |
| `STARTING_FOOD` | `4.0` | food | Food of an agent at its birth. |
| `FOOD_DECAY_PER_DAY` | `2.0` | food | Food lost during one day, in equal parts at each iteration. |
| `FOOD_DECAY_OVERNIGHT` | `2.0` | food | Food lost at the start of each new day. |
| `MAX_WOOD` | `5.0` | wood | Most wood that an agent can carry. |
| `MIN_SPEED` | `0.7` | m/s | Walking speed on flat ground with no food. |
| `MAX_SPEED` | `1.4` | m/s | Walking speed on flat ground with `MAX_FOOD` food. |
| `TREE_DETECTION_RADIUS` | `5.0` | m | Distance at which an agent can collect from a tree. |
| `HOUSE_DETECTION_RADIUS` | `5.0` | m | Distance at which an agent can put wood in its house. |
| `LEARNING_RATE` | `0.01` | | Learning rate of the brain during the life of the agent. |
| `BASELINE_RATE` | `0.05` | | Rate of change of the mean score that the learning uses as a reference. |
| `MAX_GRADIENT_NORM` | `1.0` | | Largest norm of the gradient in one learning update. A larger gradient is scaled down. |
| `FOOD_SCORE` | `1.0` | | Learning score for each unit of food eaten. |
| `WOOD_SCORE` | `0.5` | | Learning score for each unit of wood collected from a tree. |
| `DROP_WOOD_SCORE` | `2.0` | | Learning score for each unit of wood put in the house. |
| `WOOD_WEIGHT_SCORE` | `0.5` | | Learning score of a move with wood: plus toward the house, minus toward a tree. |
| `HUNGER_SCORE` | `1.0` | | Learning score of a move to a tree with food, when the agent is hungry. |
| `STEP_SCORE` | `0.0` | | Learning score at each iteration. A negative value is a cost of time. |
| `MAX_DISTANCE` | `500.0` | m | Walk length that gives the full `WOOD_WEIGHT_SCORE`. |
| `MAX_TIME` | `600.0` | s | Walking time that gives the brain input 1. A longer time also gives 1. |
| `MAX_TREE_FOOD` | `60.0` | food | Food of a tree that gives the brain input 1. |
| `MAX_TREE_WOOD` | `40.0` | wood | Wood of a tree that gives the brain input 1. |
| `PIXEL_SIZE_M` | `19.53125` | m | Size of one map pixel. A property of the maps: change it only with other maps. |
| `WORLD_SIZE_M` | `20000.0` | m | Size of the map. A property of the maps: change it only with other maps. |

### Brain

| Name | Default | Unit | Meaning |
|---|---|---|---|
| `NEAREST_TREES_OBSERVED` | `8` | trees | Number of nearest trees that the brain sees. Changes the number of inputs and actions. |
| `HIDDEN_SIZE` | `16` | neurons | Number of neurons of the hidden layer. |
| `MUTATION_SIGMA` | `0.1` | | Standard deviation of the noise on a mutated parameter (weight or bias) of the brain. |
| `MUTATION_RATE` | `0.1` | probability | Probability that a parameter of the brain mutates. |
| `TREE_TYPES` | `6` | species | Number of species. A property of the data: it must be the number of species of `species.json`. |

### Forest

| Name | Default | Unit | Meaning |
|---|---|---|---|
| `TREE_REPRODUCTION_AGE` | `[9.67, 13.12, 17.79, 9.28, 20.0, 5.6]` | years | Age from which a tree can grow a new tree, one value for each species id (Peach, Apple, Island Tree, Tree Fern, Pine, Crowberry). The defaults are the mean ages of the species in `trees.csv`. |
| `TREE_REPRODUCTION_RADIUS` | `10.0` | m | Most distance between a tree and its new tree. |
| `TREE_REPRODUCTION_PROB` | `0.05` | probability | Probability that a tree grows its new tree, at each wood cycle. |
| `COLUMNS` | `["id", "species", ...]` | | Columns that `trees.csv` must have. A property of the data: do not change it. |

### House

| Name | Default | Unit | Meaning |
|---|---|---|---|
| `MASS_PER_WOOD` | `150.0` | kg | Mass of 1 unit of wood in a house. |
| `MASS_PER_VOLUME` | `150.0` | kg/m³ | Mass of a full house for each m³ of its volume. Gives the wood that a house needs. |
| `MIN_WOOD_PERCENT` | `0.2` | fraction | Least wood in a house at the end of the year, as a part of the wood that it needs (`house_wood_needed`). |
| `MAX_WOOD_PERCENT` | `2.0` | fraction | Most wood in a house at the end of the year, as a part of the wood that it needs. |
| `KILL_LOW_WOOD_HOUSE` | `true` | | `true`: a house with less wood than `MIN_WOOD_PERCENT * house_wood_needed` gets a fitness of 0. |
| `KILL_HIGH_WOOD_HOUSE` | `true` | | `true`: a house with more wood than `MAX_WOOD_PERCENT * house_wood_needed` gets a fitness of 0. |
| `HOUSE_SIZE` | `64` | voxels | Number of voxels on each side of the house grid. The time of the house calculations increases with the cube of this value. |
| `HOUSE_SIZE_M` | `4.0` | m | Side of the house grid. |
| `BLOB_COUNT` | `4` | | Number of random blobs in the shape of a house of the first generation. |
| `CROSSOVER_SMOOTHING` | `1.0` | voxels | Blur of the shape of a child house. 0: no blur. |
| `AIR_DENSITY` | `1.225` | kg/m³ | Density of the air, for the wind force. |
| `GROUND_FRICTION` | `0.6` | | Static friction coefficient between the house and the ground. |
| `GRAVITY` | `9.81` | m/s² | Acceleration of gravity. |
| `WINDWARD_CP` | `0.8` | | Pressure coefficient on a face that points into the wind. |
| `CROSSWIND_CP` | `-0.7` | | Pressure coefficient on a face parallel to the wind. |
| `LEEWARD_CP` | `-0.3` | | Pressure coefficient on a face that points away from the wind, or that is shadowed. |
| `FACE_LIGHT` | `[0.7, 0.85, 0.45, 1.0, 0.6, 0.8]` | | Brightness of the faces in the house plots. No effect on the results. |

### SpawnPreferences

| Name | Default | Unit | Meaning |
|---|---|---|---|
| `FEATURE_BLUR` | `6.0` | pixels | Blur of the maps that an agent uses to choose the place of its house. |
| `MUTATION_SIGMA` | `0.05` | | Standard deviation of the noise on a mutated spawn gene. |
| `FEATURES` | `["altitude", "slope", "wind_mean", "coast_distance"]` | | Names of the spawn features. Do not change: the code makes these 4 maps in this order. |

### Terrain

| Name | Default | Unit | Meaning |
|---|---|---|---|
| `TOBLER_RATE` | `3.5` | | How fast the walking speed decreases with the slope. |
| `FASTEST_SLOPE` | `-0.05` | rise / run | Slope with the fastest walk (a small descent). |
| `HEIGHT_RANGE_M` | `2016.679931640625` | m | Decoding of `height.png`. A property of the maps: change it only with other maps. |
| `HEIGHT_OFFSET_M` | `-200.0` | m | Decoding of `height.png`. A property of the maps: change it only with other maps. |

### Computed constants

These constants come from other constants. You cannot replace them, but they change when you change
their source. `--config` and `--resume` ignore their values.

| Name | Value |
|---|---|
| `House.VOXEL_SIZE_M` | `HOUSE_SIZE_M / HOUSE_SIZE` |
| `House.MIN_INTERIOR` | `HOUSE_SIZE ** 3 // 8`: smallest interior of a house of the first generation, in voxels. |
| `Brain.TREE_INPUTS` | Inputs of one tree: one for each species, then `time`, `food`, `wood`. |
| `Brain.INPUTS` | Inputs of the brain: the inputs of each of the `NEAREST_TREES_OBSERVED` trees, then `spawn_time`, `wood`, `food`. |
| `Brain.ACTIONS` | Actions: one move for each of the `NEAREST_TREES_OBSERVED` trees, then `move_to_spawn`, `collect_fruit`, `collect_wood`, `drop_wood`. |
| `Brain.MOVE_TO_SPAWN`, `Brain.COLLECT_FRUIT`, `Brain.COLLECT_WOOD`, `Brain.DROP_WOOD` | Indices of these actions in `ACTIONS`. |

## Add a parameter

`run.py` finds the constants itself. An upper case name that a module of the list assigns at the
top level (`NAME = value`, not in a function or a class) is a parameter. If the value is a literal
(a number, a text, a tuple of literals), you can replace it. If the value uses other names, it is a
computed constant.

To add a module, add it to `PARAMETER_MODULES` in `Simulation.py` and to `CONSTANT_MODULES` in
`run.py`, after the modules that it imports.

Constants that start with `_`, and numbers in the code of the functions, are not parameters.
