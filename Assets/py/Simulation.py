# Evolution of the agents of the island: simulation of each generation, evaluation, reproduction.
import ast
import csv
import json
import math
import pickle
import sys
import time
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent / "Agent"))  # The agent modules import each other by name.

import Agent as agent_module  # noqa: E402
import Brain  # noqa: E402
import Forest as forest_module  # noqa: E402
import House as house_module  # noqa: E402
import SpawnPreferences as spawn_module  # noqa: E402
import Terrain as terrain_module  # noqa: E402
from Agent import Agent, MAX_FOOD  # noqa: E402
from Forest import Forest  # noqa: E402
from House import MASS_PER_WOOD  # noqa: E402
from Population import Population  # noqa: E402
from SpawnPreferences import build_features  # noqa: E402
from Terrain import Terrain  # noqa: E402

# Map files in the maps folder, and the value that gives 1 after the normalization (the range in bits)
MAP_FILES = (("island_mask.png", 2.0**8), ("height.png", 2.0 ** 16), ("slope.png", 2.0**8),
             ("wind_mean.png", 2.0**8))
FAILURE_MODES = ("sliding", "uplift", "overturning")
# Collects and drops of the agents during a generation: when, who, what and where. tree is the index
# of the tree in the forest arrays and in forest_history.npz, and tree_id is its id in trees.csv.
# tree, tree_id and species are -1 for a drop. amount is the food collected, or the wood collected or
# dropped.
EVENT_TYPE = np.dtype([("iteration", np.int32), ("agent", np.int32), ("action", np.int8),
                       ("x", np.float32), ("y", np.float32), ("tree", np.int32), ("tree_id", np.int32),
                       ("species", np.int8), ("amount", np.float32)])
# Modules whose constants go in parameters.json, next to the parameters of the simulation.
PARAMETER_MODULES = {"Agent": agent_module, "Brain": Brain, "Forest": forest_module, "House": house_module,
                     "SpawnPreferences": spawn_module, "Terrain": terrain_module}
STAT_FIELDS = (("agent", "fitness", "total_food", "house_wood", "house_wood_needed", "house_wood_check", "wood",
                "house_volume", "total_score", "spawn_x", "spawn_y", "wind_mean", "max_wind_speed", "failure_mode")
               + tuple(f"max_wind_{mode}" for mode in FAILURE_MODES) + Brain.ACTIONS)


def module_parameters():
    """Return the constants of each module of PARAMETER_MODULES, as in JSON: the upper case names that
    the module assigns, not the names that it imports."""
    parameters = {}
    for name, module in PARAMETER_MODULES.items():
        tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
        names = [target.id for node in tree.body if isinstance(node, ast.Assign) for target in node.targets
                 if isinstance(target, ast.Name) and target.id.isupper() and not target.id.startswith("_")]
        parameters[name] = json.loads(json.dumps({key: getattr(module, key) for key in names}))
    return parameters


def json_value(value):
    """Return the value as in a JSON file: a tuple becomes a list and a path becomes a text."""
    return json.loads(json.dumps(value, default=str))


