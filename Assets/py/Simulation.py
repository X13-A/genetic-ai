# Evolution of the agents of the island: simulation of each generation, evaluation, reproduction.
import csv
import json
import math
import pickle
import sys
import time
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation
from matplotlib.colors import ListedColormap
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent / "Agent"))  # The agent modules import each other by name.

import Brain  # noqa: E402
from Agent import Agent, MAX_FOOD, WORLD_SIZE_M  # noqa: E402
from Forest import Forest  # noqa: E402
from House import MASS_PER_WOOD  # noqa: E402
from Population import Population  # noqa: E402
from SpawnPreferences import build_features  # noqa: E402
from Terrain import Terrain  # noqa: E402

# Map files in the maps folder, and the value that gives 1 after the normalization (the range in bits)
MAP_FILES = (("island_mask.png", 2.0**8), ("height.png", 2.0 ** 16), ("slope.png", 2.0**8),
             ("wind_mean.png", 2.0**8))
FAILURE_MODES = ("sliding", "uplift", "overturning")
# Collects and drops of the agents during a generation: when, who, what and where.
EVENT_TYPE = np.dtype([("iteration", np.int32), ("agent", np.int32), ("action", np.int8),
                       ("x", np.float32), ("y", np.float32)])
# Marker and color of each event in the animation.
EVENT_STYLES = {Brain.COLLECT_FRUIT: ("o", "orange", "collect fruit"),
                Brain.COLLECT_WOOD: ("^", "saddlebrown", "collect wood"),
                Brain.DROP_WOOD: ("s", "black", "drop wood")}
STAT_FIELDS = (("agent", "fitness", "total_food", "house_wood", "wood", "house_volume", "total_score",
                "spawn_x", "spawn_y", "wind_mean", "max_wind_speed")
               + tuple(f"max_wind_{mode}" for mode in FAILURE_MODES) + Brain.ACTIONS)


