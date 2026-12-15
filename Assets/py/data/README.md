# Simulation output

This file describes the files that `Simulation` saves, and how to read them. It does not describe how
the simulation works. `../README.md` describes how to start a run with `run.py`, and the meaning of
each parameter of `parameters.json`.

## Folders

Each call of `Simulation(...)` makes a new run folder in `output_folder`:

```
<output_folder>/
    run_YYYYMMDD_HHMMSS/          Date and time of the start of the run. Runs that start in the
                                  same second get _2, _3, ... at the end of the name.
        parameters.json           Parameters of the run.
        comment.json              Comment of the run (only if the run has a comment).
        generations.csv           One line for each generation of the run.
        generation_000/           One folder for each generation.
            stats.csv             One line for each agent.
            agents.pkl            The agents, as Python objects.
            forest.pkl            The forest at the end of the generation, as a Python object.
            trajectory.npz        History of the agents during the generation.
            forest_history.npz    History of the trees during the generation.
        generation_001/
        ...
```

- The number of a generation folder has 3 digits.
- A run that continues an earlier run (`Simulation.resume`) writes in the same run folder when it
  has the same parameters and continues from the last generation. In the other cases, it writes in a
  new run folder, which has only the new generations. The first new generation number is the number
  after the resumed generation.
- One generation is one year. One iteration is one second.

## Indices and units

### Agent index

The agent index `k` is the same in all the files of one generation folder:

- line `k` of `stats.csv` (column `agent`);
- item `k` of the list in `agents.pkl`;
- column `k` of the arrays of `trajectory.npz`;
- field `agent` of the events.

The agents of two generations are different agents. Agent `k` of `generation_001` is not a child of
agent `k` of `generation_000`.

### Tree index and tree id

A tree has two numbers:

- **tree index**: the position of the tree in the arrays of the forest, from 0 to `trees - 1`. It is
  the column of the tree in `forest_history.npz`, the index in `forest.pkl`, and the field `tree` of
  the events.
- **tree id**: the `id` column of `trees.csv`. The ids do not follow the line numbers of the CSV (for
  example 1, 4, 5, 6, 8). It is the field `tree_id` of the events, and the array `ids` of
  `forest_history.npz`.

`ids[tree_index] == tree_id`.

The first trees are the trees of `trees.csv`, in the order of its lines. The trees can grow new
trees during the run. A new tree goes after all the trees that exist, and gets the id after the
highest id. Thus the index and the id of a tree do not change during a run, and the number of trees
can only increase. The trees of a generation are the trees of the generation before, then the new
trees of this generation.

### Species

The species of a tree is an integer: the `id` of the species in `species.json` and the `species`
column of `trees.csv`. Read the names and the properties of the species in `species.json`, in the
data folder of the run (`parameters.json`, `Simulation.data_folder`).

### Positions

- Positions are in metres. The origin is the south-west corner of the map. `x` goes to the east and
  `y` goes to the north. The map is `Agent.WORLD_SIZE_M` metres on each side.
- One map pixel is `Agent.PIXEL_SIZE_M` metres. Row 0 of the maps is north. The center of pixel
  `(col, row)` is at `x = (col + 0.5) * PIXEL_SIZE_M`, `y = WORLD_SIZE_M - (row + 0.5) * PIXEL_SIZE_M`.

### Time

- `iteration` is the number of seconds since the start of the generation, from 0 to
  `number_of_days * day_duration`.
- Day of an iteration: `iteration // day_duration` (0 is the first day). Time in the day:
  `iteration % day_duration` seconds.

### Actions

The actions are the items of `Brain.ACTIONS`, also in `parameters.json` (`Brain.ACTIONS`). With
`NEAREST_TREES_OBSERVED = 8`:

| Index | Name | Meaning |
|---|---|---|
| 0 to 7 | `move_to_tree_0` to `move_to_tree_7` | Walk to one of the 8 nearest trees, the nearest first. |
| 8 | `move_to_spawn` | Walk to the house. |
| 9 | `collect_fruit` | Collect fruits from a tree near the agent. |
| 10 | `collect_wood` | Cut down a tree near the agent and take its wood. |
| 11 | `drop_wood` | Put all the carried wood in the house. |

If `NEAREST_TREES_OBSERVED` changes, all the indices after the moves to the trees change. Use the
names in `parameters.json` to find them.

## comment.json

The comment that the user gave to the run (`run.py --comment`). The file is only in the runs that have
a comment.