class Simulation:
    """Population of agents that live on the island, one generation after the other.

    maps_folder contains the MAP_FILES. data_folder contains trees.csv and species.json. Each run saves
    its generations in a new folder in output_folder: the parameters of the simulation
    (parameters.json), the agents (agents.pkl), their stats (stats.csv), the forest (forest.pkl) at
    the end of each generation, the history of the agents (trajectory.npz) and of the forest
    (forest_history.npz) during each generation, and the summary of all the generations
    (generations.csv). See simulate for the history.

    With generation_folder, a generation folder of an earlier run, the run continues the evolution of
    that generation: its agents reproduce with their saved fitness, in its forest. The first new
    generation has the next number. The random generator continues from its saved state and seed is
    not used, thus the run gives the same results as a run without a stop. With continue_run, the new
    generations go in the folder of the earlier run, and not in a new folder.

    One iteration is one second, and one generation is one year: each generation starts at the start
    of the year. The forest stays the same for all the generations: the trees that fall stay down.
    """

    NB_AGENTS = 100
    NUMBER_OF_DAYS = 5              # Days in one generation, thus in one year.
    DAY_DURATION = 86400            # Iterations in one day.
    BRAIN_CYCLE_DURATION = 60       # The brains of the agents update every BRAIN_CYCLE_DURATION iterations.
    FRUIT_CYCLE_DURATION = 1440     # The fruit trees grow fruits every FRUIT_CYCLE_DURATION iterations.
    WOOD_CYCLE_DURATION = 86400     # The trees grow older and grow wood every WOOD_CYCLE_DURATION iterations.
    RECORD_INTERVAL = 10            # The state of the agents is recorded every RECORD_INTERVAL iterations.
    ACTION_DURATION = 30            # Maximum iterations with the same action. None: no maximum.
    BEST_FRACTION = 0.2             # Part of the agents, with the best fitness, that reproduce.
    WIND_DIRECTION = 0.0            # Direction of the test wind of the houses, in degrees. 0 is +x, 90 is +z.
    # "individual": each agent updates alone. "global": a Population updates all the agents together,
    # with the same results, faster.
    MODE = "global"

    def __init__(self, maps_folder, data_folder, output_folder, nb_agents=NB_AGENTS,
                 number_of_days=NUMBER_OF_DAYS, day_duration=DAY_DURATION,
                 brain_cycle_duration=BRAIN_CYCLE_DURATION, fruit_cycle_duration=FRUIT_CYCLE_DURATION,
                 wood_cycle_duration=WOOD_CYCLE_DURATION,
                 record_interval=RECORD_INTERVAL, action_duration=ACTION_DURATION,
                 best_fraction=BEST_FRACTION, wind_direction=WIND_DIRECTION, mode=MODE, seed=None,
                 generation_folder=None, continue_run=False, read_only=False):
        if mode not in ("individual", "global"):
            raise ValueError(f'mode must be "individual" or "global", not {mode!r}.')
        if (continue_run or read_only) and generation_folder is None:
            raise ValueError("continue_run and read_only need a generation_folder.")
        self.parameters = {
            "maps_folder": str(maps_folder), "data_folder": str(data_folder),
            "output_folder": str(output_folder), "nb_agents": nb_agents, "number_of_days": number_of_days,
            "day_duration": day_duration, "brain_cycle_duration": brain_cycle_duration,
            "fruit_cycle_duration": fruit_cycle_duration, "wood_cycle_duration": wood_cycle_duration,
            "record_interval": record_interval,
            "action_duration": action_duration, "best_fraction": best_fraction,
            "wind_direction": wind_direction, "mode": mode, "seed": seed,
        }
        self.nb_agents = nb_agents
        self.number_of_days = number_of_days
        self.day_duration = day_duration
        self.brain_cycle_duration = brain_cycle_duration
        self.fruit_cycle_duration = fruit_cycle_duration
        self.wood_cycle_duration = wood_cycle_duration
        self.record_interval = record_interval
        self.action_duration = action_duration
        self.iterations = number_of_days * day_duration    # One generation, thus one year.
        self.best_fraction = best_fraction
        self.wind_direction = wind_direction
        self.mode = mode
        self.rng = np.random.default_rng(seed)

        maps_folder = Path(maps_folder)
        self.maps = [np.array(Image.open(maps_folder / name), dtype=np.float32) / scale
                     for name, scale in MAP_FILES]
        island_mask, height, slope, wind_mean = self.maps
        self.features, self.inside = build_features(height, slope, wind_mean, island_mask)
        self.tree_path = Path(data_folder) / "trees.csv"
        self.species_path = Path(data_folder) / "species.json"
        self.forest = Forest(self.tree_path, self.species_path)
        self.terrain = Terrain(maps_folder / "height.png")

        self.read_only = read_only
        if continue_run or read_only:
            self.output_folder = Path(generation_folder).parent
        else:
            self.output_folder = self._new_run_folder(Path(output_folder))
            with open(self.output_folder / "parameters.json", "w") as file:
                json.dump({"Simulation": self.parameters, **module_parameters()}, file, indent=4)
        self.record_iterations = self.trajectory = self.foods = self.woods = None
        self.speeds = self.slopes = self.events = None
        self.forest_iterations = self.tree_births = self.tree_ages = self.tree_woods = self.tree_fruits = None
        if generation_folder is None:
            self.generation = 0
            self.agents = [Agent(self.rng) for _ in range(nb_agents)]
            for agent in self.agents:
                agent.spawn(self.features, self.inside)
            self.fitness = None
        else:
            self.load_generation(generation_folder)

    @staticmethod
    def _new_run_folder(output_folder):
        """Make and return a new folder run_YYYYMMDD_HHMMSS in output_folder. If a run that started in
        the same second has this folder, the name gets _2, _3, and so on."""
        output_folder.mkdir(parents=True, exist_ok=True)
        name = datetime.now().strftime("run_%Y%m%d_%H%M%S")
        number = 1
        while True:
            folder = output_folder / (name if number == 1 else f"{name}_{number}")
            try:
                folder.mkdir()
                return folder
            except FileExistsError:
                number += 1

    @classmethod
    def resume(cls, generation_folder, **changes):
        """Return a simulation that continues the run of generation_folder, with the parameters of that
        run. changes replaces some of these parameters, for example mode="individual".

        The constants of the other modules cannot change here: a warning gives the constants that are
        not the same as in the run.

        If the parameters and the constants are the same as in the run, and generation_folder is the
        last generation of the run, the new generations go in the same run folder. If not, they go in a
        new run folder.
        """
        parameters, constants_changed = cls._run_parameters(generation_folder)
        changed = constants_changed or any(json_value(value) != json_value(parameters.get(name))
                                           for name, value in changes.items())
        generation_folder = Path(generation_folder)
        last = max(folder.name for folder in generation_folder.parent.glob("generation_*"))
        parameters.update(changes)
        return cls(**parameters, generation_folder=generation_folder,
                   continue_run=not changed and generation_folder.name == last)

    @classmethod
    def load(cls, generation_folder):
        """Return the simulation of a saved generation, to read its data or plot its stats. It does not
        make a run folder and it cannot run: to continue the run, use resume."""
        return cls(**cls._run_parameters(generation_folder)[0], generation_folder=generation_folder,
                   read_only=True)

    @staticmethod
    def _run_parameters(generation_folder):
        """Return the parameters of the simulation of the run of generation_folder, and True if a
        constant of the modules is not the same as in the run. A warning gives these constants."""
        with open(Path(generation_folder).parent / "parameters.json") as file:
            saved = json.load(file)
        if "Simulation" not in saved:  # A run without the constants of the modules.
            saved = {"Simulation": saved}
        changed = [f"{module}.{name}: {value} in the run, {current[name]} now"
                   for module, current in module_parameters().items() if module in saved
                   for name, value in saved[module].items() if current.get(name) != value]
        if changed:
            warnings.warn("Constants not the same as in the run:\n" + "\n".join(changed))
        return saved["Simulation"], bool(changed)

    def load_generation(self, folder):
        """Load the agents, their fitness and the forest of a generation folder. The next call to run
        starts with the reproduction of these agents."""
        folder = Path(folder)
        self.generation = int(folder.name.split("_")[-1])
        self.agents = self.load_agents(folder / "agents.pkl")
        with open(folder / "stats.csv", newline="") as file:
            self.fitness = np.array([float(row["fitness"]) for row in csv.DictReader(file)])
        with open(folder / "forest.pkl", "rb") as file:
            self.forest = pickle.load(file)
        self.rng = self.agents[0].rng  # The agents share the generator of the simulation.
        if (folder / "trajectory.npz").exists():
            with np.load(folder / "trajectory.npz") as data:
                self.trajectory, self.events = data["trajectory"], data["events"]
                if "food" in data:
                    self.record_iterations, self.foods, self.woods, self.speeds, self.slopes = (
                        data[name] for name in ("iterations", "food", "wood", "speed", "slope"))
        if (folder / "forest_history.npz").exists():
            with np.load(folder / "forest_history.npz") as data:
                self.forest_iterations, self.tree_ages, self.tree_woods, self.tree_fruits = (
                    data[name] for name in ("iterations", "age", "wood", "fruits"))
                if "born" in data:
                    self.tree_births = data["born"]

    def run(self, generations, verbose=False):
        """Simulate, evaluate and save the given number of generations.

        Each generation after the first comes from the reproduction of the last one. At the end, the
        agents, the forest, the trajectory and the fitness are the ones of the last generation.
        """
        if self.read_only:
            raise RuntimeError("This simulation comes from Simulation.load and cannot run. Use "
                               "Simulation.resume to continue the run.")
        for _ in range(generations):
            start = time.time()
            if self.fitness is not None:
                self.agents = self.reproduce()
                self.generation += 1
            self.simulate(verbose=verbose)
            self.fitness = np.array([self.evaluate(agent) for agent in self.agents])
            self.save()
            print(f"Generation {self.generation}: fitness mean {self.fitness.mean():.3f}, "
                  f"max {self.fitness.max():.3f}, {time.time() - start:.0f} s")

    def simulate(self, verbose=False):
        """Live one generation in the forest, and record its history.

        Every record_interval iterations, and at the end, the state of the agents goes in
        self.trajectory, (records, agents, 2) in metres, and in self.foods, self.woods (wood carried),
        self.speeds (m/s) and self.slopes, (records, agents). The speed and the slope are the ones of
        the last second, 0 if the agent did not walk. self.record_iterations gives the iteration of each
        record. The collects and drops of the agents go in self.events, see EVENT_TYPE.

        Every fruit cycle, after the growth of the trees, and at the end, the state of the trees goes in
        self.tree_ages (years), self.tree_woods and self.tree_fruits, (records, trees), with the trees of
        the end of the generation. A tree has NaN in the records before its birth. self.tree_births gives
        the iteration of the birth of each tree, -1 for the trees of the start of the generation.
        self.forest_iterations gives the iteration of each record. The ids in trees.csv, the positions
        and the species of the trees are self.forest.trees["id"], self.forest.positions and
        self.forest.trees["species"]. The column of a tree in these records is its index in the events.
        """
        records = -(-self.iterations // self.record_interval) + 1
        self.record_iterations = np.minimum(np.arange(records) * self.record_interval, self.iterations)
        self.trajectory = np.zeros((records, len(self.agents), 2), dtype=np.float32)
        self.foods, self.woods, self.speeds, self.slopes = (
            np.zeros((records, len(self.agents)), dtype=np.float32) for _ in range(4))
        records = -(-self.iterations // self.fruit_cycle_duration) + 1
        self.forest_iterations = np.minimum(np.arange(records) * self.fruit_cycle_duration, self.iterations)
        self.tree_births = np.full(len(self.forest.trees), -1)
        forest_records = []
        events = []
        population = Population(self.agents, self.forest, self.terrain) if self.mode == "global" else None
        start = time.time()
        for iteration in range(self.iterations):
            if iteration > 0 and iteration % self.day_duration == 0:
                if population is None:
                    for agent in self.agents:
                        agent.new_day()
                else:
                    population.new_day()
            if iteration % self.fruit_cycle_duration == 0:
                self.forest.grow_fruits(iteration // self.fruit_cycle_duration,
                                        self.iterations // self.fruit_cycle_duration)
            if iteration % self.wood_cycle_duration == 0:
                born = self.forest.update(self.iterations / self.wood_cycle_duration, self.rng, self.inside)
                if born:
                    self.tree_births = np.concatenate([self.tree_births, np.full(born, iteration)])
                    if population is not None:
                        population.build_search_tree()
            if iteration % self.fruit_cycle_duration == 0:
                forest_records.append(self._forest_state())
            if iteration % self.brain_cycle_duration == 0:
                if population is None:
                    for agent in self.agents:
                        agent.update_brain()
                else:
                    population.update_brain()
            if iteration % self.record_interval == 0:
                self._record_agents(iteration // self.record_interval, population)
            if verbose and iteration % max(self.iterations // 10, 1) == 0:
                print(f"Iteration {iteration}/{self.iterations}: {self.forest.standing.sum()} trees, "
                      f"{sum(a.house_wood for a in self.agents):.1f} wood in houses, {time.time() - start:.0f} s")
            if population is None:
                decided = [k for k, agent in enumerate(self.agents)
                           if agent.update(self.forest, self.terrain, self.day_duration, self.action_duration)]
            else:
                decided = population.update(self.day_duration, self.action_duration)
            for k in decided:
                agent = self.agents[k]
                if agent.action >= Brain.COLLECT_FRUIT:
                    tree, tree_id, species = -1, -1, -1
                    if agent.action_tree is not None:
                        tree = agent.action_tree
                        tree_id, species = self.forest.trees[["id", "species"]][tree]
                    events.append((iteration, k, agent.action, *agent.position, tree, tree_id, species,
                                   agent.action_amount))
        self._record_agents(-1, population)
        forest_records.append(self._forest_state())
        self.tree_ages, self.tree_woods, self.tree_fruits = (
            np.full((len(forest_records), len(self.forest.trees)), np.nan, dtype=np.float32) for _ in range(3))
        for record, states in enumerate(forest_records):
            for history, state in zip((self.tree_ages, self.tree_woods, self.tree_fruits), states):
                history[record, :len(state)] = state
        self.events = np.array(events, dtype=EVENT_TYPE)
        if population is not None:
            population.finish()

    def _record_agents(self, record, population):
        agents = self.agents
        if population is None:
            self.trajectory[record] = [agent.position for agent in agents]
            self.foods[record] = [agent.food for agent in agents]
            self.speeds[record] = [agent.walk_speed for agent in agents]
            self.slopes[record] = [agent.slope for agent in agents]
        else:
            self.trajectory[record] = population.positions
            self.foods[record] = population.food
            self.speeds[record] = population.walk_speeds
            self.slopes[record] = population.slopes
        self.woods[record] = [agent.wood for agent in agents]

    def _forest_state(self):
        """Age, wood and fruits of the trees, as float32."""
        forest = self.forest
        return tuple(values.astype(np.float32) for values in (forest.trees["age"], forest.trees["wood"],
                                                              forest.fruits))

    def evaluate(self, agent):
        """Fitness of an agent: the highest wind speed that its house resists, see max_wind_speeds. The
        fitness is 0 if the wood of the house is not in the correct range (see House.wood_check) and the
        KILL_LOW_WOOD_HOUSE or KILL_HIGH_WOOD_HOUSE constant of House is True.

        It also puts in agent.max_wind_speeds the resistance of each failure mode, and in
        agent.house_wood_check the result of House.wood_check.
        """
        agent.max_wind_speeds = self.max_wind_speeds(agent)
        agent.house_wood_check = agent.genome.house.wood_check(agent.house_wood)
        if ((agent.house_wood_check == "low" and house_module.KILL_LOW_WOOD_HOUSE)
                or (agent.house_wood_check == "high" and house_module.KILL_HIGH_WOOD_HOUSE)):
            return 0.0
        return min(agent.max_wind_speeds.values())

    def max_wind_speeds(self, agent):
        """Return, for each failure mode, the highest wind speed in m/s that the house of the agent resists.

        At the house, the real wind speed is wind_speed * wind_mean, with wind_mean in [0, 1] from the
        map at the spawn. The mass of the house is the mass of its wood.

        The safety factor at a speed v is the safety factor at 1 m/s divided by v^2. Thus the house
        fails when the real wind speed is sqrt(safety factor at 1 m/s), and the answer needs no search.
        A house without wood, or that is not stable, resists no wind (0). A house where wind_mean is 0
        resists all the winds (inf).
        """
        col, row = agent.spawn_pixel
        wind_mean = float(self.maps[3][row, col])
        factors = agent.genome.house.wind_safety_factors(self.wind_direction, 1.0,
                                                          agent.house_wood * MASS_PER_WOOD)
        if wind_mean <= 0.0:
            return {mode: math.inf for mode in factors}
        return {mode: math.sqrt(factor) / wind_mean for mode, factor in factors.items()}

    @staticmethod
    def failure_mode(agent):
        """Return the failure mode whose safety factor goes below 1 first when the wind increases, or
        "none" if the house resists all the winds. Modes that fail at the same wind speed are joined
        with "+", for example all the modes of a house without wood."""
        speeds = agent.max_wind_speeds
        lowest = min(speeds[mode] for mode in FAILURE_MODES)
        if math.isinf(lowest):
            return "none"
        return "+".join(mode for mode in FAILURE_MODES if speeds[mode] == lowest)

    def reproduce(self):
        """Return the next generation: each child comes from 2 agents with the best fitness."""
        count = max(int(np.ceil(len(self.agents) * self.best_fraction)), 1)
        best = [self.agents[k] for k in np.argsort(-self.fitness)[:count]]
        children = []
        for k in range(self.nb_agents):
            self.rng.shuffle(best)
            child = Agent.make_child(best[k % count], best[(k + 1) % count], self.rng)
            child.spawn(self.features, self.inside)
            children.append(child)
        return children

    def save(self):
        """Save the agents and their stats of this generation, and add the generation to the summary."""
        folder = self.output_folder / f"generation_{self.generation:03d}"
        folder.mkdir()
        with open(folder / "agents.pkl", "wb") as file:
            pickle.dump(self.agents, file)
        with open(folder / "forest.pkl", "wb") as file:
            pickle.dump(self.forest, file)
        np.savez_compressed(folder / "trajectory.npz", iterations=self.record_iterations,
                            trajectory=self.trajectory, food=self.foods, wood=self.woods, speed=self.speeds,
                            slope=self.slopes, events=self.events)
        np.savez_compressed(folder / "forest_history.npz", iterations=self.forest_iterations,
                            ids=self.forest.trees["id"], born=self.tree_births, positions=self.forest.positions,
                            species=self.forest.trees["species"],
                            age=self.tree_ages, wood=self.tree_woods, fruits=self.tree_fruits)
        with open(folder / "stats.csv", "w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(STAT_FIELDS)
            for k, (agent, fitness) in enumerate(zip(self.agents, self.fitness)):
                writer.writerow([k, fitness, agent.total_food, agent.house_wood,
                                 agent.genome.house.wood_needed(), agent.house_wood_check, agent.wood,
                                 agent.house_volume, agent.total_score, *agent.spawn_coords,
                                 self.maps[3][agent.spawn_pixel[1], agent.spawn_pixel[0]],
                                 min(agent.max_wind_speeds.values()), self.failure_mode(agent),
                                 *(agent.max_wind_speeds[mode] for mode in FAILURE_MODES),
                                 *agent.action_counts])

        summary = self.output_folder / "generations.csv"
        new_file = not summary.exists()
        with open(summary, "a", newline="") as file:
            writer = csv.writer(file)
            if new_file:
                writer.writerow(("generation", "fitness_mean", "fitness_max", "food_mean", "house_wood_mean",
                                 "standing_trees"))
            writer.writerow([self.generation, self.fitness.mean(), self.fitness.max(),
                             np.mean([a.total_food for a in self.agents]),
                             np.mean([a.house_wood for a in self.agents]), int(self.forest.standing.sum())])

    @staticmethod
    def load_agents(path):
        """Return the agents of an agents.pkl file."""
        with open(path, "rb") as file:
            return pickle.load(file)
