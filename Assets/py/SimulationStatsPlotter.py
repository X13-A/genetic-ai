# Stats and plots of the generations of a simulation: agents, trajectories, events, houses and forest.
import html
import math
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation
from matplotlib.colors import ListedColormap, to_hex

sys.path.insert(0, str(Path(__file__).parent / "Agent"))  # The agent modules import each other by name.

import Brain  # noqa: E402
from Agent import WORLD_SIZE_M  # noqa: E402
from Simulation import MAP_FILES, Simulation  # noqa: E402

# Marker and color of each event in the animation.
EVENT_STYLES = {Brain.COLLECT_FRUIT: ("o", "orange", "collect fruit"),
                Brain.COLLECT_WOOD: ("^", "saddlebrown", "collect wood"),
                Brain.DROP_WOOD: ("s", "black", "drop wood")}


class SimulationStatsPlotter:
    """Stats and plots of one generation, or plots that compare the stats of some generations. A stat
    is always the stat of one generation.

    With a Simulation, the plotter reads the maps, the forest, the agents and the history of the
    simulation when it calls a method, thus it shows the current generation. For a saved generation,
    use Simulation.load(generation_folder).

    With a dict {name: Simulation or generation folder}, the plotter compares these generations. It
    loads each folder, keeps only its GenerationStats, and releases the simulation. Thus only the plots
    of the stats are available, not the maps, the trajectories and the animation.
    """

    def __init__(self, simulation):
        if isinstance(simulation, dict):
            self._simulation = None
            self.generations = {
                name: GenerationStats(Simulation.load(value) if isinstance(value, (str, Path)) else value)
                for name, value in simulation.items()}
        else:
            self._simulation = simulation
            self.generations = None

    @property
    def simulation(self):
        if self._simulation is None:
            raise ValueError("This plotter compares generations: it has only the plots of the stats.")
        return self._simulation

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
        trajectory of that agent, and the trees that it cut (see _draw_island).
        """
        agents, trajectory = self.simulation.agents, self.simulation.trajectory
        fig, ax = plt.subplots(figsize=(12, 12))
        self._draw_island(ax, agent=zoom)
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
        """Trajectory and house of an agent. The house is in the wind where it fails: max_wind_speed times
        the wind_mean of the map at the house. Thus the lowest safety factor is 1. A house that resists
        no wind or all the winds is shown without wind."""
        sim = self.simulation
        agent = sim.agents[index]
        print(f"Agent {index}: {agent.wood:.1f} wood in its inventory, {agent.house_wood:.1f} wood in its house, "
              f"{agent.total_food:.1f} food eaten, house volume {agent.house_volume:.1f} m³")
        self.plot_trajectories(zoom=index)
        col, row = agent.spawn_pixel
        speed = min(agent.max_wind_speeds.values()) * float(sim.maps[3][row, col])
        wind = (sim.wind_direction, speed) if 0.0 < speed < math.inf else None
        agent.genome.house.plot(wind=wind, wood=agent.house_wood)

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

    def _draw_island(self, ax, agent=None):
        """The island and the trees, standing and fallen, in metres. With an agent index, the view shows
        the trees that the agent cut (brown triangles) or collected fruits from (orange circles) in this
        generation. The trees of the other agents are transparent. The trees that fell in an earlier
        generation are not shown."""
        self._draw_terrain(ax, self.simulation.maps[0], self.simulation.maps[1])
        forest = self.simulation.forest
        ax.scatter(*forest.positions[forest.standing].T, s=1, c="darkgreen", alpha=0.3, label="tree")
        if agent is None:
            ax.scatter(*forest.positions[~forest.standing].T, s=12, c="red", marker="x", label="fallen tree")
            return
        for action, marker, color, verb in ((Brain.COLLECT_FRUIT, "o", "orange", "fruits collected"),
                                            (Brain.COLLECT_WOOD, "^", "saddlebrown", "cut")):
            events = self._events(action)
            mine = np.unique(events["tree"][events["agent"] == agent])
            others = np.setdiff1d(events["tree"][events["agent"] != agent], mine)
            ax.scatter(*forest.positions[others].T, s=25, c=color, marker=marker, alpha=0.3,
                       label=f"{verb} by the other agents")
            ax.scatter(*forest.positions[mine].T, s=40, c=color, marker=marker, edgecolors="black",
                       linewidths=0.5, zorder=4, label=f"{verb} by agent {agent}")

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

    # Stats of the generation of a plotter made with a Simulation. GenerationStats keeps their results.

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

    def max_wind_speeds(self):
        """Return the highest wind speed in m/s that the house of each agent resists, and the failure mode
        of each house (see Simulation.failure_mode)."""
        agents = self.simulation.agents
        speeds = np.array([min(agent.max_wind_speeds.values()) for agent in agents])
        return speeds, [Simulation.failure_mode(agent) for agent in agents]

    def food_reserve(self):
        """Return the iterations of the agent records, and the mean, the lowest and the highest food of
        the agents at each record."""
        foods = self.simulation.foods
        return self.simulation.record_iterations, foods.mean(axis=1), foods.min(axis=1), foods.max(axis=1)

    def house_completion(self):
        """Return house_wood / house_wood_needed for each agent: 1 is a house with its full mass."""
        agents = self.simulation.agents
        return np.array([agent.house_wood / agent.genome.house.wood_needed() for agent in agents])

    def fruits(self):
        """Return the iterations of the forest records and the whole fruits on the trees at each record,
        then the iterations of the fruit collects and the fruits eaten since the start of the generation
        at each collect."""
        sim = self.simulation
        self._check_forest_history()
        on_trees = np.nansum(np.floor(sim.tree_fruits), axis=1)
        collects = self._events(Brain.COLLECT_FRUIT)
        return sim.forest_iterations, on_trees, collects["iteration"], np.cumsum(self._fruit_counts(collects))

    def cut_tree_ages(self):
        """Return the age in years of each tree cut in this generation, when it was cut. The age of a tree
        does not change after its cut, thus it is its age in the forest at the end."""
        return self.simulation.forest.trees["age"][self._events(Brain.COLLECT_WOOD)["tree"]]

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

    def walked_distances(self):
        """Return the distance in metres that each agent walked: the length of its recorded trajectory.
        A change of direction between two records makes the value a little smaller than the real one."""
        steps = np.diff(self.simulation.trajectory.astype(float), axis=0)
        return np.hypot(steps[..., 0], steps[..., 1]).sum(axis=0)

    def fruits_eaten(self):
        """Return the number of fruits that each agent collected."""
        collects = self._events(Brain.COLLECT_FRUIT)
        return np.bincount(collects["agent"], weights=self._fruit_counts(collects),
                           minlength=len(self.simulation.agents))

    def trees_cut(self):
        """Return the number of trees that each agent cut."""
        return np.bincount(self._events(Brain.COLLECT_WOOD)["agent"], minlength=len(self.simulation.agents))

    # Plots of the stats. With more than one generation, checkboxes on the side of each plot select the
    # generations to show. names gives the generations shown at the start (default: all). The plots of
    # distributions have two kinds: "histogram", or "box" (one box plot with the mean for each
    # generation). kind gives the kind at the start, and buttons on the side change it.

    def plot_standing_trees(self, names=None):
        """Standing trees by species. With more than one generation shown, one plot for each species."""
        def draw(stats, colors):
            if len(stats) == 1:
                (name, generation), = stats.items()
                iterations, counts = generation.standing_trees
                fig, ax = plt.subplots(figsize=(10, 5))
                for species, values in counts.items():
                    ax.plot(generation.days(iterations), values, label=species)
                ax.set(xlabel="day", ylabel="standing trees", title=f"Standing trees by species, {name}")
                self._legend(ax)
                return
            species_names = list(dict.fromkeys(s for g in stats.values() for s in g.standing_trees[1]))
            fig, axes = self._grid(len(species_names))
            for ax, species in zip(axes, species_names):
                for name, generation in stats.items():
                    iterations, counts = generation.standing_trees
                    if species in counts:
                        ax.plot(generation.days(iterations), counts[species], color=colors[name], label=name)
                ax.set(xlabel="day", ylabel="standing trees", title=species)
            fig.suptitle("Standing trees by species")
            self._figure_legend(fig, axes[0])
        self._show(draw, names)

    def plot_max_wind_speeds(self, bins=30, names=None, kind="histogram"):
        """Histogram of the highest wind speeds. With one generation, the bars are stacked by failure
        mode. With more, one plot for each failure mode. The box kind shows all the failure modes
        together. The houses that resist all the winds (inf) are not in the plots."""
        def draw(stats, colors, kind):
            if kind == "box":
                speeds = {name: g.max_wind_speeds[0] for name, g in stats.items()}
                values = {name: s[np.isfinite(s)] for name, s in speeds.items()}
                self._box_plot(values, colors, "wind speed (m/s)", "Highest wind speed of the houses")
                return
            if len(stats) == 1:
                (name, generation), = stats.items()
                speeds, modes = generation.max_wind_speeds
                finite = np.isfinite(speeds)
                mode_names = sorted(set(modes[finite]))
                fig, ax = plt.subplots(figsize=(10, 5))
                ax.hist([speeds[finite & (modes == mode)] for mode in mode_names], bins=bins, stacked=True,
                        label=mode_names)
                title = f"Highest wind speed of the houses, {name}"
                if not finite.all():
                    title += f" ({(~finite).sum()} houses resist all the winds)"
                ax.set(xlabel="wind speed (m/s)", ylabel="agents", title=title)
                self._legend(ax, title="failure mode")
                return
            speeds = np.concatenate([g.max_wind_speeds[0] for g in stats.values()])
            edges = np.histogram_bin_edges(speeds[np.isfinite(speeds)], bins)
            mode_names = sorted(set(np.concatenate([g.max_wind_speeds[1][np.isfinite(g.max_wind_speeds[0])]
                                                    for g in stats.values()])))
            fig, axes = self._grid(len(mode_names))
            for ax, mode in zip(axes, mode_names):
                for name, generation in stats.items():
                    speeds, modes = generation.max_wind_speeds
                    resist = np.isinf(speeds).sum()
                    label = f"{name} ({resist} resist all)" if resist else name
                    ax.hist(speeds[np.isfinite(speeds) & (modes == mode)], bins=edges, histtype="step",
                            linewidth=1.5, color=colors[name], label=label,
                            weights=np.full((np.isfinite(speeds) & (modes == mode)).sum(), 1 / len(speeds)))
                ax.set(xlabel="wind speed (m/s)", ylabel="fraction of the agents", title=mode)
            fig.suptitle("Highest wind speed of the houses, by failure mode")
            self._figure_legend(fig, axes[0])
        self._show(draw, names, kind)

    def plot_food_reserve(self, names=None):
        """Mean food of the agents (line), and the lowest to the highest food (band)."""
        def draw(stats, colors):
            fig, ax = plt.subplots(figsize=(10, 5))
            for name, generation in stats.items():
                iterations, mean, low, high = generation.food_reserve
                days = generation.days(iterations)
                ax.fill_between(days, low, high, color=colors[name], alpha=0.15, linewidth=0)
                ax.plot(days, mean, color=colors[name], label=name)
            ax.set(xlabel="day", ylabel="food", ylim=(0, None),
                   title="Food reserve of the agents: mean (line), lowest to highest (band)")
            self._legend(ax)
        self._show(draw, names)

    def plot_house_completion(self, bins=30, names=None, kind="histogram"):
        self._plot_distribution("house_completion", bins, "house wood / wood needed",
                                "Wood in the house, divided by the wood that the house needs", names, kind)

    def plot_fruits(self, names=None):
        """Whole fruits on the trees (solid, left axis) and fruits eaten since the start of the generation
        (dashed, right axis)."""
        def draw(stats, colors):
            fig, ax = plt.subplots(figsize=(10, 5))
            right = ax.twinx()
            for name, generation in stats.items():
                iterations, on_trees, eaten_iterations, eaten = generation.fruits
                ax.plot(generation.days(iterations), on_trees, color=colors[name], label=name)
                right.step(generation.days(np.concatenate([[0], eaten_iterations, [generation.iterations]])),
                           np.concatenate([[0], eaten, eaten[-1:] if len(eaten) else [0]]), where="post",
                           color=colors[name], linestyle="--")
            ax.set(xlabel="day", ylabel="whole fruits on the trees (solid)", title="Fruits")
            right.set_ylabel("fruits eaten since the start (dashed)")
            self._legend(ax, offset=1.1)
        self._show(draw, names)

    def plot_cut_tree_ages(self, bins=30, names=None, kind="histogram"):
        self._plot_distribution("cut_tree_ages", bins, "age (years)", "Age of the trees when they are cut",
                                names, kind)

    def plot_cut_tree_woods(self, bins=30, names=None, kind="histogram"):
        self._plot_distribution("cut_tree_woods", bins, "wood of the tree",
                                "Wood of the trees when they are cut", names, kind)

    def plot_walked_distances(self, bins=30, names=None, kind="histogram"):
        self._plot_distribution("walked_distances", bins, "distance (km)", "Distance walked by the agents",
                                names, kind, scale=1 / 1000)

    def plot_fruits_eaten(self, bins=30, names=None, kind="histogram"):
        self._plot_distribution("fruits_eaten", bins, "fruits", "Fruits eaten by the agents", names, kind)

    def plot_trees_cut(self, names=None, kind="histogram"):
        self._plot_distribution("trees_cut", None, "trees", "Trees cut by the agents", names, kind)

    def plot_houses_map(self, names=None):
        """Map of the houses of each generation. The size of a house shows the wood in it."""
        def draw(stats, colors):
            fig, axes = self._grid(len(stats), size=6.0)
            for ax, (name, generation) in zip(axes, stats.items()):
                self._draw_terrain(ax, generation.island_mask, generation.height)
                ax.scatter(*generation.house_positions.T, s=10 + generation.house_woods, color=colors[name],
                           marker="s", edgecolors="black", linewidths=0.5)
                self._island_view(ax, generation.island_mask)
                ax.set_title(f"{name}: {len(generation.house_positions)} houses")
            fig.suptitle("Houses (size = wood in the house)")
            fig.tight_layout()
        self._show(draw, names)

    def plot_house_heatmap(self, cell=500.0, names=None):
        """Number of houses in each square of cell metres, for each generation. All the maps use the
        same color scale."""
        def draw(stats, colors):
            fig, axes = self._grid(len(stats), size=6.0)
            counts = {}
            for name, generation in stats.items():
                limits = self._island_limits(generation.island_mask)
                edges = [np.arange(low, high + cell, cell) for low, high in limits]
                counts[name] = np.histogram2d(*generation.house_positions.T, bins=edges)[0], edges
            highest = max(count.max() for count, _ in counts.values())
            for ax, (name, generation) in zip(axes, stats.items()):
                count, (x_edges, y_edges) = counts[name]
                self._draw_terrain(ax, generation.island_mask, generation.height, alpha=0.4)
                image = ax.pcolormesh(x_edges, y_edges, np.ma.masked_equal(count.T, 0), cmap="inferno_r",
                                      vmin=0, vmax=max(highest, 1))
                self._island_view(ax, generation.island_mask)
                ax.set_title(name)
            fig.suptitle(f"Houses in each square of {cell:g} m")
            fig.tight_layout()
            fig.colorbar(image, ax=axes, label="houses", shrink=0.8)
        self._show(draw, names)

    def plot_all_stats(self, names=None, kind="histogram"):
        """All the plots of the stats. kind is for the plots of distributions."""
        for plot in (self.plot_standing_trees, self.plot_food_reserve, self.plot_fruits):
            plot(names=names)
        for plot in (self.plot_max_wind_speeds, self.plot_house_completion, self.plot_cut_tree_ages,
                     self.plot_cut_tree_woods, self.plot_walked_distances, self.plot_fruits_eaten,
                     self.plot_trees_cut):
            plot(names=names, kind=kind)

    def _plot_distribution(self, stat, bins, xlabel, title, names, kind, scale=1.0):
        """Histogram or box plot of a stat of GenerationStats. Histogram of one generation: the counts. Of
        more: one outline for each generation, with the same bins, as fractions of the values of the
        generation. bins=None gives one bin for each integer."""
        def draw(stats, colors, kind):
            values = {name: getattr(generation, stat) * scale for name, generation in stats.items()}
            if kind == "box":
                self._box_plot(values, colors, xlabel, title)
                return
            every = np.concatenate(list(values.values()))
            if bins is None:
                edges = np.arange((every.max() if every.size else 0) + 2) - 0.5
            else:
                edges = np.histogram_bin_edges(every, bins)
            fig, ax = plt.subplots(figsize=(10, 5))
            if len(stats) == 1:
                (name, generation_values), = values.items()
                ax.hist(generation_values, bins=edges)
                ax.set(xlabel=xlabel, ylabel="count", title=f"{title}, {name}")
                return
            for name, generation_values in values.items():
                weights = np.full(len(generation_values), 1 / max(len(generation_values), 1))
                ax.hist(generation_values, bins=edges, histtype="step", linewidth=1.5, color=colors[name],
                        label=name, weights=weights)
            ax.set(xlabel=xlabel, ylabel="fraction", title=title)
            self._legend(ax)
        self._show(draw, names, kind)

    @staticmethod
    def _box_plot(values, colors, ylabel, title):
        """One box for each generation: the median, the quartiles, the whiskers to the last values in
        1.5 times the distance between the quartiles, the other values as points, and the mean (white
        diamond)."""
        fig, ax = plt.subplots(figsize=(max(4.0, 1.2 * len(values) + 2.0), 5))
        boxes = ax.boxplot([v if len(v) else [np.nan] for v in values.values()], patch_artist=True,
                           showmeans=True, widths=0.6,
                           meanprops={"marker": "D", "markerfacecolor": "white", "markeredgecolor": "black"},
                           medianprops={"color": "black"}, flierprops={"markersize": 3, "alpha": 0.5})
        for box, name in zip(boxes["boxes"], values):
            box.set(facecolor=colors[name], alpha=0.6)
        ax.set_xticks(range(1, len(values) + 1), list(values), rotation=30, ha="right")
        ax.set(ylabel=ylabel, title=f"{title}\nmean (diamond), median, quartiles, whiskers")

    def _stats(self):
        """{name: GenerationStats} of the generations of the plotter."""
        if self.generations is not None:
            return self.generations
        return {f"generation {self.simulation.generation}": GenerationStats(self.simulation)}

    def _show(self, draw, names, kind=None):
        """Call draw(stats, colors) with the shown generations, or draw(stats, colors, kind) for a plot of
        a distribution, and show the figure. With more than one generation, checkboxes on the side select
        the generations, buttons select the kind, and the figure changes at each click. Each generation
        keeps the same color."""
        if kind not in (None, "histogram", "box"):
            raise ValueError(f'kind must be "histogram" or "box", not {kind!r}.')
        stats = self._stats()
        colors = {name: f"C{k % 10}" for k, name in enumerate(stats)}
        if len(stats) == 1:
            if kind is None:
                draw(stats, colors)
            else:
                draw(stats, colors, kind)
            plt.show()
            return
        import ipywidgets as widgets
        from IPython.display import display

        unknown = set(names or ()) - set(stats)
        if unknown:
            raise ValueError(f"No generation {', '.join(sorted(unknown))}. Generations: {', '.join(stats)}.")
        output = widgets.Output()
        boxes = {name: widgets.Checkbox(value=names is None or name in names, indent=False,
                                        layout=widgets.Layout(width="24px"))
                 for name in stats}
        kinds = widgets.ToggleButtons(options=["histogram", "box"], value=kind or "histogram",
                                      style={"button_width": "80px"})

        def redraw(_=None):
            with output:
                output.clear_output(wait=True)
                shown = {name: stats[name] for name, box in boxes.items() if box.value}
                if shown and kind is None:
                    draw(shown, colors)
                elif shown:
                    draw(shown, colors, kinds.value)
                if shown:
                    plt.show()

        for widget in (*boxes.values(), kinds):
            widget.observe(redraw, names="value")
        square = '<span style="color:{}">&#9632;</span> {}'
        side = [widgets.HBox([box, widgets.HTML(square.format(to_hex(colors[name]), html.escape(name)))])
                for name, box in boxes.items()]
        if kind is not None:
            side.insert(0, kinds)
        display(widgets.HBox([output, widgets.VBox(side)]))
        redraw()

    @staticmethod
    def _legend(ax, offset=1.02, **options):
        """Legend at the right of the axes, outside of the plot."""
        ax.legend(loc="upper left", bbox_to_anchor=(offset, 1.0), borderaxespad=0.0, **options)

    @staticmethod
    def _figure_legend(fig, ax):
        """Legend of the lines of ax at the right of the figure, outside of the plots."""
        fig.tight_layout()
        fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(1.0, 0.95))

    @staticmethod
    def _draw_terrain(ax, island_mask, height, alpha=1.0):
        """The sea and the height of the island, in metres."""
        ax.set_facecolor("lightsteelblue")
        land_colors = ListedColormap(plt.cm.terrain(np.linspace(0.25, 1.0, 256)))  # No blue on land.
        ax.imshow(np.where(island_mask > 0.5, height, np.nan), cmap=land_colors, alpha=alpha,
                  extent=(0, WORLD_SIZE_M, 0, WORLD_SIZE_M))

    @staticmethod
    def _island_limits(island_mask, margin=200.0):
        """The x and y limits in metres of the island, with a margin."""
        rows, cols = np.nonzero(island_mask > 0.5)
        pixel = WORLD_SIZE_M / island_mask.shape[0]
        x = (cols.min() * pixel - margin, (cols.max() + 1) * pixel + margin)
        y = (WORLD_SIZE_M - (rows.max() + 1) * pixel - margin, WORLD_SIZE_M - rows.min() * pixel + margin)
        return x, y

    def _island_view(self, ax, island_mask):
        x, y = self._island_limits(island_mask)
        ax.set(xlim=x, ylim=y, xlabel="x (m)", ylabel="y (m)", aspect="equal")

    @staticmethod
    def _grid(count, size=None):
        """Figure with count plots, 3 by line. Return the figure and the axes that are used. size gives
        square plots of this side in inches."""
        count = max(count, 1)
        columns = min(3, count)
        rows = -(-count // columns)
        width, height = (5.5, 4.0) if size is None else (size, size)
        fig, axes = plt.subplots(rows, columns, figsize=(width * columns, height * rows), squeeze=False)
        for ax in axes.flat[count:]:
            ax.set_visible(False)
        return fig, list(axes.flat[:count])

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


class GenerationStats:
    """The stats of one generation, without the simulation: the island maps and small arrays. Each stat
    is the result of the SimulationStatsPlotter method with the same name."""

    def __init__(self, simulation):
        plotter = SimulationStatsPlotter(simulation)
        self.generation = simulation.generation
        self.day_duration = simulation.day_duration
        self.iterations = simulation.iterations
        self.standing_trees = plotter.standing_trees()
        speeds, modes = plotter.max_wind_speeds()
        self.max_wind_speeds = speeds, np.array(modes)
        self.food_reserve = plotter.food_reserve()
        self.house_completion = plotter.house_completion()
        self.fruits = plotter.fruits()
        self.cut_tree_ages = plotter.cut_tree_ages()
        self.cut_tree_woods = plotter.cut_tree_woods()
        self.walked_distances = plotter.walked_distances()
        self.fruits_eaten = plotter.fruits_eaten()
        self.trees_cut = plotter.trees_cut()
        self.island_mask, self.height = simulation.maps[0], simulation.maps[1]
        self.house_positions = np.array([agent.spawn_coords for agent in simulation.agents])
        self.house_woods = np.array([agent.house_wood for agent in simulation.agents])

    def days(self, iterations):
        return np.asarray(iterations) / self.day_duration