```json
{
    "comment": "Test of a larger food reserve"
}
```

## parameters.json

The parameters of the run. Each group is one class or module:

```json
{
    "Simulation": { ... },
    "Agent": { ... },
    "Brain": { ... },
    "Forest": { ... },
    "House": { ... },
    "SpawnPreferences": { ... },
    "Terrain": { ... }
}
```

### Simulation

The arguments of the `Simulation` constructor.

| Key | Unit | Meaning |
|---|---|---|
| `maps_folder` | path | Folder of the maps (`island_mask.png`, `height.png`, `slope.png`, `wind_mean.png`). |
| `data_folder` | path | Folder of `trees.csv` and `species.json`. |
| `output_folder` | path | Folder of the run folders. |
| `nb_agents` | agents | Number of agents in each generation. |
| `number_of_days` | days | Days in one generation. |
| `day_duration` | iterations | Iterations in one day. |
| `brain_cycle_duration` | iterations | Interval between two updates of the brains. |
| `fruit_cycle_duration` | iterations | Interval between two fruit growths. Also the interval of `forest_history.npz`. |
| `wood_cycle_duration` | iterations | Interval between two wood and age growths of the trees. |
| `record_interval` | iterations | Interval of the records of `trajectory.npz`. |
| `action_duration` | iterations | Most iterations with the same action. `null`: no limit. |
| `best_fraction` | fraction | Part of the agents, with the best fitness, that reproduce. |
| `wind_direction` | degrees | Direction of the test wind of the houses. 0 is +x, 90 is +z. |
| `mode` | | `"individual"` or `"global"`. The two modes give the same results. |
| `seed` | | Seed of the random generator. `null`: random seed. |

### Agent, Brain, Forest, House, SpawnPreferences, Terrain

All the upper case constants of the module, with their values during the run. For example
`Agent.MAX_FOOD`, `Agent.MAX_WOOD`, `Brain.HIDDEN_SIZE`, `Forest.TREE_REPRODUCTION_AGE` (one value
for each species id), `House.MASS_PER_WOOD`, `House.MASS_PER_VOLUME`, `Terrain.TOBLER_RATE`.
`../README.md` gives the meaning and the unit of each constant.

Tuples are saved as JSON lists. `Brain.INPUTS` gives the order of the brain inputs and
`Brain.ACTIONS` the order of the actions.

A file without these groups (only the keys of `Simulation`) comes from an earlier version.

## generations.csv

One line for each generation of the run, added at the end of the generation.

| Column | Unit | Meaning |
|---|---|---|
| `generation` | | Number of the generation. |
| `fitness_mean` | | Mean fitness of the agents. |
| `fitness_max` | | Highest fitness. |
| `food_mean` | food | Mean food eaten by an agent during the generation (`total_food`). |
| `house_wood_mean` | wood | Mean wood in the house of an agent at the end of the generation. |
| `standing_trees` | trees | Trees that are not cut down at the end of the generation. |

## stats.csv

One line for each agent, at the end of the generation. Values that are infinite are written `inf`.

| Column | Unit | Meaning |
|---|---|---|
| `agent` | | Agent index. |
| `fitness` | | Fitness of the agent. It is the value of `Simulation.evaluate`: `max_wind_speed`, or 0 if `house_wood_check` is `low` and `House.KILL_LOW_WOOD_HOUSE` is `true`, or if it is `high` and `House.KILL_HIGH_WOOD_HOUSE` is `true`. |
| `total_food` | food | Food eaten during the generation. |
| `house_wood` | wood | Wood in the house. |
| `house_wood_needed` | wood | Wood that gives the house its full mass: `MASS_PER_VOLUME * house_volume / MASS_PER_WOOD`. |
| `house_wood_check` | | `low`: `house_wood < MIN_WOOD_PERCENT * house_wood_needed`. `high`: `house_wood > MAX_WOOD_PERCENT * house_wood_needed`. `ok`: between the two. The constants are in the `House` group of `parameters.json`. Not in the runs of earlier versions. |
| `wood` | wood | Wood that the agent carries. |
| `house_volume` | m³ | Volume of the built house. |
| `total_score` | | Sum of the learning scores of the agent. |
| `spawn_x`, `spawn_y` | m | Position of the house. |
| `wind_mean` | 0 to 1 | Value of the `wind_mean` map at the house. |
| `max_wind_speed` | m/s | Highest wind speed that the house resists: the lowest of the 3 next values. |
| `failure_mode` | | Failure mode at `max_wind_speed`: `sliding`, `uplift` or `overturning`. Modes that fail at the same speed are joined with `+` (a house without wood gives `sliding+uplift+overturning`). `none`: the house resists all the winds. |
| `max_wind_sliding` | m/s | Highest wind speed before the house slides. |
| `max_wind_uplift` | m/s | Highest wind speed before the house lifts. |
| `max_wind_overturning` | m/s | Highest wind speed before the house turns over. |
| `move_to_tree_0` ... `drop_wood` | decisions | Number of decisions of each action, one column for each item of `Brain.ACTIONS`. |

