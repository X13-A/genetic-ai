import math

import numpy as np

from Genome import Genome
from SpawnPreferences import MUTATION_SIGMA as SPAWN_MUTATION_SIGMA
from Brain import (observation, allowed_actions, ACTIONS, NEAREST_TREES_OBSERVED, MOVE_TO_SPAWN,
                   COLLECT_FRUIT, COLLECT_WOOD, DROP_WOOD)



# Walk length, in metres, that gives the full wood weight score. See _wood_weight_score.
MAX_DISTANCE = 500.0
# Walking time to a tree or to the spawn, in seconds, that gives the input 1. A longer time also gives 1.
MAX_TIME = 600.0

# Highest fruit_max * food_per_fruit and highest wood_max in species.json.
MAX_TREE_FOOD = 60.0
MAX_TREE_WOOD = 40.0

# Score of each event, for the learning of the brain.
FOOD_SCORE = 1.0        # For each unit of food eaten.
WOOD_SCORE = 0.5         # For each unit of wood collected from a tree.
DROP_WOOD_SCORE = 2.0    # For each unit of wood put in the house.
WOOD_WEIGHT_SCORE = 0.5  # For a move with wood: plus toward the house, minus toward a tree. See _wood_weight_score.
HUNGER_SCORE = 1.0      # For a move to a tree with food when the agent is hungry.
STEP_SCORE = 0.0        # At each iteration. A negative value is a cost of time.

# Largest norm of the mean gradient in one brain update. A larger gradient is scaled down.
MAX_GRADIENT_NORM = 1.0

# Map scale, from metadata.json.
PIXEL_SIZE_M = 19.53125
WORLD_SIZE_M = 20000.0

# Agent settings
TREE_DETECTION_RADIUS = 5.0
HOUSE_DETECTION_RADIUS = 5.0
MAX_WOOD = 5.0  # Most wood that the agent can carry.
MAX_FOOD = 5.0  # Most food that the agent can have.
STARTING_FOOD = 4.0
FOOD_DECAY_PER_DAY = 2.0    # Food lost during one day, in equal parts at each update.
FOOD_DECAY_OVERNIGHT = 2.0  # Food lost at the start of each new day.
# Walking speed in m/s: MIN_SPEED when the agent has no food, MAX_SPEED when it has MAX_FOOD.
MIN_SPEED = 0.7
MAX_SPEED = 1.4

# Brain settings
LEARNING_RATE = 0.01
BASELINE_RATE = 0.05


def distance(a, b):
    """Distance between two (x, y) positions. Population uses the same numpy function, thus it gets the
    same values."""
    return float(np.hypot(a[0] - b[0], a[1] - b[1]))


def pixel_to_metres(col, row):
    """Return the (x, y) position in metres of the center of a map pixel. Row 0 is north, and the
    origin of the metres is the south-west corner."""
    return (col + 0.5) * PIXEL_SIZE_M, WORLD_SIZE_M - (row + 0.5) * PIXEL_SIZE_M


