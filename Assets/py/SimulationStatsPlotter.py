# Stats and plots of a generation of a simulation: agents, trajectories, events, houses and forest.
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation
from matplotlib.colors import ListedColormap

sys.path.insert(0, str(Path(__file__).parent / "Agent"))  # The agent modules import each other by name.

import Brain  # noqa: E402
from Agent import WORLD_SIZE_M  # noqa: E402
from House import MASS_PER_WOOD  # noqa: E402
from Simulation import MAP_FILES, Simulation  # noqa: E402

# Marker and color of each event in the animation.
EVENT_STYLES = {Brain.COLLECT_FRUIT: ("o", "orange", "collect fruit"),
                Brain.COLLECT_WOOD: ("^", "saddlebrown", "collect wood"),
                Brain.DROP_WOOD: ("s", "black", "drop wood")}


class SimulationStatsPlotter:
    """Stats and plots of the last generation of a simulation. The stats are always the stats of one
    generation.

    The plotter reads the maps, the forest, the agents and the history of the simulation when it
    calls a method, thus it shows the current generation. For a saved generation, use
    Simulation.load(generation_folder).
    """

    def __init__(self, simulation):
        self.simulation = simulation

    def print_stats(self):
        """Print the wood, the food, the score and the decisions of the agents, by type of action."""
        agents = self.simulation.agents
        house_wood = np.array([a.house_wood for a in agents])
        food = np.array([a.total_food for a in agents])
        scores = np.array([a.total_score for a in agents])
        print(f"Wood in houses: mean {house_wood.mean():.1f}, max {house_wood.max():.1f}")
        print(f"Food eaten: mean {food.mean():.1f}, max {food.max():.1f}")
        print(f"Score: mean {scores.mean():.1f}, max {scores.max():.1f}")

        counts = sum(agent.action_counts for agent in agents)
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
        for (name, _), values, axis in zip(MAP_FILES, self.simulation.maps, axes.flat):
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
        agents, trajectory = self.simulation.agents, self.simulation.trajectory
        fig, ax = plt.subplots(figsize=(12, 12))
        self._draw_island(ax)
        shown = range(len(agents)) if zoom is None else [zoom]
        colors = plt.cm.tab20(np.arange(len(agents)) % 20)
        for k in shown:
            ax.plot(trajectory[:, k, 0], trajectory[:, k, 1], lw=0.8, color=colors[k])
        self._draw_houses(ax, shown, colors)
        self._frame(ax, shown, margin)
        title = "All agents" if zoom is None else f"Agent {zoom}: {agents[zoom].house_wood:.1f} wood in its house"
        ax.set_title(title)
        ax.legend(loc="lower right")
        plt.show()

    def plot_agent(self, index):
        """Trajectory and house of an agent, with the wind that its house resists."""
        sim = self.simulation
        agent = sim.agents[index]
        print(f"Agent {index}: {agent.wood:.1f} wood in its inventory, {agent.house_wood:.1f} wood in its house, "
              f"{agent.total_food:.1f} food eaten, house volume {agent.house_volume:.1f} m³")
        self.plot_trajectories(zoom=index)
        agent.genome.house.plot(wind=(sim.wind_direction, max(agent.max_wind_speeds.values())),
                                mass=MASS_PER_WOOD * agent.house_wood)

    def animate(self, agents=None, step=600, trail=3600, path=None, fps=20, margin=200.0):
        """Return an animation of the walks, the collects and the drops of some agents during the year.

        agents is a list of agent indices, all the agents if None. One frame is step seconds, a multiple
        of the record interval. Each agent shows its path and its events of the last trail seconds.
        path is a .gif or .mp4 file to write (.mp4 needs ffmpeg). In a notebook, show the animation with
        IPython.display.HTML(animation.to_jshtml()).
        """
        sim = self.simulation
        trajectory, record_interval = sim.trajectory, sim.record_interval
        if trajectory is None or sim.events is None:
            raise ValueError("No trajectory: simulate a generation, or load one that has a trajectory.npz.")
        if step % record_interval:
            raise ValueError(f"step must be a multiple of the record interval, {record_interval}.")
        shown = list(range(len(sim.agents))) if agents is None else list(agents)
        events = sim.events[np.isin(sim.events["agent"], shown)]  # In the order of the iterations.
        records_per_trail = trail // record_interval

        fig, ax = plt.subplots(figsize=(10, 10))
        self._draw_island(ax)
        colors = plt.cm.tab20(np.arange(len(sim.agents)) % 20)
        self._draw_houses(ax, shown, colors)
        paths = [ax.plot([], [], lw=1.0, color=colors[k])[0] for k in shown]
        dots = ax.scatter(*trajectory[0, shown].T, s=30, c=colors[shown], edgecolors="black", zorder=4)
        marks = {action: ax.scatter([], [], s=50, marker=marker, c=color, edgecolors="white", zorder=5, label=name)
                 for action, (marker, color, name) in EVENT_STYLES.items()}
        self._frame(ax, shown, margin)
        ax.legend(loc="lower right")

        def draw(frame):
            time = frame * step
            record = time // record_interval
            first = max(record - records_per_trail, 0)
            for line, k in zip(paths, shown):
                line.set_data(trajectory[first:record + 1, k, 0], trajectory[first:record + 1, k, 1])
            dots.set_offsets(trajectory[record, shown])
            done = events[:np.searchsorted(events["iteration"], time, side="right")]
            recent = done[done["iteration"] > time - trail]
            for action, mark in marks.items():
                chosen = recent[recent["action"] == action]
                mark.set_offsets(np.column_stack([chosen["x"], chosen["y"]]))
            day, seconds = divmod(time, sim.day_duration)
            counts = ", ".join(f"{(done['action'] == action).sum()} {name}"
                               for action, (_, _, name) in EVENT_STYLES.items())
            ax.set_title(f"Day {day + 1}, {seconds // 3600:02d}:{seconds // 60 % 60:02d}   ({counts})")
            return [*paths, dots, *marks.values()]

        animation = FuncAnimation(fig, draw, frames=sim.iterations // step + 1, interval=1000 / fps)
        if path is not None:
            animation.save(path, writer="pillow" if Path(path).suffix == ".gif" else "ffmpeg", fps=fps)
        plt.close(fig)
        return animation

    def _draw_island(self, ax):
        """The island and the trees, standing and fallen, in metres."""
        island_mask, height = self.simulation.maps[0], self.simulation.maps[1]
        ax.set_facecolor("lightsteelblue")
        land_colors = ListedColormap(plt.cm.terrain(np.linspace(0.25, 1.0, 256)))  # No blue on land.
        ax.imshow(np.where(island_mask > 0.5, height, np.nan), cmap=land_colors,
                  extent=(0, WORLD_SIZE_M, 0, WORLD_SIZE_M))
        forest = self.simulation.forest
        ax.scatter(*forest.positions[forest.standing].T, s=1, c="darkgreen", alpha=0.3, label="tree")
        ax.scatter(*forest.positions[~forest.standing].T, s=12, c="red", marker="x", label="fallen tree")

    def _draw_houses(self, ax, shown, colors):
        """The house of each shown agent. Its size shows the wood in it."""
        agents = self.simulation.agents
        for k in shown:
            ax.scatter(*agents[k].spawn_coords, s=40 + 2 * agents[k].house_wood, color=colors[k],
                       marker="s", edgecolors="black", zorder=3)
        ax.scatter([], [], s=40, c="white", marker="s", edgecolors="black", label="house (size = wood)")

    def _frame(self, ax, shown, margin):
        """A square view around the trajectories of the shown agents."""
        points = self.simulation.trajectory[:, list(shown)].reshape(-1, 2)
        low, high = points.min(axis=0) - margin, points.max(axis=0) + margin
        half = 0.5 * (high - low).max()
        center = 0.5 * (low + high)
        ax.set(xlim=(center[0] - half, center[0] + half), ylim=(center[1] - half, center[1] + half),
               xlabel="x (m)", ylabel="y (m)", aspect="equal")

    # Stats of one generation. Each stat has a method that computes it and a method that plots it.

    def standing_trees(self):
        """Return the iterations of the forest records, and {species name: number of standing trees at
        each record}.

        A record is before the actions of the agents at its iteration: a tree cut at that iteration is
        still standing in it.
        """
        sim = self.simulation
        self._check_forest_history()
        forest, iterations = sim.forest, sim.forest_iterations
        cut_at = np.full(len(forest.trees), np.inf)
        cuts = self._events(Brain.COLLECT_WOOD)
        cut_at[cuts["tree"]] = cuts["iteration"]
        alive = forest.standing | np.isfinite(cut_at)  # Standing at the start of the generation or at birth.
        species, names = forest.trees["species"], self._species_names()
        counts = {name: np.zeros(len(iterations), dtype=int) for name in names.values()}
        for record, iteration in enumerate(iterations):
            standing = alive & (sim.tree_births <= iteration) & ~(cut_at < iteration)
            per_species = np.bincount(species[standing], minlength=species.max() + 1)
            for species_id, name in names.items():
                counts[name][record] = per_species[species_id]
        return iterations, counts

    def plot_standing_trees(self):
        iterations, counts = self.standing_trees()
        fig, ax = plt.subplots(figsize=(10, 5))
        for name, values in counts.items():
            ax.plot(self._days(iterations), values, label=name)
        ax.set(xlabel="day", ylabel="standing trees", title=self._title("Standing trees by species"))
        ax.legend()
        plt.show()

    def max_wind_speeds(self):
        """Return the highest wind speed in m/s that the house of each agent resists, and the failure mode
        of each house (see Simulation.failure_mode)."""
        agents = self.simulation.agents
        speeds = np.array([min(agent.max_wind_speeds.values()) for agent in agents])
        return speeds, [Simulation.failure_mode(agent) for agent in agents]

    def plot_max_wind_speeds(self, bins=30):
        """Histogram of the highest wind speeds, stacked by failure mode. The houses that resist all the
        winds (inf) are not in the histogram."""
        speeds, modes = self.max_wind_speeds()
        finite = np.isfinite(speeds)
        names = sorted(set(np.array(modes)[finite]))
        values = [speeds[finite & (np.array(modes) == name)] for name in names]
        fig, ax = plt.subplots(figsize=(10, 5))
        ax.hist(values, bins=bins, stacked=True, label=names)
        title = "Highest wind speed of the houses"
        if not finite.all():
            title += f" ({(~finite).sum()} houses resist all the winds)"
        ax.set(xlabel="wind speed (m/s)", ylabel="agents", title=self._title(title))
        ax.legend(title="failure mode")
        plt.show()

    def food_reserve(self):
        """Return the iterations of the agent records, and the mean, the lowest and the highest food of
        the agents at each record."""
        foods = self.simulation.foods
        return self.simulation.record_iterations, foods.mean(axis=1), foods.min(axis=1), foods.max(axis=1)

    def plot_food_reserve(self):
        iterations, mean, low, high = self.food_reserve()
        days = self._days(iterations)
        fig, ax = plt.subplots(figsize=(10, 5))
        ax.fill_between(days, low, high, alpha=0.3, label="lowest to highest")
        ax.plot(days, mean, label="mean")
        ax.set(xlabel="day", ylabel="food", ylim=(0, None), title=self._title("Food reserve of the agents"))
        ax.legend()
        plt.show()

    def house_completion(self):
        """Return house_wood / house_wood_needed for each agent: 1 is a house with its full mass."""
        agents = self.simulation.agents
        return np.array([agent.house_wood / agent.genome.house.wood_needed() for agent in agents])

    def plot_house_completion(self, bins=30):
        self._histogram(self.house_completion(), bins, "house wood / wood needed",
                        "Wood in the house, divided by the wood that the house needs")

    def fruits(self):
        """Return the iterations of the forest records and the whole fruits on the trees at each record,
        then the iterations of the fruit collects and the fruits eaten since the start of the generation
        at each collect."""
        sim = self.simulation
        self._check_forest_history()
        on_trees = np.nansum(np.floor(sim.tree_fruits), axis=1)
        collects = self._events(Brain.COLLECT_FRUIT)
        return sim.forest_iterations, on_trees, collects["iteration"], np.cumsum(self._fruit_counts(collects))

    def plot_fruits(self):
        iterations, on_trees, eaten_iterations, eaten = self.fruits()
        fig, ax = plt.subplots(figsize=(10, 5))
        ax.plot(self._days(iterations), on_trees, color="tab:green", label="fruits on the trees")
        ax.set(xlabel="day", ylabel="whole fruits on the trees", title=self._title("Fruits"))
        ax.tick_params(axis="y", labelcolor="tab:green")
        right = ax.twinx()
        right.step(self._days(np.concatenate([[0], eaten_iterations, [self.simulation.iterations]])),
                   np.concatenate([[0], eaten, eaten[-1:] if len(eaten) else [0]]), where="post",
                   color="tab:orange", label="fruits eaten since the start")
        right.set_ylabel("fruits eaten since the start")
        right.tick_params(axis="y", labelcolor="tab:orange")
        fig.legend(loc="upper left", bbox_to_anchor=(0.1, 0.88))
        plt.show()

    def cut_tree_ages(self):
        """Return the age in years of each tree cut in this generation, when it was cut. The age of a tree
        does not change after its cut, thus it is its age in the forest at the end."""
        return self.simulation.forest.trees["age"][self._events(Brain.COLLECT_WOOD)["tree"]]

    def plot_cut_tree_ages(self, bins=30):
        self._histogram(self.cut_tree_ages(), bins, "age (years)", "Age of the trees when they are cut")

    def cut_tree_woods(self):
        """Return the wood of each tree cut in this generation, just before its cut: the wood of the last
        forest record before the cut. The agent gets wood * wood_quality.

        The value is exact when the wood cycle is a multiple of the fruit cycle, as with the default
        parameters: the wood changes only at the wood cycles.
        """
        sim = self.simulation
        self._check_forest_history()
        cuts = self._events(Brain.COLLECT_WOOD)
        records = np.searchsorted(sim.forest_iterations, cuts["iteration"], side="right") - 1
        return sim.tree_woods[records, cuts["tree"]]

    def plot_cut_tree_woods(self, bins=30):
        self._histogram(self.cut_tree_woods(), bins, "wood of the tree",
                        "Wood of the trees when they are cut")

    def walked_distances(self):
        """Return the distance in metres that each agent walked: the length of its recorded trajectory.
        A change of direction between two records makes the value a little smaller than the real one."""
        steps = np.diff(self.simulation.trajectory.astype(float), axis=0)
        return np.hypot(steps[..., 0], steps[..., 1]).sum(axis=0)

    def plot_walked_distances(self, bins=30):
        self._histogram(self.walked_distances() / 1000.0, bins, "distance (km)",
                        "Distance walked by the agents")

    def fruits_eaten(self):
        """Return the number of fruits that each agent collected."""
        collects = self._events(Brain.COLLECT_FRUIT)
        return np.bincount(collects["agent"], weights=self._fruit_counts(collects),
                           minlength=len(self.simulation.agents))

    def plot_fruits_eaten(self, bins=30):
        self._histogram(self.fruits_eaten(), bins, "fruits", "Fruits eaten by the agents")

    def trees_cut(self):
        """Return the number of trees that each agent cut."""
        return np.bincount(self._events(Brain.COLLECT_WOOD)["agent"], minlength=len(self.simulation.agents))

    def plot_trees_cut(self):
        counts = self.trees_cut()
        self._histogram(counts, np.arange(counts.max() + 2) - 0.5, "trees", "Trees cut by the agents")

    def plot_all_stats(self):
        """All the plots of the stats of the generation."""
        for plot in (self.plot_standing_trees, self.plot_max_wind_speeds, self.plot_food_reserve,
                     self.plot_house_completion, self.plot_fruits, self.plot_cut_tree_ages,
                     self.plot_cut_tree_woods, self.plot_walked_distances, self.plot_fruits_eaten,
                     self.plot_trees_cut):
            plot()

    def _events(self, action):
        events = self.simulation.events
        return events[events["action"] == action]

    def _fruit_counts(self, collects):
        """Number of fruits of each fruit collect. The amount of a collect is the food of its fruits, and
        the last fruit can give less food than food_per_fruit."""
        food_per_fruit = self.simulation.forest.trees["food_per_fruit"][collects["tree"]]
        return np.maximum(np.ceil(collects["amount"] / food_per_fruit - 1e-4), 1.0)  # Tolerance for float32.

    def _species_names(self):
        trees = self.simulation.forest.trees
        species, first = np.unique(trees["species"], return_index=True)
        return {int(s): str(trees["species_name"][i]) for s, i in zip(species, first)}

    def _check_forest_history(self):
        if self.simulation.tree_births is None:
            raise ValueError("No forest history with births: simulate a generation, or load a generation of "
                             "this version.")

    def _days(self, iterations):
        return np.asarray(iterations) / self.simulation.day_duration

    def _title(self, text):
        return f"{text}, generation {self.simulation.generation}"

    def _histogram(self, values, bins, xlabel, title):
        fig, ax = plt.subplots(figsize=(10, 5))
        ax.hist(values, bins=bins)
        ax.set(xlabel=xlabel, ylabel="count", title=self._title(title))
        plt.show()
