# Code of the agent's brain, which is the part that decides what to do based on
# Env inputs :
# The NEAREST_TREES_OBSERVED closest trees (type, walking time, food of the fruits, quantity of wood)
# The spawn point (distance)
# Quantity of wood in the inventory
# Food of the agent

# Actions are :
# Move towards one of the NEAREST_TREES_OBSERVED closest trees
# Move towards the spawn point
# Collect fruit (possible only if the agent is close enough to a tree with fruits)
# Cut a tree and collect its wood (possible only if the agent is close enough to a tree with wood and its
# inventory is not full)
# Drop all the wood in the house (possible only if the agent is close enough to the house and carries wood)
import numpy as np

TREE_TYPES = 6
NEAREST_TREES_OBSERVED = 8
HIDDEN_SIZE = 16
MUTATION_SIGMA = 0.1  # Standard deviation of the noise on a mutated parameter.
MUTATION_RATE = 0.1   # Probability that a parameter mutates.

# Inputs of each tree: its type as one-hot, the walking time to it, the food of its fruits and its wood.
TREE_INPUTS = tuple(f"type_{t}" for t in range(TREE_TYPES)) + ("time", "food", "wood")

INPUTS = tuple(f"tree_{k}_{name}" for k in range(NEAREST_TREES_OBSERVED)
               for name in TREE_INPUTS) + (
    "spawn_time",
    "wood",
    "food",
)

ACTIONS = tuple(f"move_to_tree_{k}" for k in range(NEAREST_TREES_OBSERVED)) + (
    "move_to_spawn",
    "collect_fruit",
    "collect_wood",
    "drop_wood",
)

# Index of each action in ACTIONS. Move to the tree k of the list is the action k.
MOVE_TO_SPAWN = NEAREST_TREES_OBSERVED
COLLECT_FRUIT = NEAREST_TREES_OBSERVED + 1
COLLECT_WOOD = NEAREST_TREES_OBSERVED + 2
DROP_WOOD = NEAREST_TREES_OBSERVED + 3


def observation(trees, spawn_time, wood, food,
                max_time, max_tree_food, max_tree_wood, max_wood, max_food):
    """Returns the inputs of the brain, each in [0, 1].

    trees is an (n, 4) array of (type, walking time, food, wood), with the nearest tree first. Only the
    first NEAREST_TREES_OBSERVED trees are used. An empty slot has no type, the maximum time, no food
    and no wood.
    """
    trees = trees[:NEAREST_TREES_OBSERVED]
    padded = np.zeros((1, NEAREST_TREES_OBSERVED, 4))
    padded[0, :len(trees)] = trees
    return observations(padded, np.array([len(trees)]), np.array([spawn_time]), np.array([wood]),
                        np.array([food]), max_time, max_tree_food, max_tree_wood, max_wood,
                        max_food)[0]


def observations(trees, counts, spawn_times, wood, food,
                 max_time, max_tree_food, max_tree_wood, max_wood, max_food):
    """observation for m agents together. Returns the (m, len(INPUTS)) inputs.

    trees is (m, NEAREST_TREES_OBSERVED, 4). Only the first counts[k] trees of agent k are used. The
    other arguments are arrays of m values.
    """
    m = len(counts)
    filled = np.arange(NEAREST_TREES_OBSERVED) < np.asarray(counts)[:, None]
    slots = np.zeros((m, NEAREST_TREES_OBSERVED, len(TREE_INPUTS)), dtype=np.float32)
    slots[~filled, TREE_TYPES] = 1.0
    rows, slots_used = np.nonzero(filled)
    used = trees[rows, slots_used]
    slots[rows, slots_used, used[:, 0].astype(int)] = 1.0
    slots[rows, slots_used, TREE_TYPES:] = used[:, 1:] / (max_time, max_tree_food, max_tree_wood)
    others = np.column_stack([np.asarray(spawn_times) / max_time, np.asarray(wood) / max_wood,
                              np.asarray(food) / max_food])
    inputs = np.concatenate([slots.reshape(m, -1), others], axis=1)
    return np.clip(inputs, 0.0, 1.0).astype(np.float32)


def forward(hidden_weights, hidden_biases, output_weights, output_biases, inputs):
    """Returns the hidden values (m, H) and the action scores (m, len(ACTIONS)) of m brains.

    The weights are the weights of the m brains, stacked on a first axis. inputs is (m, len(INPUTS)).
    """
    hidden = np.tanh(np.matmul(hidden_weights, inputs[:, :, None])[:, :, 0] + hidden_biases)
    scores = np.matmul(output_weights, hidden[:, :, None])[:, :, 0] + output_biases
    return hidden, scores


def choose(scores, allowed, randoms):
    """Draws one allowed action for each row, with the softmax probabilities of the scores.

    scores and allowed are (m, len(ACTIONS)). randoms are m values in [0, 1). Returns the actions and
    the probabilities (m, len(ACTIONS)).
    """
    scores = np.where(allowed, scores, -np.inf)
    probabilities = np.exp(scores - scores.max(axis=1, keepdims=True))
    probabilities /= probabilities.sum(axis=1, keepdims=True)
    cumulative = np.cumsum(probabilities, axis=1)
    # Count the values that are not larger than the draw. It skips the actions with a probability of 0.
    actions = (cumulative <= (np.asarray(randoms) * cumulative[:, -1])[:, None]).sum(axis=1)
    return actions, probabilities


