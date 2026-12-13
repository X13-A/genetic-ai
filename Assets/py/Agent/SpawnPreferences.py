# Spawn genome: the place on the island that an agent prefers.
import numpy as np
from scipy import ndimage

FEATURES = ("altitude", "slope", "wind_mean", "coast_distance")
FEATURE_BLUR = 6.0     # Standard deviation of the blur of the feature maps, in pixels.
MUTATION_SIGMA = 0.05  # Standard deviation of the noise on the targets and the weights.


def build_features(height, slope, wind_mean, island_mask, blur=FEATURE_BLUR):
    """Returns the feature maps (F, H, W) in [0, 1] and the island mask (H, W) as bool.

    The inputs are (H, W) arrays in [0, 1]. The blur makes the score change slowly, thus a small
    mutation moves the spawn a small distance.
    """
    inside = np.asarray(island_mask) > 0.5
    coast = ndimage.distance_transform_edt(inside)
    coast /= max(coast.max(), 1.0)

    maps = (height, slope, wind_mean, coast)
    features = np.stack([ndimage.gaussian_filter(np.asarray(m, dtype=np.float32), blur) for m in maps])
    return np.clip(features, 0.0, 1.0).astype(np.float32), inside


class SpawnPreferences:
    """Target value and weight of each feature. The spawn is the island pixel nearest to the targets.

    score(p) = -sum_i weights[i] * (features[i, p] - targets[i])^2
    """

    def __init__(self, targets, weights):
        self.targets = np.clip(np.asarray(targets, dtype=np.float32), 0.0, 1.0)
        self.weights = _normalized(np.asarray(weights, dtype=np.float32))

    @staticmethod
    def init_random(rng):
        return SpawnPreferences(rng.random(len(FEATURES)), rng.random(len(FEATURES)))

    def score(self, features):
        """Returns the score of each pixel, (H, W)."""
        diff = features - self.targets[:, None, None]
        return -np.tensordot(self.weights, diff * diff, axes=1)

    def spawn(self, features, inside):
        """Returns the (x, y) pixel of the island with the highest score."""
        score = self.score(features)
        score[~inside] = -np.inf
        y, x = np.unravel_index(np.argmax(score), score.shape)
        return int(x), int(y)

    def mutate(self, rng, sigma=MUTATION_SIGMA):
        targets = self.targets + rng.normal(0.0, sigma, self.targets.shape)
        weights = self.weights + rng.normal(0.0, sigma, self.weights.shape)
        return SpawnPreferences(targets, weights)

    @staticmethod
    def crossover(a, b, rng):
        """Each feature comes from one parent: its target and its weight together."""
        from_a = rng.random(len(FEATURES)) < 0.5
        return SpawnPreferences(np.where(from_a, a.targets, b.targets), np.where(from_a, a.weights, b.weights))

    def __repr__(self):
        parts = (f"{name}: target {t:.2f}, weight {w:.2f}" for name, t, w in zip(FEATURES, self.targets, self.weights))
        return "SpawnPreferences(" + "; ".join(parts) + ")"


def _normalized(weights):
    """Only the ratios of the weights change the spawn, thus the weights are positive and their sum is 1."""
    weights = np.maximum(weights, 0.0)
    total = weights.sum()
    if total <= 0.0:
        return np.full_like(weights, 1.0 / len(weights))
    return weights / total
