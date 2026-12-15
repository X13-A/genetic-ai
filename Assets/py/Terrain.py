# Altitude of the island, and the walking speed of the agents on its slopes.
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent / "Agent"))  # The agent modules import each other by name.

from Agent import PIXEL_SIZE_M, WORLD_SIZE_M  # noqa: E402

# Decoding of height.png, from metadata.json: altitude = value / 65535 * HEIGHT_RANGE_M + HEIGHT_OFFSET_M.
HEIGHT_RANGE_M = 2016.679931640625
HEIGHT_OFFSET_M = -200.0

# Tobler's hiking function: speed = flat speed * exp(-TOBLER_RATE * |slope - FASTEST_SLOPE|), divided by
# its value on flat ground. The slope is rise / run, positive uphill.
TOBLER_RATE = 3.5
FASTEST_SLOPE = -0.05  # A small descent is the fastest slope.


def slope_factors(slopes):
    """Return the walking speed on each slope, divided by the walking speed on flat ground."""
    return np.exp(-TOBLER_RATE * (np.abs(slopes - FASTEST_SLOPE) - abs(FASTEST_SLOPE)))


class Terrain:
    """Altitude of the island, for the walk of the agents. The positions are (x, y) in metres, as in the
    forest. height_path is height.png."""

    def __init__(self, height_path):
        values = np.array(Image.open(height_path), dtype=np.float64)
        self.altitudes = values / 65535.0 * HEIGHT_RANGE_M + HEIGHT_OFFSET_M

    def altitude(self, points):
        """Return the altitude in metres at each point of an (m, 2) array. The altitude is interpolated
        between the centers of the pixels."""
        rows, cols = self.altitudes.shape
        col = np.clip(points[:, 0] / PIXEL_SIZE_M - 0.5, 0.0, cols - 1.0)
        row = np.clip((WORLD_SIZE_M - points[:, 1]) / PIXEL_SIZE_M - 0.5, 0.0, rows - 1.0)
        col0 = np.minimum(col.astype(int), cols - 2)
        row0 = np.minimum(row.astype(int), rows - 2)
        u, v = col - col0, row - row0
        a = self.altitudes
        top = a[row0, col0] * (1.0 - u) + a[row0, col0 + 1] * u
        bottom = a[row0 + 1, col0] * (1.0 - u) + a[row0 + 1, col0 + 1] * u
        return top * (1.0 - v) + bottom * v

    def travel_times(self, starts, ends, speeds):
        """Return the walking time in seconds from each start to its end, in a straight line.

        starts and ends are (m, 2) arrays, speeds are the m speeds on flat ground in m/s. The line is cut
        in equal pieces of at most one pixel. Each piece takes its length / (speed * slope factor). With a
        speed of 0, a walk takes an infinite time, and no walk (start = end) takes 0 s.
        """
        if len(starts) == 0:
            return np.zeros(0)
        delta = ends - starts
        lengths = np.hypot(delta[:, 0], delta[:, 1])
        pieces = np.maximum(np.ceil(lengths / PIXEL_SIZE_M), 1.0).astype(int)

        # The points of all the lines one after the other: pieces + 1 points for each line.
        line = np.repeat(np.arange(len(starts)), pieces + 1)
        first_point = np.cumsum(pieces + 1) - (pieces + 1)
        step = np.arange(len(line)) - first_point[line]
        points = starts[line] + delta[line] * (step / pieces[line])[:, None]
        heights = self.altitude(points)

        # A piece goes from a point to the next point of the same line.
        ends_of_pieces = step[1:] > 0
        rises = np.diff(heights)[ends_of_pieces]
        piece_line = line[1:][ends_of_pieces]
        runs = (lengths / pieces)[piece_line]
        slopes = np.divide(rises, runs, out=np.zeros_like(rises), where=runs > 0.0)
        velocities = speeds[piece_line] * slope_factors(slopes)
        times = np.divide(runs, velocities, out=np.where(runs > 0.0, np.inf, 0.0), where=velocities > 0.0)
        return np.add.reduceat(times, np.cumsum(pieces) - pieces)

    def walk_speeds(self, positions, targets, speeds):
        """Return the speeds in m/s and the slopes (rise / run) of agents that walk from positions toward
        targets, with the speeds on flat ground. The slope is the slope of the next speeds metres, or of
        the walk to the target when it is nearer."""
        delta = targets - positions
        lengths = np.hypot(delta[:, 0], delta[:, 1])
        runs = np.minimum(speeds, lengths)
        parts = np.divide(runs, lengths, out=np.zeros_like(runs), where=lengths > 0.0)
        heights = self.altitude(np.concatenate([positions + delta * parts[:, None], positions]))
        rises = heights[:len(positions)] - heights[len(positions):]
        slopes = np.divide(rises, runs, out=np.zeros_like(rises), where=runs > 0.0)
        return speeds * slope_factors(slopes), slopes
