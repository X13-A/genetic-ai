# All the agents of a simulation, updated together with numpy.
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).parent / "Agent"))  # The agent modules import each other by name.

from Agent import (FOOD_DECAY_OVERNIGHT, FOOD_DECAY_PER_DAY, MAX_FOOD, MAX_TIME,  # noqa: E402
                   MAX_TREE_FOOD, MAX_TREE_WOOD, MAX_WOOD, STEP_SCORE)
from Brain import (COLLECT_FRUIT, COLLECT_WOOD, DROP_WOOD, MOVE_TO_SPAWN, NEAREST_TREES_OBSERVED,  # noqa: E402
                   allowed_actions_many, choose, forward, observations)

BRAIN_PARAMETERS = ("hidden_weights", "hidden_biases", "output_weights", "output_biases")


class Population:
    """The agents of a simulation, updated together.

    update(day_duration, action_duration) gives the same results, bit for bit, as
    agent.update(forest, terrain, day_duration, action_duration) for each agent in the list order. The
    walk, the score and the brains of all the agents are numpy arrays. The agents that decide in the same
    iteration observe the forest and use their brains together, then act one after the other.

    During the life of a Population, its arrays hold the food and the state of the walk and of the
    score. The brain of each agent uses views of the stacked weights. Call finish at the end to write
    the state back in the agents.
    """

    def __init__(self, agents, forest, terrain):
        self.agents = agents
        self.forest = forest
        self.terrain = terrain
        self.positions = np.array([agent.position for agent in agents], dtype=float)     # (n, 2), metres.
        self.spawns = np.array([agent.spawn_coords for agent in agents], dtype=float)
        self.has_target = np.array([agent.target is not None for agent in agents])
        self.targets = np.array([agent.target if agent.target is not None else (0.0, 0.0) for agent in agents],
                                dtype=float)
        # Tree of the last move to a tree, or -1. As in Agent, it stays after the end of the move.
        self.target_trees = np.array([-1 if agent._target_tree is None else agent._target_tree
                                      for agent in agents])
        self.action_updates = np.array([agent._action_updates for agent in agents])
        self.food = np.array([agent.food for agent in agents], dtype=float)
        self.walk_speeds = np.array([agent.walk_speed for agent in agents], dtype=float)
        self.slopes = np.array([agent.slope for agent in agents], dtype=float)
        self.min_speeds = np.array([agent.min_speed for agent in agents], dtype=float)
        self.max_speeds = np.array([agent.max_speed for agent in agents], dtype=float)
        self.tree_detection_radii = np.array([agent.tree_detection_radius for agent in agents], dtype=float)
        self.house_detection_radii = np.array([agent.house_detection_radius for agent in agents], dtype=float)
        self.total_scores = np.array([agent.total_score for agent in agents], dtype=float)
        # Score and length of the last decision of each agent, while the decision is in the brain cycle.
        self.has_decision = np.array([bool(agent._decisions) for agent in agents])
        self.decision_scores = np.array([agent._decision_scores[-1] if agent._decisions else 0.0
                                         for agent in agents], dtype=float)
        self.decision_lengths = np.array([agent._decision_lengths[-1] if agent._decisions else 0
                                          for agent in agents])

        # The brain weights of all the agents, stacked. Each brain gets views of its weights, thus
        # Agent.update_brain changes the stacks.
        self.brain_weights = {}
        for name in BRAIN_PARAMETERS:
            stack = np.stack([getattr(agent.brain, name) for agent in agents])
            self.brain_weights[name] = stack
            for k, agent in enumerate(agents):
                setattr(agent.brain, name, stack[k])
        self.build_search_tree()

    def update_brain(self):
        self._write_decisions()
        for agent in self.agents:
            agent.update_brain()
        self.has_decision[:] = False

    def new_day(self):
        self.food = np.maximum(self.food - FOOD_DECAY_OVERNIGHT, 0.0)

    def update(self, day_duration, action_duration=1):
        """One second for all the agents, as Agent.update. Returns the indices of the agents that decided
        a new action."""
        self.food = np.maximum(self.food - FOOD_DECAY_PER_DAY / day_duration, 0.0)
        time_out = (self.action_updates >= action_duration if action_duration is not None
                    else np.zeros(len(self.agents), dtype=bool))
        deciding = np.flatnonzero(~self.has_target | time_out)
        action_scores = np.zeros(len(self.agents))
        felled_by = {}  # Tree cut down in this iteration: the agent that cut it.
        if len(deciding):
            self._act(deciding, action_scores, felled_by)
        self._walk(felled_by)
        self.action_updates += 1

        scores = action_scores + STEP_SCORE
        self.total_scores += scores
        self.decision_scores[self.has_decision] += scores[self.has_decision]
        self.decision_lengths[self.has_decision] += 1
        return deciding

    def finish(self):
        """Write the state of the walk and of the score back in the agents."""
        self._write_decisions()
        for k, agent in enumerate(self.agents):
            agent.position = tuple(self.positions[k].tolist())
            agent.target = tuple(self.targets[k]) if self.has_target[k] else None
            agent._target_tree = int(self.target_trees[k]) if self.target_trees[k] >= 0 else None
            agent._action_updates = int(self.action_updates[k])
            agent.food = float(self.food[k])
            agent.walk_speed = float(self.walk_speeds[k])
            agent.slope = float(self.slopes[k])
            agent.total_score = float(self.total_scores[k])

    def _write_decisions(self):
        """Put the score and the length of the last decision of each agent in its lists."""
        for k in np.flatnonzero(self.has_decision):
            self.agents[k]._decision_scores[-1] = float(self.decision_scores[k])
            self.agents[k]._decision_lengths[-1] = int(self.decision_lengths[k])

    def _act(self, deciding, action_scores, felled_by):
        """Observe, decide and act for the deciding agents, in the list order.

        First all the agents observe the forest and use their brains together. Then they act one after
        the other. An agent that observed a tree that changed in this iteration, before its turn,
        observes and decides again at its turn.
        """
        forest, agents = self.forest, self.agents
        randoms = np.array([agents[k].rng.random() for k in deciding])
        indices, trees, counts = self._observe(self.positions[deciding])
        inputs, hidden, probabilities, actions = self._decide(deciding, indices, trees, counts, randoms)

        changed = set()  # Trees with fewer fruits or that fell in this iteration.
        for i, k in enumerate(deciding):
            agent = agents[k]
            agent_indices, agent_trees = indices[i, :counts[i]], trees[i, :counts[i]]
            decision = (inputs[i], hidden[i], probabilities[i])
            action = int(actions[i])
            if changed and not changed.isdisjoint(agent_indices.tolist()):
                one = deciding[i:i + 1]
                seen_indices, seen_trees, seen_counts = self._observe(self.positions[one])
                agent_inputs, agent_hidden, agent_probabilities, agent_actions = self._decide(
                    one, seen_indices, seen_trees, seen_counts, randoms[i:i + 1])
                agent_indices, agent_trees = seen_indices[0, :seen_counts[0]], seen_trees[0, :seen_counts[0]]
                decision = (agent_inputs[0], agent_hidden[0], agent_probabilities[0])
                action = int(agent_actions[0])

            agent.action_counts[action] += 1
            agent.action = action
            self.has_target[k] = False
            self.target_trees[k] = -1
            self.action_updates[k] = 0
            agent.action_tree = None
            food_collected, wood_moved = 0.0, 0.0
            if action < NEAREST_TREES_OBSERVED:
                tree = agent_indices[action]
                self.target_trees[k] = tree
                self.targets[k] = forest.positions[tree]
                self.has_target[k] = True
            elif action == MOVE_TO_SPAWN:
                self.targets[k] = self.spawns[k]
                self.has_target[k] = True
            elif action == COLLECT_FRUIT:
                tree = agent._near_tree(agent_indices, agent_trees[:, 1], lambda j: forest.ripe_fruits(j) >= 1)
                _, food_collected = forest.collect_fruits(tree, MAX_FOOD - float(self.food[k]))
                agent.action_tree = tree
                self.food[k] += food_collected
                agent.total_food += food_collected
                changed.add(int(tree))
            elif action == COLLECT_WOOD:
                tree = agent._near_tree(agent_indices, agent_trees[:, 1], lambda j: forest.trees["wood"][j] > 0.0)
                carried = min(agent.wood + forest.cut(tree), MAX_WOOD)
                agent.action_tree = tree
                wood_moved = carried - agent.wood
                agent.wood = carried
                changed.add(int(tree))
                felled_by[int(tree)] = k
            elif action == DROP_WOOD:
                wood_moved = agent.wood
                agent.house_wood += wood_moved
                agent.wood = 0.0

            agent.position = tuple(self.positions[k])
            agent.food = float(self.food[k])
            agent.action_amount = food_collected + wood_moved
            action_scores[k] += agent.score_action(action, agent_trees, food_collected, wood_moved)

            if self.has_decision[k]:
                agent._decision_scores[-1] = float(self.decision_scores[k])
                agent._decision_lengths[-1] = int(self.decision_lengths[k])
            agent._decisions.append(decision + (action,))
            agent._decision_scores.append(0.0)
            agent._decision_lengths.append(0)
            self.has_decision[k] = True
            self.decision_scores[k] = 0.0
            self.decision_lengths[k] = 0

    def _decide(self, deciding, indices, trees, counts, randoms):
        """Brain inputs, hidden values, action probabilities and actions of the deciding agents, as in
        Agent._act and Agent.decide_action."""
        forest, agents = self.forest, self.agents
        wood = np.array([agents[k].wood for k in deciding])
        food = self.food[deciding]
        spawn_distances = np.hypot(*(self.positions[deciding] - self.spawns[deciding]).T)

        # The brain gets the walking time to each tree in place of its distance, and to the spawn.
        speeds = self._speeds(deciding, food)
        timed_trees = trees.copy()
        rows, slots = np.nonzero(np.arange(NEAREST_TREES_OBSERVED) < counts[:, None])
        timed_trees[rows, slots, 1] = self.terrain.travel_times(
            self.positions[deciding][rows], forest.positions[indices[rows, slots]],
            speeds[rows])
        spawn_times = self.terrain.travel_times(self.positions[deciding], self.spawns[deciding], speeds)
        inputs = observations(timed_trees, counts, spawn_times, wood, food, MAX_TIME,
                              MAX_TREE_FOOD, MAX_TREE_WOOD, MAX_WOOD, MAX_FOOD)
        weights = [self.brain_weights[name][deciding] for name in BRAIN_PARAMETERS]
        hidden, scores = forward(*weights, inputs)

        # The distances are in increasing order, thus Agent._near_tree finds a tree if and only if a
        # usable tree is in reach.
        in_reach = ((np.arange(NEAREST_TREES_OBSERVED) < counts[:, None])
                    & (trees[:, :, 1] <= self.tree_detection_radii[deciding][:, None]))
        near_fruit_tree = (in_reach & (forest.fruits[indices] >= 1.0)).any(axis=1)
        near_tree = (in_reach & (forest.trees["wood"][indices] > 0.0)).any(axis=1)
        near_house = spawn_distances <= self.house_detection_radii[deciding]
        allowed = allowed_actions_many(counts, near_fruit_tree & (food < MAX_FOOD), near_tree,
                                       near_house & (wood > 0.0), wood, MAX_WOOD)
        actions, probabilities = choose(scores, allowed, randoms)
        return inputs, hidden, probabilities, actions

    def _observe(self, points):
        """Forest.observe for each point. Returns the indices (m, n) of the n nearest standing trees,
        their (species, distance, food, wood) (m, n, 4), and the number of trees of each point, with
        n = NEAREST_TREES_OBSERVED."""
        forest, n, m = self.forest, NEAREST_TREES_OBSERVED, len(points)
        indices = np.zeros((m, n), dtype=int)
        trees = np.zeros((m, n, 4))
        counts = np.zeros(m, dtype=int)
        count = min(4 * n, len(self._search_indices))
        if count == 0:
            return indices, trees, counts
        distances, found = self._search_tree.query(points, k=count)
        distances = distances.reshape(m, count)
        found = self._search_indices[found.reshape(m, count)]
        standing = forest.standing[found]
        standing_counts = standing.sum(axis=1)
        complete = (standing_counts >= n) | (count == len(self._search_indices))
        if not complete.all():
            self.build_search_tree()
            indices[~complete], trees[~complete], counts[~complete] = self._observe(points[~complete])

        # Keep the first n standing trees of each point.
        rank = np.cumsum(standing, axis=1) - 1
        rows, columns = np.nonzero(standing & (rank < n) & complete[:, None])
        slots = rank[rows, columns]
        kept = found[rows, columns]
        indices[rows, slots] = kept
        trees[rows, slots, 0] = forest.trees["species"][kept]
        trees[rows, slots, 1] = distances[rows, columns]
        trees[rows, slots, 2] = np.floor(forest.fruits[kept]) * forest.trees["food_per_fruit"][kept]
        trees[rows, slots, 3] = forest.trees["wood"][kept]
        counts[complete] = np.minimum(standing_counts[complete], n)
        return indices, trees, counts

    def build_search_tree(self):
        """k-d tree of the standing trees, as in Forest. Call it when the forest gets new trees."""
        self._search_indices = np.flatnonzero(self.forest.standing)
        self._search_tree = cKDTree(self.forest.positions[self._search_indices])

    def _speeds(self, chosen, food):
        """Walking speeds on flat ground of the chosen agents, that have food, as Agent.speed."""
        low, high = self.min_speeds[chosen], self.max_speeds[chosen]
        return low + (high - low) * (food / MAX_FOOD)

    def _walk(self, felled_by):
        """Agent._walk for all the agents."""
        trees = self.target_trees
        target_fell = self.has_target & (trees >= 0) & ~self.forest.standing[np.maximum(trees, 0)]
        # An agent before the agent that cut its target tree walked before the tree fell.
        for tree, cutter in felled_by.items():
            before = np.flatnonzero(target_fell & (trees == tree))
            target_fell[before[before < cutter]] = False
        self.has_target &= ~target_fell

        moving = np.flatnonzero(self.has_target)
        delta = self.targets[moving] - self.positions[moving]
        lengths = np.hypot(delta[:, 0], delta[:, 1])
        speeds, slopes = self.terrain.walk_speeds(self.positions[moving], self.targets[moving],
                                                  self._speeds(moving, self.food[moving]))
        self.walk_speeds[:] = 0.0
        self.slopes[:] = 0.0
        self.walk_speeds[moving] = speeds
        self.slopes[moving] = slopes
        arrive = lengths <= speeds
        walk = ~arrive
        self.positions[moving[arrive]] = self.targets[moving[arrive]]
        step = speeds[walk] / lengths[walk]
        self.positions[moving[walk]] = self.positions[moving[walk]] + delta[walk] * step[:, None]
        self.has_target[moving[arrive]] = False
