# Stats and plots of a simulation: agents, trajectories, events and houses.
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
from Simulation import MAP_FILES  # noqa: E402

# Marker and color of each event in the animation.
EVENT_STYLES = {Brain.COLLECT_FRUIT: ("o", "orange", "collect fruit"),
                Brain.COLLECT_WOOD: ("^", "saddlebrown", "collect wood"),
                Brain.DROP_WOOD: ("s", "black", "drop wood")}


class SimulationStatsPlotter:
    """Stats and plots of the last generation of a simulation.

    The plotter reads the maps, the forest, the agents and the history of the simulation when it
    calls a method, thus it shows the current generation. For a saved generation, use
    Simulation.resume(generation_folder).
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
