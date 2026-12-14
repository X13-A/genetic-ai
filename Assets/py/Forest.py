# File to load the forest data and create a Forest object
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).parent / "Agent"))

from Agent import PIXEL_SIZE_M, WORLD_SIZE_M  # noqa: E402

# Columns of trees.csv. x_m and y_m are in metres, from the south-west corner of the map.
# col and row are the pixel of the tree in the maps (row 0 = north).
COLUMNS = ("id", "species", "species_name", "x_m", "y_m", "col", "row", "height_m", "crown_m",
           "age", "wood", "wood_quality", "fruit", "fruit_capacity", "food_per_fruit")

# Age in years from which a tree can grow a new tree, for each species id: the mean age of the species
# in trees.csv.
TREE_REPRODUCTION_AGE = (9.67, 13.12, 17.79, 9.28, 20.0, 5.6)
TREE_REPRODUCTION_RADIUS = 10.0  # Most distance in metres between a tree and its new tree.
TREE_REPRODUCTION_PROB = 0.05    # Probability that a tree grows its new tree, at each update.


class Forest:
    """The trees of the island. A tree that is cut down stays in the arrays, but is not standing. A new
    tree goes at the end of the arrays.

    The species file gives the fruit season and the highest quantity of wood of each species. When
    species_path is None, the file is species.json, next to the tree file.
    """

    def __init__(self, tree_path, species_path=None):
        self.trees = self.load_trees(tree_path)
        self.positions = np.column_stack([self.trees["x_m"], self.trees["y_m"]])
        self.standing = np.ones(len(self.trees), dtype=bool)
        self.reproduced = np.zeros(len(self.trees), dtype=bool)  # True if the tree grew its new tree.
        self._build_search_tree()
        # Fruits grow by a part of a fruit each fruit cycle. A tree gives only its whole fruits.
        self.fruits = self.trees["fruit"].astype(float)

        if species_path is None:
            species_path = Path(tree_path).with_name("species.json")
        self.season_start, self.season_end, self.wood_max = self.load_species(species_path)

    @staticmethod
    def load_trees(tree_path):
        """Load trees from a CSV file and return a structured array with the COLUMNS fields."""
        trees = np.genfromtxt(tree_path, delimiter=",", names=True, dtype=None, encoding="utf-8")
        missing = [name for name in COLUMNS if name not in trees.dtype.names]
        if missing:
            raise ValueError(f"{tree_path} has no column {', '.join(missing)}.")
        return np.atleast_1d(trees)

    @staticmethod
    def load_species(species_path):
        """Return the start and the end of the fruit season of each species, as fractions of the year,
        and its highest quantity of wood, indexed by species id."""
        with open(species_path, encoding="utf-8") as file:
            species = json.load(file)
        count = max(s["id"] for s in species) + 1
        start, end, wood_max = np.zeros(count), np.zeros(count), np.zeros(count)
        for s in species:
            start[s["id"]], end[s["id"]] = s["fruit_season_year_fraction"]
            wood_max[s["id"]] = s["wood_max"]
        return start, end, wood_max

    def update(self, cycles_per_year, rng, inside):
        """Grow the standing trees for one wood cycle. Call it once at the start of each wood cycle.

        Each year, a standing tree gets 1 year of age and wood_quality of wood, up to the wood_max of
        its species. Then the trees grow new trees, see reproduce. Returns the number of new trees.
        """
        trees, standing = self.trees, self.standing
        trees["age"][standing] += 1.0 / cycles_per_year
        wood_max = self.wood_max[trees["species"][standing]]
        grown = trees["wood"][standing] + trees["wood_quality"][standing] / cycles_per_year
        trees["wood"][standing] = np.maximum(np.minimum(grown, wood_max), trees["wood"][standing])
        return self.reproduce(rng, inside)

    def reproduce(self, rng, inside):
        """Grow new trees. Returns the number of new trees.

        A standing tree of at least the TREE_REPRODUCTION_AGE of its species grows a new tree with the
        probability TREE_REPRODUCTION_PROB, one time only. The new tree is at a random point of the disc
        of radius TREE_REPRODUCTION_RADIUS around the tree, with the species, the wood_quality, the
        fruit_capacity and the food_per_fruit of the tree, a new id, and no age, wood, height or
        fruits. If the point is not on the island (inside, the island mask of the maps), the tree
        grows no new tree and can try again at the next update.
        """
        trees = self.trees
        ages = np.asarray(TREE_REPRODUCTION_AGE)[trees["species"]]
        parents = np.flatnonzero(self.standing & ~self.reproduced & (trees["age"] >= ages))
        parents = parents[rng.random(len(parents)) < TREE_REPRODUCTION_PROB]
        angles = rng.uniform(0.0, 2.0 * math.pi, len(parents))
        radii = TREE_REPRODUCTION_RADIUS * np.sqrt(rng.random(len(parents)))
        points = self.positions[parents] + radii[:, None] * np.column_stack([np.cos(angles), np.sin(angles)])
        cols = np.floor(points[:, 0] / PIXEL_SIZE_M).astype(int)
        rows = np.floor((WORLD_SIZE_M - points[:, 1]) / PIXEL_SIZE_M).astype(int)
        in_map = (cols >= 0) & (cols < inside.shape[1]) & (rows >= 0) & (rows < inside.shape[0])
        on_island = in_map.copy()
        on_island[in_map] = inside[rows[in_map], cols[in_map]]
        parents, points = parents[on_island], points[on_island]
        if len(parents) == 0:
            return 0

        self.reproduced[parents] = True
        children = trees[parents].copy()
        children["id"] = trees["id"].max() + 1 + np.arange(len(parents))
        children["x_m"], children["y_m"] = points[:, 0], points[:, 1]
        children["col"], children["row"] = cols[on_island], rows[on_island]
        for name in ("height_m", "crown_m", "age", "wood", "fruit"):
            children[name] = 0
        self.trees = np.concatenate([trees, children])
        self.positions = np.vstack([self.positions, points])
        self.standing = np.concatenate([self.standing, np.ones(len(parents), dtype=bool)])
        self.reproduced = np.concatenate([self.reproduced, np.zeros(len(parents), dtype=bool)])
        self.fruits = np.concatenate([self.fruits, np.zeros(len(parents))])
        self._build_search_tree()
        return len(parents)

    def grow_fruits(self, cycle, cycles_per_year):
        """Grow the fruits of one fruit cycle. Call it once at the start of each cycle.

        cycle is the number of the cycle since the start of the year. During the season of its
        species, a standing tree gets fruit_capacity / (cycles in the season) fruits each cycle, up to
        its capacity. Out of the season, the fruits that are not collected fall.
        """
        fraction = (cycle % cycles_per_year) / cycles_per_year
        start, end = self.season_start, self.season_end
        # A season can go across the end of the year, for example from 0.9 to 0.1.
        in_season = np.where(start <= end, (start <= fraction) & (fraction < end),
                             (fraction >= start) | (fraction < end))
        season_cycles = np.where(start <= end, end - start, end - start + 1.0) * cycles_per_year

        species = self.trees["species"]
        growing = in_season[species] & self.standing
        capacity = self.trees["fruit_capacity"]
        per_cycle = np.divide(capacity, season_cycles[species], out=np.zeros(len(self.trees)),
                              where=season_cycles[species] > 0)
        self.fruits = np.where(growing, np.minimum(self.fruits + per_cycle, capacity), 0.0)

    def ripe_fruits(self, tree_index):
        """Return the number of whole fruits on a tree."""
        return int(self.fruits[tree_index])

    def nearest_trees(self, position, n=8):
        """Return the indices and the distances in metres of the n nearest standing trees, nearest first.

        position is an (x, y) position in metres.
        """
        # The search tree can contain trees that fell since it was built. Ask for more trees than n,
        # and keep the standing ones. Build the search tree again when that is not sufficient.
        for _ in range(2):
            count = min(4 * n, len(self._search_indices))
            if count == 0:
                break
            distances, found = self._search_tree.query(position, k=count)
            distances, found = np.atleast_1d(distances), self._search_indices[np.atleast_1d(found)]
            standing = self.standing[found]
            if standing.sum() >= n or count == len(self._search_indices):
                return found[standing][:n], distances[standing][:n]
            self._build_search_tree()
        return np.empty(0, dtype=int), np.empty(0)

    def _build_search_tree(self):
        """Build the k-d tree of the standing trees, for the search of the nearest trees."""
        self._search_indices = np.flatnonzero(self.standing)
        self._search_tree = cKDTree(self.positions[self._search_indices])

    def observe(self, position, n=8):
        """Return the indices of the n nearest standing trees, and an (n, 4) array with the
        (species, distance, food, wood) of each of them: the tree inputs of the brain. food is the food of
        the whole fruits of the tree."""
        indices, distances = self.nearest_trees(position, n)
        trees = self.trees[indices]
        food = np.floor(self.fruits[indices]) * trees["food_per_fruit"]
        return indices, np.column_stack([trees["species"], distances, food, trees["wood"]])

    def cut(self, tree_index):
        """Cut down a tree. Return the quantity of wood that it gives: wood * wood_quality."""
        self._check_standing(tree_index)
        tree = self.trees[tree_index]
        wood = float(tree["wood"] * tree["wood_quality"])
        self.trees["wood"][tree_index] = 0.0
        self.standing[tree_index] = False
        self.fruits[tree_index] = 0.0
        return wood

    def collect_fruits(self, tree_index, max_food):
        """Collect the whole fruits of a tree that give at most max_food food. Return the number of
        fruits and their food.

        The last fruit can give more food than what is left of max_food. It is collected, but it gives
        only the food that is left.
        """
        self._check_standing(tree_index)
        food_per_fruit = float(self.trees["food_per_fruit"][tree_index])
        if max_food <= 0.0 or food_per_fruit <= 0.0:
            return 0, 0.0
        needed = math.ceil(max_food / food_per_fruit - 1e-9)  # The tolerance ignores rounding errors.
        fruits = min(self.ripe_fruits(tree_index), needed)
        self.fruits[tree_index] -= fruits
        return fruits, min(fruits * food_per_fruit, max_food)

    def _check_standing(self, tree_index):
        if not self.standing[tree_index]:
            raise ValueError(f"Tree {tree_index} is cut down.")