def allowed_actions(tree_count, near_fruit_tree, near_tree, near_house, wood, max_wood):
    """Returns the actions that the agent can do now, as an array of bool.

    tree_count is the number of trees in the list. The agent cannot move to an empty slot.
    The agent cannot collect wood when it carries max_wood wood.
    """
    return allowed_actions_many(np.array([tree_count]), np.array([near_fruit_tree]), np.array([near_tree]),
                                np.array([near_house]), np.array([wood]), max_wood)[0]


def allowed_actions_many(tree_counts, near_fruit_tree, near_tree, near_house, wood, max_wood):
    """allowed_actions for m agents together. The arguments are arrays of m values. Returns (m, len(ACTIONS))."""
    allowed = np.ones((len(tree_counts), len(ACTIONS)), dtype=bool)
    allowed[:, :NEAREST_TREES_OBSERVED] = np.arange(NEAREST_TREES_OBSERVED) < tree_counts[:, None]
    allowed[:, COLLECT_FRUIT] = near_fruit_tree
    allowed[:, COLLECT_WOOD] = near_tree & (wood < max_wood)
    allowed[:, DROP_WOOD] = near_house
    return allowed


class Brain:
    """Neural network with one hidden layer: inputs -> tanh -> one score for each action.

    sample draws an allowed action with the softmax probabilities of the scores.
    """

    def __init__(self, hidden_weights, hidden_biases, output_weights, output_biases):
        self.hidden_weights = np.asarray(hidden_weights, dtype=np.float32)   # (H, len(INPUTS))
        self.hidden_biases = np.asarray(hidden_biases, dtype=np.float32)     # (H,)
        self.output_weights = np.asarray(output_weights, dtype=np.float32)   # (len(ACTIONS), H)
        self.output_biases = np.asarray(output_biases, dtype=np.float32)     # (len(ACTIONS),)

    @property
    def hidden_size(self):
        return len(self.hidden_biases)

    @staticmethod
    def init_random(rng, hidden_size=HIDDEN_SIZE):
        """The weights of each layer have a standard deviation of 1 / sqrt(inputs of the layer)."""
        return Brain(
            rng.normal(0.0, 1.0 / np.sqrt(len(INPUTS)), (hidden_size, len(INPUTS))),
            np.zeros(hidden_size),
            rng.normal(0.0, 1.0 / np.sqrt(hidden_size), (len(ACTIONS), hidden_size)),
            np.zeros(len(ACTIONS)),
        )

    def copy(self):
        return Brain(self.hidden_weights.copy(), self.hidden_biases.copy(),
                     self.output_weights.copy(), self.output_biases.copy())

    def sample(self, inputs, allowed, rng):
        """Draws an allowed action with the softmax probabilities of the scores.

        Returns the index of the action in ACTIONS, and the decision data that log_prob_gradient needs.
        """
        hidden, scores = forward(self.hidden_weights[None], self.hidden_biases[None],
                                 self.output_weights[None], self.output_biases[None], inputs[None])
        actions, probabilities = choose(scores, allowed[None], [rng.random()])
        action = int(actions[0])
        return action, (inputs, hidden[0], probabilities[0], action)

    def log_prob_gradient(self, decisions, weights):
        """Returns sum_k weights[k] * gradient of log(probability of the action of decision k), for each
        parameter, in the order hidden_weights, hidden_biases, output_weights, output_biases.

        decisions is a list of the decision data of sample.
        """
        inputs, hidden, probabilities, actions = zip(*decisions)
        inputs, hidden = np.array(inputs), np.array(hidden)
        d_scores = -np.array(probabilities)
        d_scores[np.arange(len(actions)), actions] += 1.0
        d_hidden = (d_scores @ self.output_weights) * (1.0 - hidden * hidden)
        d_scores *= weights[:, None]
        d_hidden *= weights[:, None]
        return d_hidden.T @ inputs, d_hidden.sum(axis=0), d_scores.T @ hidden, d_scores.sum(axis=0)

    def add(self, gradient, scale):
        """Adds scale * gradient to the parameters. gradient is in the order of log_prob_gradient."""
        self.hidden_weights += scale * gradient[0]
        self.hidden_biases += scale * gradient[1]
        self.output_weights += scale * gradient[2]
        self.output_biases += scale * gradient[3]

    def mutate(self, rng, sigma=MUTATION_SIGMA, rate=MUTATION_RATE):
        """Adds a Gaussian noise of standard deviation sigma to each parameter, with the probability rate."""
        def noisy(values):
            noise = rng.normal(0.0, sigma, values.shape) * (rng.random(values.shape) < rate)
            return values + noise

        return Brain(noisy(self.hidden_weights), noisy(self.hidden_biases),
                     noisy(self.output_weights), noisy(self.output_biases))

    @staticmethod
    def crossover(a, b, rng):
        """Each hidden neuron comes from one parent, with its input weights, its bias and its output weights.

        A neuron stays whole, thus it keeps the function that it has in its parent.
        """
        from_a = rng.random(a.hidden_size) < 0.5
        return Brain(
            np.where(from_a[:, None], a.hidden_weights, b.hidden_weights),
            np.where(from_a, a.hidden_biases, b.hidden_biases),
            np.where(from_a[None, :], a.output_weights, b.output_weights),
            np.where(rng.random() < 0.5, a.output_biases, b.output_biases),
        )

    def __repr__(self):
        return f"Brain({len(INPUTS)} inputs, {self.hidden_size} hidden, {len(ACTIONS)} actions)"