A max wind speed of 0 means a house without wood, or a house that is not stable. A max wind speed of
`inf` means `wind_mean` is 0 at the house.

## trajectory.npz

History of the agents. A compressed NumPy file:

```python
import numpy as np

with np.load("generation_000/trajectory.npz") as data:
    iterations = data["iterations"]
    trajectory = data["trajectory"]
    events = data["events"]
```

`R` is the number of records and `A` the number of agents.

| Key | Shape | Type | Unit | Meaning |
|---|---|---|---|---|
| `iterations` | (R,) | int | s | Iteration of each record. |
| `trajectory` | (R, A, 2) | float32 | m | Position `(x, y)` of each agent. |
| `food` | (R, A) | float32 | food | Food of each agent, from 0 to `Agent.MAX_FOOD`. |
| `wood` | (R, A) | float32 | wood | Wood that each agent carries, from 0 to `Agent.MAX_WOOD`. |
| `speed` | (R, A) | float32 | m/s | Walking speed of the last second, with the slope. 0 if the agent did not walk. |
| `slope` | (R, A) | float32 | rise / run | Slope of the last second (0.1 is 10 % up, -0.1 is 10 % down). 0 if the agent did not walk. |
| `events` | (E,) | structured | | Collects and drops, see below. |

### Records

- There is one record every `record_interval` iterations, and one record at the end:
  `iterations = [0, record_interval, 2 * record_interval, ..., number_of_days * day_duration]`.
- Record `r` is the state after `iterations[r]` seconds. Record 0 is the state at the start, before
  the first second.
- `speed` and `slope` are the ones of the second just before the record. The walking speed can be
  higher than `Agent.MAX_SPEED` on a small descent.
- The interval of the last record can be shorter than `record_interval`.

### Events

One item for each collect or drop, in the order of the iterations. Moves are not events: use the
trajectory.

| Field | Type | Meaning |
|---|---|---|
| `iteration` | int32 | Second of the action. The action is between record `iteration // record_interval` and the next record. |
| `agent` | int32 | Agent index. |
| `action` | int8 | Index of the action in `Brain.ACTIONS`: `collect_fruit`, `collect_wood` or `drop_wood`. |
| `x`, `y` | float32 | Position of the agent during the action, in metres. |
| `tree` | int32 | Tree index. -1 for `drop_wood`. |
| `tree_id` | int32 | Tree id in `trees.csv`. -1 for `drop_wood`. |
| `species` | int8 | Species of the tree. -1 for `drop_wood`. |
| `amount` | float32 | `collect_fruit`: food collected. `collect_wood`: wood that the agent keeps. `drop_wood`: wood put in the house. |

About `amount`:

- For `collect_fruit`, `amount` is food, not a number of fruits. The number of fruits is about
  `amount / food_per_fruit` of the species, rounded up.
- For `collect_wood`, the tree gives `wood * wood_quality`, but the agent keeps at most
  `Agent.MAX_WOOD - wood carried`. The rest is lost and is not in `amount`. The wood of the tree just
  before the cut is in `forest_history.npz`, at the last record before the event.

Examples:

```python
import Brain  # Assets/py/Agent must be in sys.path.

fruits = events[events["action"] == Brain.COLLECT_FRUIT]
cuts = events[events["action"] == Brain.COLLECT_WOOD]
drops = events[events["action"] == Brain.DROP_WOOD]

food_of_agent_3 = fruits[fruits["agent"] == 3]["amount"].sum()
cut_trees = cuts["tree"]                      # Tree indices of the trees cut down.
cuts_per_species = np.bincount(cuts["species"])
```

Without the project code, use the action names of `parameters.json`:
`parameters["Brain"]["ACTIONS"].index("collect_wood")`.

