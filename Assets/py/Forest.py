# File to load the forest data and create a Forest object
import json
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

# Columns of trees.csv. x_m and y_m are in metres, from the south-west corner of the map.
# col and row are the pixel of the tree in the maps (row 0 = north).
COLUMNS = ("id", "species", "species_name", "x_m", "y_m", "col", "row", "height_m", "crown_m",
           "age", "wood", "wood_quality", "fruit", "fruit_capacity", "food_per_fruit")


class Forest:
    """The trees of the island. A tree that is cut down stays in the arrays, but is not standing.

    The species file gives the fruit season of each species. When species_path is None, the file is
    species.json, next to the tree file.
    """

    def __init__(self, tree_path, species_path=None):
        self.trees = self.load_trees(tree_path)
        self.positions = np.column_stack([self.trees["x_m"], self.trees["y_m"]])
        self.standing = np.ones(len(self.trees), dtype=bool)
        self._build_search_tree()
        # Fruits grow by a part of a fruit each fruit cycle. A tree gives only its whole fruits.
        self.fruits = self.trees["fruit"].astype(float)

        if species_path is None:
            species_path = Path(tree_path).with_name("species.json")
        self.season_start, self.season_end = self.load_seasons(species_path)

    @staticmethod
    def load_trees(tree_path):
        """Load trees from a CSV file and return a structured array with the COLUMNS fields."""
        trees = np.genfromtxt(tree_path, delimiter=",", names=True, dtype=None, encoding="utf-8")
        missing = [name for name in COLUMNS if name not in trees.dtype.names]
        if missing:
            raise ValueError(f"{tree_path} has no column {', '.join(missing)}.")
        return np.atleast_1d(trees)

    @staticmethod
    def load_seasons(species_path):
        """Return the start and the end of the fruit season of each species, as fractions of the year,
        indexed by species id."""
        with open(species_path, encoding="utf-8") as file:
            species = json.load(file)
        count = max(s["id"] for s in species) + 1
        start, end = np.zeros(count), np.zeros(count)
        for s in species:
            start[s["id"]], end[s["id"]] = s["fruit_season_year_fraction"]
        return start, end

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
        season_cycles = ((end - start) % 1.0) * cycles_per_year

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
        (species, distance, fruits, wood) of each of them: the tree inputs of the brain."""
        indices, distances = self.nearest_trees(position, n)
        trees = self.trees[indices]
        fruits = np.floor(self.fruits[indices])
        return indices, np.column_stack([trees["species"], distances, fruits, trees["wood"]])

    def take_log(self, tree_index):
        """Take 1 log from a tree. Return the quality of its wood.

        The tree falls when it has less than 1 wood. A tree with less than 1 wood gives no log.
        """
        self._check_standing(tree_index)
        wood = self.trees["wood"]
        if wood[tree_index] < 1.0:
            raise ValueError(f"Tree {tree_index} has less than 1 wood.")
        wood[tree_index] -= 1.0
        if wood[tree_index] < 1.0:
            self.standing[tree_index] = False
            self.fruits[tree_index] = 0.0
        return float(self.trees["wood_quality"][tree_index])

    def collect_fruits(self, tree_index, max_fruits):
        """Collect the whole fruits of a tree, at most max_fruits. Return the number of fruits and the
        food that they give."""
        self._check_standing(tree_index)
        fruits = max(0, min(self.ripe_fruits(tree_index), int(max_fruits)))
        self.fruits[tree_index] -= fruits
        return fruits, fruits * float(self.trees["food_per_fruit"][tree_index])

    def _check_standing(self, tree_index):
        if not self.standing[tree_index]:
            raise ValueError(f"Tree {tree_index} is cut down.")