class Agent:
    """An inhabitant of the island. One update is one second.

    The walking speed goes from min_speed to max_speed in m/s with the food of the agent, see speed.
    The agent can use a tree that is nearer than tree_detection_radius
    metres, and its house when it is nearer than house_detection_radius metres from its spawn.

    The agent learns during its life with REINFORCE (see update_brain). It learns on a copy of the
    brain of its genome, thus its children get the brain of its birth.

    If genome is None, the agent gets a random genome.
    """

    def __init__(self, rng, min_speed=MIN_SPEED, max_speed=MAX_SPEED, tree_detection_radius=TREE_DETECTION_RADIUS,
                 house_detection_radius=HOUSE_DETECTION_RADIUS, learning_rate=LEARNING_RATE,
                 baseline_rate=BASELINE_RATE, genome=None):
        self.rng = rng
        self.genome = Genome.init_random(rng) if genome is None else genome
        self.brain = self.genome.brain.copy()
        self.learning_rate = learning_rate
        self.baseline_rate = baseline_rate
        self.min_speed = min_speed
        self.max_speed = max_speed
        self.tree_detection_radius = tree_detection_radius
        self.house_detection_radius = house_detection_radius
        self.wood = 0.0          # Wood that the agent carries.
        self.house_wood = 0.0    # Wood in the house.
        self.house_volume = self.genome.house.volume()
        self.food = STARTING_FOOD  # From 0 to MAX_FOOD.
        self.total_food = 0.0    # Food eaten since the spawn.
        self.spawn_coords = None
        self.spawn_pixel = None  # (col, row) of the spawn in the maps.
        self.position = None
        self.target = None       # (x, y) that the agent walks to, or None.
        self._target_tree = None
        self._action_updates = 0  # Updates since the agent decided its action.
        self.action_counts = np.zeros(len(ACTIONS), dtype=int)  # Decisions of each action in Brain.ACTIONS.
        self.action = None  # Last action, an index in Brain.ACTIONS.
        self.action_tree = None  # Tree of the last action, for a collect.
        self.action_amount = 0.0  # Food collected, or wood collected or dropped, by the last action.
        self.walk_speed = 0.0  # Speed of the last second in m/s, 0 if the agent did not walk.
        self.slope = 0.0       # Slope (rise / run) of the last second, 0 if the agent did not walk.
        self.total_score = 0.0
        self.max_wind_speeds = None  # Highest wind that the house resists, for each failure mode. See Simulation.evaluate.
        self.house_wood_check = None  # "low", "ok" or "high": the wood of the house. See Simulation.evaluate.
        self.mean_score = 0.0    # Baseline: mean score of one iteration, over the last brain cycles.
        self._score = 0.0        # Score of the events of this iteration.
        # One item for each decision of this brain cycle: the data of the decision, the score of the
        # iterations of the decision, and the number of these iterations.
        self._decisions = []
        self._decision_scores = []
        self._decision_lengths = []

    @staticmethod
    def crossover(a, b, rng):
        """Return a new agent with the crossover of the genomes of a and b. The child gets the settings
        of a, and the brains of the genomes, not the brains that a and b learned."""
        return a._with_genome(Genome.crossover(a.genome, b.genome, rng), rng)

    def mutate(self, rng, sigma=SPAWN_MUTATION_SIGMA):
        """Return a new agent with the mutation of the genome of this agent, and the same settings."""
        return self._with_genome(self.genome.mutate(rng, sigma), rng)

    @staticmethod
    def make_child(a, b, rng, sigma=SPAWN_MUTATION_SIGMA):
        """Return the child of a and b: the crossover of their genomes, then a mutation."""
        return Agent.crossover(a, b, rng).mutate(rng, sigma)

    def _with_genome(self, genome, rng):
        """Return a new agent with this genome and the settings of this agent."""
        return Agent(rng, self.min_speed, self.max_speed, self.tree_detection_radius, self.house_detection_radius,
                     self.learning_rate, self.baseline_rate, genome=genome)

    def spawn(self, features, inside):
        """Put the agent at the spawn of its genome. The positions are in metres, as in the forest."""
        col, row = self.genome.spawn_prefs.spawn(features, inside)
        self.spawn_pixel = (col, row)
        self.spawn_coords = pixel_to_metres(col, row)
        self.position = self.spawn_coords

    def new_day(self):
        self.food = max(self.food - FOOD_DECAY_OVERNIGHT, 0.0)

    def update(self, forest, terrain, day_duration, action_duration=1):
        """Do one second, then walk for 1 s if the action is a move.

        First the agent loses FOOD_DECAY_PER_DAY / day_duration food.

        The agent decides a new action when its action is finished, or when it kept the same action
        for action_duration updates. A move is finished at the target, or when the target tree falls.
        The other actions are finished at once. If action_duration is None, the agent keeps its action
        until it is finished. Returns True if the agent decided a new action.
        """
        self.food = max(self.food - FOOD_DECAY_PER_DAY / day_duration, 0.0)
        time_out = action_duration is not None and self._action_updates >= action_duration
        decided = self.target is None or time_out
        if decided:
            self._act(forest, terrain)
            self._action_updates = 0
        self._walk(forest, terrain)
        self._action_updates += 1

        score = self._score + STEP_SCORE
        self._score = 0.0
        self.total_score += score
        if self._decisions:
            self._decision_scores[-1] += score
            self._decision_lengths[-1] += 1
        return decided

    def update_brain(self):
        """Update the weights of the brain with REINFORCE. Call it at the end of each brain cycle.

        Each decision of the cycle gets an advantage: the score of the iterations from that decision
        to the end of the cycle, minus mean_score times the number of these iterations. A decision with
        a positive advantage becomes more probable, and a decision with a negative advantage becomes
        less probable.
        """
        if not self._decisions:
            return
        scores = np.array(self._decision_scores)
        lengths = np.array(self._decision_lengths)
        scores_to_go = np.cumsum(scores[::-1])[::-1]
        lengths_to_go = np.cumsum(lengths[::-1])[::-1]
        advantages = scores_to_go - self.mean_score * lengths_to_go

        gradient = self.brain.log_prob_gradient(self._decisions, advantages / len(self._decisions))
        norm = math.sqrt(sum(float((g * g).sum()) for g in gradient))
        if norm > 0.0:
            self.brain.add(gradient, self.learning_rate * min(1.0, MAX_GRADIENT_NORM / norm))

        if lengths.sum() > 0:
            self.mean_score += self.baseline_rate * (scores.sum() / lengths.sum() - self.mean_score)
        self._decisions.clear()
        self._decision_scores.clear()
        self._decision_lengths.clear()

    def decide_action(self, tree_observations, spawn_time, allowed):
        """Draw an allowed action with the probabilities of the brain, and return its index in
        Brain.ACTIONS.

        tree_observations is an (n, 4) array of (species, walking time, food, wood) for each tree, with
        the nearest tree first. spawn_time is the walking time to the spawn.
        """
        inputs = observation(
            tree_observations, spawn_time, self.wood, self.food,
            max_time=MAX_TIME,
            max_tree_food=MAX_TREE_FOOD,
            max_tree_wood=MAX_TREE_WOOD,
            max_wood=MAX_WOOD,
            max_food=MAX_FOOD,
        )
        action, decision = self.brain.sample(inputs, allowed, self.rng)
        self._decisions.append(decision)
        self._decision_scores.append(0.0)
        self._decision_lengths.append(0)
        return action

    def _act(self, forest, terrain):
        """Observe the nearest trees, decide an action, and do it. A move sets the target of the walk.

        The agent sees the nearest trees in a straight line, and the brain gets the walking time to
        each of them and to the spawn.
        """
        indices, trees = forest.observe(self.position, NEAREST_TREES_OBSERVED)
        distances = trees[:, 1]
        fruit_tree = self._near_tree(indices, distances, lambda i: forest.ripe_fruits(i) >= 1)
        wood_tree = self._near_tree(indices, distances, lambda i: forest.trees["wood"][i] > 0.0)
        near_house = distance(self.position, self.spawn_coords) <= self.house_detection_radius

        allowed = allowed_actions(
            len(trees),
            near_fruit_tree=fruit_tree is not None and self.food < MAX_FOOD,
            near_tree=wood_tree is not None,
            near_house=near_house and self.wood > 0.0,
            wood=self.wood,
            max_wood=MAX_WOOD,
        )
        count = len(trees)
        destinations = np.vstack([forest.positions[indices], [self.spawn_coords]])
        times = terrain.travel_times(np.tile(self.position, (count + 1, 1)), destinations,
                                     np.full(count + 1, self.speed()))
        timed_trees = trees.copy()
        timed_trees[:, 1] = times[:count]
        action = self.decide_action(timed_trees, times[count], allowed)
        self.action_counts[action] += 1
        self.action = action
        self.target = None
        self._target_tree = None
        self.action_tree = None
        food_collected, wood_moved = 0.0, 0.0

        if action < NEAREST_TREES_OBSERVED:  # Move to the tree k of the list.
            self._target_tree = indices[action]
            self.target = tuple(forest.positions[self._target_tree])
        elif action == MOVE_TO_SPAWN:
            self.target = self.spawn_coords
        elif action == COLLECT_FRUIT:  # Collect fruits from the nearest fruit tree.
            _, food_collected = forest.collect_fruits(fruit_tree, MAX_FOOD - self.food)
            self.action_tree = fruit_tree
            self.food += food_collected
            self.total_food += food_collected
        elif action == COLLECT_WOOD:  # Cut the nearest tree. The wood that the agent cannot carry is lost.
            carried = min(self.wood + forest.cut(wood_tree), MAX_WOOD)
            self.action_tree = wood_tree
            wood_moved = carried - self.wood
            self.wood = carried
        elif action == DROP_WOOD:  # Drop all the wood in the house.
            wood_moved = self.wood
            self.house_wood += wood_moved
            self.wood = 0.0

        self.action_amount = food_collected + wood_moved
        self._score += self.score_action(action, trees, food_collected, wood_moved)

    def score_action(self, action, trees, food_collected=0.0, wood_moved=0.0):
        """Return the score of an action that the agent did, after the action. trees is the array of
        Forest.observe. food_collected is the food of the fruits collected. wood_moved is
        the wood collected or dropped."""
        if action < NEAREST_TREES_OBSERVED:
            _, tree_distance, tree_food, _ = trees[action]
            score = -self._wood_weight_score(tree_distance)
            if tree_food > 0 and self.food < MAX_FOOD:
                score += HUNGER_SCORE
            return score
        if action == MOVE_TO_SPAWN:
            return self._wood_weight_score(distance(self.position, self.spawn_coords))
        if action == COLLECT_FRUIT:
            hunger = (MAX_FOOD - (self.food - food_collected)) / MAX_FOOD  # Before the meal.
            return FOOD_SCORE * food_collected * hunger
        if action == COLLECT_WOOD:
            return WOOD_SCORE * wood_moved
        if action == DROP_WOOD:
            return DROP_WOOD_SCORE * wood_moved
        return 0.0

    def _wood_weight_score(self, length):
        """Score of a walk of length metres with the wood that the agent carries. It grows with the
        wood and the length, and it is 2 times larger when the agent cannot carry more wood."""
        full = 2.0 if self.wood >= MAX_WOOD else 1.0
        return WOOD_WEIGHT_SCORE * (self.wood / MAX_WOOD) * (length / MAX_DISTANCE) * full

    def _near_tree(self, indices, distances, usable):
        """Return the nearest tree in reach for which usable(index) is true, or None."""
        for index, tree_distance in zip(indices, distances):
            if tree_distance > self.tree_detection_radius:
                return None
            if usable(index):
                return index
        return None

    def speed(self):
        """Walking speed on flat ground in m/s: the linear interpolation from min_speed to max_speed,
        with t = food / MAX_FOOD."""
        return self.min_speed + (self.max_speed - self.min_speed) * (self.food / MAX_FOOD)

    def _walk(self, forest, terrain):
        """Walk for 1 s toward the target, at speed() corrected by the slope. Stop at the target, or when
        the target tree falls."""
        self.walk_speed, self.slope = 0.0, 0.0
        if self.target is None:
            return
        if self._target_tree is not None and not forest.standing[self._target_tree]:
            self.target = None
            return
        x, y = self.position
        dx, dy = self.target[0] - x, self.target[1] - y
        length = float(np.hypot(dx, dy))
        speeds, slopes = terrain.walk_speeds(np.array([self.position]), np.array([self.target]),
                                             np.array([self.speed()]))
        speed = float(speeds[0])
        self.walk_speed, self.slope = speed, float(slopes[0])
        if length <= speed:
            self.position = self.target
            self.target = None
        else:
            step = speed / length
            self.position = (x + dx * step, y + dy * step)