### Earlier versions

A `trajectory.npz` of an earlier version can have only `trajectory` and `events`, and events without
`tree`, `tree_id`, `species` and `amount`. Test the keys with `"food" in data` and the fields with
`events.dtype.names`.

## forest_history.npz

History of the trees. A compressed NumPy file. `F` is the number of records and `T` the number of
trees at the end of the generation, with the new trees of the generation.

| Key | Shape | Type | Unit | Meaning |
|---|---|---|---|---|
| `iterations` | (F,) | int | s | Iteration of each record. |
| `ids` | (T,) | int | | Tree id of each tree index. The id of a new tree is not in `trees.csv`. |
| `born` | (T,) | int | s | Iteration of the birth of each tree in this generation. -1 for a tree that exists at the start of the generation. |
| `positions` | (T, 2) | float | m | Position `(x, y)` of each tree. |
| `species` | (T,) | int | | Species of each tree. |
| `age` | (F, T) | float32 | years | Age of each tree. |
| `wood` | (F, T) | float32 | wood | Wood of each tree. A tree that is cut down has 0. |
| `fruits` | (F, T) | float32 | fruits | Fruits of each tree. Only the whole fruits can be collected: `floor(fruits)`. |

In `age`, `wood` and `fruits`, a tree has `NaN` in the records before its birth. Use `np.nansum`,
`np.nanmean`, or the mask `~np.isnan(...)`, to ignore these values.

### Records

- There is one record every `fruit_cycle_duration` iterations, and one record at the end:
  `iterations = [0, fruit_cycle_duration, ..., number_of_days * day_duration]`.
- Record `r` is the state at iteration `iterations[r]`, after the growth of the trees of that
  iteration and before the actions of the agents. Thus record 0 is not the state of `trees.csv`: the
  trees already grew one time.