class Simulation:
    """Population of agents that live on the island, one generation after the other.

    maps_folder contains the MAP_FILES. data_folder contains trees.csv and species.json. Each run saves
    its generations in a new folder in output_folder: the parameters of the simulation
    (parameters.json), the agents (agents.pkl), their stats (stats.csv), the forest (forest.pkl) at
    the end of each generation, the trajectory and the events of each generation (trajectory.npz), and
    the summary of all the generations (generations.csv).

    With generation_folder, a generation folder of an earlier run, the run continues the evolution of
    that generation: its agents reproduce with their saved fitness, in its forest. The first new
    generation has the next number. The random generator continues from its saved state and seed is
    not used, thus the run gives the same results as a run without a stop.

    One iteration is one second, and one generation is one year: each generation starts at the start
    of the year. The forest stays the same for all the generations: the trees that fall stay down.
    """

    NB_AGENTS = 100
    NUMBER_OF_DAYS = 5              # Days in one generation, thus in one year.
    DAY_DURATION = 86400            # Iterations in one day. The daily food of the agents resets each day.
    BRAIN_CYCLE_DURATION = 60       # The brains of the agents update every BRAIN_CYCLE_DURATION iterations.
    FRUIT_CYCLE_DURATION = 1440     # The fruit trees grow fruits every FRUIT_CYCLE_DURATION iterations.
    WOOD_CYCLE_DURATION = 86400     # The trees grow older and grow wood every WOOD_CYCLE_DURATION iterations.
    RECORD_INTERVAL = 10            # The positions of the agents are recorded every RECORD_INTERVAL iterations.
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
                 generation_folder=None):
        if mode not in ("individual", "global"):
            raise ValueError(f'mode must be "individual" or "global", not {mode!r}.')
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

        self.output_folder = Path(output_folder) / datetime.now().strftime("run_%Y%m%d_%H%M%S")
        self.output_folder.mkdir(parents=True)
        with open(self.output_folder / "parameters.json", "w") as file:
            json.dump(self.parameters, file, indent=4)
        self.trajectory = None
        self.events = None
        if generation_folder is None:
            self.generation = 0
            self.agents = [Agent(self.rng) for _ in range(nb_agents)]
            for agent in self.agents:
                agent.spawn(self.features, self.inside)
            self.fitness = None
        else:
            self.load_generation(generation_folder)

    @classmethod
    def resume(cls, generation_folder, **changes):
        """Return a simulation that continues the run of generation_folder, with the parameters of that
        run. changes replaces some of these parameters, for example mode="individual"."""
        generation_folder = Path(generation_folder)
        with open(generation_folder.parent / "parameters.json") as file:
            parameters = json.load(file)
        parameters.update(changes)
        return cls(**parameters, generation_folder=generation_folder)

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

    def run(self, generations, verbose=False):
        """Simulate, evaluate and save the given number of generations.

        Each generation after the first comes from the reproduction of the last one. At the end, the
        agents, the forest, the trajectory and the fitness are the ones of the last generation.
        """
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
        """Live one generation in the forest. The positions of the agents go in self.trajectory,
        (records, agents, 2) in metres. Their collects and drops go in self.events, see EVENT_TYPE."""
        self.trajectory = np.zeros((self.iterations // self.record_interval + 1, len(self.agents), 2),
                                   dtype=np.float32)
        events = []
        population = Population(self.agents, self.forest, self.terrain) if self.mode == "global" else None
        start = time.time()
        for iteration in range(self.iterations):
            if iteration % self.day_duration == 0:
                for agent in self.agents:
                    agent.new_day()
            if iteration % self.fruit_cycle_duration == 0:
                self.forest.grow_fruits(iteration // self.fruit_cycle_duration,
                                        self.iterations // self.fruit_cycle_duration)
            if iteration % self.wood_cycle_duration == 0:
                self.forest.update(self.iterations / self.wood_cycle_duration)
            if iteration % self.brain_cycle_duration == 0:
                if population is None:
                    for agent in self.agents:
                        agent.update_brain()
                else:
                    population.update_brain()
            if iteration % self.record_interval == 0:
                self.trajectory[iteration // self.record_interval] = self._positions(population)
            if verbose and iteration % max(self.iterations // 10, 1) == 0:
                print(f"Iteration {iteration}/{self.iterations}: {self.forest.standing.sum()} trees, "
                      f"{sum(a.house_wood for a in self.agents):.1f} wood in houses, {time.time() - start:.0f} s")
            if population is None:
                decided = [k for k, agent in enumerate(self.agents) if agent.update(self.forest, self.terrain, self.action_duration)]
            else:
                decided = population.update(self.action_duration)
            for k in decided:
                agent = self.agents[k]
                if agent.action >= Brain.COLLECT_FRUIT:
                    events.append((iteration, k, agent.action, *agent.position))
        self.trajectory[-1] = self._positions(population)
        self.events = np.array(events, dtype=EVENT_TYPE)
        if population is not None:
            population.finish()

    def _positions(self, population):
        if population is None:
            return [agent.position for agent in self.agents]
        return population.positions

    def evaluate(self, agent):
        """Fitness of an agent: the part of the food that it could eat, plus the wood in its house for
        each m³ of house.

        It also puts in agent.max_wind_speeds the resistance of its house, see max_wind_speeds.
        """
        agent.max_wind_speeds = self.max_wind_speeds(agent)
        max_wind_speed = min(agent.max_wind_speeds.values())
        hunger_score = agent.total_food / (MAX_FOOD * self.number_of_days)
        return max_wind_speed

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
        np.savez_compressed(folder / "trajectory.npz", trajectory=self.trajectory, events=self.events)
        with open(folder / "stats.csv", "w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(STAT_FIELDS)
            for k, (agent, fitness) in enumerate(zip(self.agents, self.fitness)):
                writer.writerow([k, fitness, agent.total_food, agent.house_wood, agent.wood,
                                 agent.house_volume, agent.total_score, *agent.spawn_coords,
                                 self.maps[3][agent.spawn_pixel[1], agent.spawn_pixel[0]],
                                 min(agent.max_wind_speeds.values()),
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

    def print_stats(self):
        """Print the wood, the food, the score and the decisions of the agents, by type of action."""
        house_wood = np.array([a.house_wood for a in self.agents])
        food = np.array([a.total_food for a in self.agents])
        scores = np.array([a.total_score for a in self.agents])
        print(f"Wood in houses: mean {house_wood.mean():.1f}, max {house_wood.max():.1f}")
        print(f"Food eaten: mean {food.mean():.1f}, max {food.max():.1f}")
        print(f"Score: mean {scores.mean():.1f}, max {scores.max():.1f}")

        counts = sum(agent.action_counts for agent in self.agents)
        action_types = {
            "Move to a tree": counts[:Brain.NEAREST_TREES_OBSERVED].sum(),
            "Move to the house": counts[Brain.MOVE_TO_SPAWN],
            "Collect wood": counts[Brain.COLLECT_WOOD],
            "Collect fruit": counts[Brain.COLLECT_FRUIT],
            "Drop wood": counts[Brain.DROP_WOOD],
        }
        print("Actions:")
        for name, count in action_types.items():
            print(f"  {name:<18} {count:>9}  ({count / max(counts.sum(), 1):.1%})")

    def plot_maps(self):
        """The four maps of the island."""
        fig, axes = plt.subplots(2, 2, figsize=(12, 12))
        for (name, _), values, axis in zip(MAP_FILES, self.maps, axes.flat):
            axis.imshow(values, cmap="terrain")
            axis.set_title(name)
            axis.axis("off")
        plt.tight_layout()
        plt.show()

    def plot_trajectories(self, zoom=None, margin=200.0):
        """Map of the island with the trees, the trajectory of each agent and its house.

        The size of a house shows the wood in it. zoom is an agent index: the view shows only the
        trajectory of that agent.
        """
        fig, ax = plt.subplots(figsize=(12, 12))
        self._draw_island(ax)
        shown = range(len(self.agents)) if zoom is None else [zoom]
        colors = plt.cm.tab20(np.arange(len(self.agents)) % 20)
        for k in shown:
            ax.plot(self.trajectory[:, k, 0], self.trajectory[:, k, 1], lw=0.8, color=colors[k])
        self._draw_houses(ax, shown, colors)
        self._frame(ax, shown, margin)
        title = "All agents" if zoom is None else f"Agent {zoom}: {self.agents[zoom].house_wood:.1f} wood in its house"
        ax.set_title(title)
        ax.legend(loc="lower right")
        plt.show()

    def animate(self, agents=None, step=600, trail=3600, path=None, fps=20, margin=200.0):
        """Return an animation of the walks, the collects and the drops of some agents during the year.

        agents is a list of agent indices, all the agents if None. One frame is step seconds, a multiple
        of the record interval. Each agent shows its path and its events of the last trail seconds.
        path is a .gif or .mp4 file to write (.mp4 needs ffmpeg). In a notebook, show the animation with
        IPython.display.HTML(animation.to_jshtml()).
        """
        if self.trajectory is None or self.events is None:
            raise ValueError("No trajectory: simulate a generation, or load one that has a trajectory.npz.")
        if step % self.record_interval:
            raise ValueError(f"step must be a multiple of the record interval, {self.record_interval}.")
        shown = list(range(len(self.agents))) if agents is None else list(agents)
        events = self.events[np.isin(self.events["agent"], shown)]  # In the order of the iterations.
        records_per_trail = trail // self.record_interval

        fig, ax = plt.subplots(figsize=(10, 10))
        self._draw_island(ax)
        colors = plt.cm.tab20(np.arange(len(self.agents)) % 20)
        self._draw_houses(ax, shown, colors)
        paths = [ax.plot([], [], lw=1.0, color=colors[k])[0] for k in shown]
        dots = ax.scatter(*self.trajectory[0, shown].T, s=30, c=colors[shown], edgecolors="black", zorder=4)
        marks = {action: ax.scatter([], [], s=50, marker=marker, c=color, edgecolors="white", zorder=5, label=name)
                 for action, (marker, color, name) in EVENT_STYLES.items()}
        self._frame(ax, shown, margin)
        ax.legend(loc="lower right")

        def draw(frame):
            time = frame * step
            record = time // self.record_interval
            first = max(record - records_per_trail, 0)
            for line, k in zip(paths, shown):
                line.set_data(self.trajectory[first:record + 1, k, 0], self.trajectory[first:record + 1, k, 1])
            dots.set_offsets(self.trajectory[record, shown])
            done = events[:np.searchsorted(events["iteration"], time, side="right")]
            recent = done[done["iteration"] > time - trail]
            for action, mark in marks.items():
                chosen = recent[recent["action"] == action]
                mark.set_offsets(np.column_stack([chosen["x"], chosen["y"]]))
            day, seconds = divmod(time, self.day_duration)
            counts = ", ".join(f"{(done['action'] == action).sum()} {name}"
                               for action, (_, _, name) in EVENT_STYLES.items())
            ax.set_title(f"Day {day + 1}, {seconds // 3600:02d}:{seconds // 60 % 60:02d}   ({counts})")
            return [*paths, dots, *marks.values()]

        animation = FuncAnimation(fig, draw, frames=self.iterations // step + 1, interval=1000 / fps)
        if path is not None:
            animation.save(path, writer="pillow" if Path(path).suffix == ".gif" else "ffmpeg", fps=fps)
        plt.close(fig)
        return animation

    def _draw_island(self, ax):
        """The island and the trees, standing and fallen, in metres."""
        island_mask, height = self.maps[0], self.maps[1]
        ax.set_facecolor("lightsteelblue")
        land_colors = ListedColormap(plt.cm.terrain(np.linspace(0.25, 1.0, 256)))  # No blue on land.
        ax.imshow(np.where(island_mask > 0.5, height, np.nan), cmap=land_colors,
                  extent=(0, WORLD_SIZE_M, 0, WORLD_SIZE_M))
        forest = self.forest
        ax.scatter(*forest.positions[forest.standing].T, s=1, c="darkgreen", alpha=0.3, label="tree")
        ax.scatter(*forest.positions[~forest.standing].T, s=12, c="red", marker="x", label="fallen tree")

    def _draw_houses(self, ax, shown, colors):
        """The house of each shown agent. Its size shows the wood in it."""
        for k in shown:
            ax.scatter(*self.agents[k].spawn_coords, s=40 + 20 * self.agents[k].house_wood, color=colors[k],
                       marker="s", edgecolors="black", zorder=3)
        ax.scatter([], [], s=40, c="white", marker="s", edgecolors="black", label="house (size = wood)")

    def _frame(self, ax, shown, margin):
        """A square view around the trajectories of the shown agents."""
        points = self.trajectory[:, list(shown)].reshape(-1, 2)
        low, high = points.min(axis=0) - margin, points.max(axis=0) + margin
        half = 0.5 * (high - low).max()
        center = 0.5 * (low + high)
        ax.set(xlim=(center[0] - half, center[0] + half), ylim=(center[1] - half, center[1] + half),
               xlabel="x (m)", ylabel="y (m)", aspect="equal")

    def plot_agent(self, index):
        """Trajectory and house of an agent. wind is as in House.plot."""
        agent = self.agents[index]
        print(f"Agent {index}: {agent.wood:.1f} wood in its inventory, {agent.house_wood:.1f} wood in its house, "
              f"{agent.total_food:.1f} food eaten, house volume {agent.house_volume:.1f} m³")
        self.plot_trajectories(zoom=index)
        agent.genome.house.plot(wind=(self.wind_direction, max(agent.max_wind_speeds.values())), mass=MASS_PER_WOOD * agent.house_wood)