- The age and the wood change only at each wood cycle, and the fruits at each fruit cycle, see
  [Growth step](#growth-step). The fruits also change when agents collect them. The collects between
  two records are in the events.
- The food of the fruits of a tree is `floor(fruits) * food_per_fruit` of its species.
- The wood that a tree gives when it is cut down is `wood * wood_quality` of its species.
- New trees are born only at the wood cycles, after the growth of the trees, thus also at iteration 0
  (`born` can be 0). A new tree starts with age 0, wood 0 and no fruits. It is in the first record at
  or after its birth.

### Growth step

`Y = number_of_days * day_duration` is the number of iterations in one generation, thus in one year.
At an iteration that is the start of a cycle, the changes are in this order: fruits, then age and
wood, then new trees, then the record.

**Age and wood**, at each wood cycle (every `wood_cycle_duration` iterations, the first time at
iteration 0). Only the standing trees grow. The step in years is `step = wood_cycle_duration / Y`:

```
age  = age + step
wood = min(wood + wood_quality * step, wood_max of the species)
```

A tree that already has more wood than `wood_max` keeps its wood. With the default parameters
(`wood_cycle_duration = 86400`, 5 days of 86400 iterations), `step = 0.2` year: 5 steps in a
generation, 1 year in total.

**Fruits**, at each fruit cycle (every `fruit_cycle_duration` iterations, the first time at
iteration 0). The fruit season of each species is `fruit_season_year_fraction` in `species.json`:
`[start, end)`, as fractions of the year. A season can go across the end of the year (for example
`[0.9, 0.1)`). For the cycle at iteration `i`, the fraction of the year is `i / Y`:

```
cycles_per_year = Y // fruit_cycle_duration
season_cycles   = ((end - start) mod 1) * cycles_per_year
in season:      fruits = min(fruits + fruit_capacity / season_cycles, fruit_capacity)
out of season:  fruits = 0
```

`fruit_capacity` is the column of `trees.csv`, for each tree. A tree that is cut down has 0 fruits.
The fruits are fractional: only `floor(fruits)` can be collected. With the default parameters, there
are 300 fruit cycles in a generation. For example, a season of `[0.5, 0.72)` has 66 cycles, and a
tree gets `fruit_capacity / 66` fruits at each of them.

### New trees

- The trees born in this generation: `np.flatnonzero(born >= 0)`.
- The number of trees at a record `r`: `(~np.isnan(age[r])).sum()`.
- The parent of a new tree is not saved. A new tree has the species of its parent and is at most
  `Forest.TREE_REPRODUCTION_RADIUS` metres from it.
- `forest.reproduced` in `forest.pkl` tells which trees already grew their new tree.
- A tree can grow a new tree from the `Forest.TREE_REPRODUCTION_AGE` of its species
  (`parameters.json`). The new trees can also grow new trees when they are old enough.
- The number of new trees can be large: with the default parameters, about 2 000 in the first
  generation.

### Standing trees

The file does not save which trees are standing. To find them:

- the trees cut down during the generation are `events["tree"]` for the `collect_wood` events, with
  the iteration of the cut;
- the trees standing at the end are `forest.standing` in `forest.pkl`;
- the trees cut down before the generation are the ones that are not standing in the `forest.pkl`
  of the generation before;
- a tree is not standing before its birth (`born`).

The forest is the same forest for all the generations of a run: the trees that are cut down stay
down, and the trees keep their age, wood and fruits from one generation to the next.

Example: the wood of the trees of one species during the generation.

```python
with np.load("generation_000/forest_history.npz") as data:
    days = data["iterations"] / day_duration
    apples = data["species"] == 1
    apple_wood = np.nansum(data["wood"][:, apples], axis=1)
```

### Earlier versions

A `forest_history.npz` of an earlier version has no key `born` and no new trees: all the trees are in
all the records, without `NaN`. A `forest.pkl` of an earlier version has no `reproduced` attribute,
thus `Simulation.resume` cannot continue such a run.

## agents.pkl and forest.pkl

Python objects saved with `pickle`. To load them, the folders `Assets/py` and `Assets/py/Agent` must
be in `sys.path`, because the classes are in these modules:

```python
import pickle
import sys

sys.path.insert(0, "Assets/py")
sys.path.insert(0, "Assets/py/Agent")

with open("generation_000/agents.pkl", "rb") as file:
    agents = pickle.load(file)           # List of Agent, in the order of the agent indices.
with open("generation_000/forest.pkl", "rb") as file:
    forest = pickle.load(file)           # Forest.
```

A change of these classes in the code can make the old files unusable. The CSV and NPZ files do not
have this problem.

### Agent

The state of each agent at the end of the generation.

| Attribute | Meaning |
|---|---|
| `position` | `(x, y)` at the end, in metres. |
| `spawn_coords` | `(x, y)` of the house, in metres. |
| `spawn_pixel` | `(col, row)` of the house in the maps. |
| `food` | Food at the end. |
| `total_food` | Food eaten during the generation. |
| `wood` | Wood carried at the end. |
| `house_wood` | Wood in the house. |
| `house_volume` | Volume of the built house, in m³. |
| `action_counts` | Number of decisions of each action, array in the order of `Brain.ACTIONS`. |
| `total_score` | Sum of the learning scores. |
| `max_wind_speeds` | Dict `{"sliding": ..., "uplift": ..., "overturning": ...}` in m/s, as in `stats.csv`. |
| `genome` | The genes of the agent, see below. |
| `brain` | The brain at the end of the generation, after the learning of the agent. |
| `min_speed`, `max_speed` | Walking speeds on flat ground with no food and with `MAX_FOOD` food, in m/s. |
| `tree_detection_radius`, `house_detection_radius` | Distances in metres at which the agent can use a tree or its house. |
| `learning_rate`, `baseline_rate` | Learning settings of the agent. |
| `rng` | The random generator of the simulation, at the end of the generation. All the agents share it. |

The other attributes (names that start with `_`, `target`, `action`, `action_tree`,
`action_amount`, `walk_speed`, `slope`, `mean_score`) are the internal state of the last second.

### Genome

`agent.genome` holds the genes that the children get:

| Attribute | Meaning |
|---|---|
| `genome.spawn_prefs` | `SpawnPreferences`: `targets` and `weights`, one value in [0, 1] for each item of `SpawnPreferences.FEATURES` (altitude, slope, wind_mean, coast_distance). The house is on the island pixel with the highest score. |
| `genome.house` | `House`: `grid`, a bool array `(HOUSE_SIZE, HOUSE_SIZE, HOUSE_SIZE)` indexed `[x, y, z]`, with `y` up and `y = 0` on the ground. A voxel is `HOUSE_SIZE_M / HOUSE_SIZE` metres. `house.shape()` gives the built shape, `house.volume()` its volume in m³, `house.plot()` shows it. |
| `genome.brain` | `Brain` of the birth of the agent, before its learning. |

### Brain

`agent.brain` (after the learning) and `agent.genome.brain` (at the birth) have 4 float32 arrays:

| Attribute | Shape |
|---|---|
| `hidden_weights` | `(HIDDEN_SIZE, len(Brain.INPUTS))` |
| `hidden_biases` | `(HIDDEN_SIZE,)` |
| `output_weights` | `(len(Brain.ACTIONS), HIDDEN_SIZE)` |
| `output_biases` | `(len(Brain.ACTIONS),)` |

The columns of `hidden_weights` are in the order of `Brain.INPUTS`, and the lines of `output_weights`
in the order of `Brain.ACTIONS`.

### Forest

The forest at the end of the generation.

| Attribute | Meaning |
|---|---|
| `trees` | Structured array with the columns of `trees.csv` (`id`, `species`, `species_name`, `x_m`, `y_m`, `col`, `row`, `height_m`, `crown_m`, `age`, `wood`, `wood_quality`, `fruit`, `fruit_capacity`, `food_per_fruit`), then the new trees. `age` and `wood` are the values at the end. The other columns are the values of the CSV: `fruit` is not updated, use `fruits`. A new tree has the `species`, `species_name`, `wood_quality`, `fruit_capacity` and `food_per_fruit` of its parent, and 0 for `height_m` and `crown_m`. |
| `positions` | `(T, 2)` positions in metres. |
| `standing` | `(T,)` bool: True if the tree is not cut down. |
| `reproduced` | `(T,)` bool: True if the tree grew its new tree. A tree grows at most one new tree in a run. |
| `fruits` | `(T,)` fruits of each tree at the end. |
| `season_start`, `season_end` | Fruit season of each species, as fractions of the year. |
| `wood_max` | Highest wood of each species. |

## Load a saved generation in Python

`Simulation.load` loads a generation folder with all its files, and gives the same arrays as
attributes. It does not make a new run folder and it writes no file. A loaded simulation cannot run:
to continue a run, use `Simulation.resume`.

```python
from Simulation import Simulation
from SimulationStatsPlotter import SimulationStatsPlotter

simulation = Simulation.load("data/output/run_20261214_002459/generation_001")
simulation.trajectory, simulation.foods, simulation.woods, simulation.speeds, simulation.slopes
simulation.record_iterations, simulation.events
simulation.tree_births, simulation.tree_ages, simulation.tree_woods, simulation.tree_fruits
simulation.forest_iterations
simulation.agents, simulation.fitness, simulation.forest

SimulationStatsPlotter(simulation).plot_trajectories()
```

| Attribute | File and key |
|---|---|
| `record_iterations` | `trajectory.npz`, `iterations` |
| `trajectory` | `trajectory.npz`, `trajectory` |
| `foods`, `woods`, `speeds`, `slopes` | `trajectory.npz`, `food`, `wood`, `speed`, `slope` |
| `events` | `trajectory.npz`, `events` |
| `forest_iterations` | `forest_history.npz`, `iterations` |
| `tree_births` | `forest_history.npz`, `born` |
| `tree_ages`, `tree_woods`, `tree_fruits` | `forest_history.npz`, `age`, `wood`, `fruits` |
| `agents` | `agents.pkl` |
| `fitness` | `stats.csv`, `fitness` |
| `forest` | `forest.pkl` |

To compare the stats of some generations on the same plots, give a dict `{name: generation folder}`
to `SimulationStatsPlotter`. It keeps only the stats of each generation. In a notebook, checkboxes on
the side of each plot select the generations to show:

```python
plotter = SimulationStatsPlotter({
    "action 30, gen 9": "data/output/run_20261214_195820/generation_009",
    "action 3600, gen 9": "data/output/run_20261214_195928/generation_009",
})
plotter.plot_all_stats()
plotter.plot_fruits_eaten(names=["action 30, gen 9"])  # Only this generation is checked at the start.
plotter.plot_houses_map()      # One map of the houses for each generation.
plotter.plot_house_heatmap()   # Number of houses in each square of 500 m, one map for each generation.
```

`load` and `resume` show a warning when a constant of `parameters.json` is not the same as in the code.

## Size of the files

For 100 agents, 5 days of 86400 iterations, `record_interval = 10` and `fruit_cycle_duration = 1440`,
before the compression:

- `trajectory.npz`: 43 201 records, about 100 MB.
- `forest_history.npz`: 301 records of about 25 000 trees, about 90 MB. The size increases with the
  number of trees.
