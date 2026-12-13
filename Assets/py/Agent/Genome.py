from SpawnPreferences import MUTATION_SIGMA as SPAWN_MUTATION_SIGMA, SpawnPreferences
from House import House
from Brain import Brain


class Genome:
    """Genes of an agent: its spawn preferences, its house and the brain of its birth."""

    def __init__(self, spawn_prefs: SpawnPreferences, house: House, brain: Brain):
        self.spawn_prefs = spawn_prefs
        self.house = house
        self.brain = brain

    @staticmethod
    def init_random(rng):
        return Genome(SpawnPreferences.init_random(rng), House.blobs(rng), Brain.init_random(rng))

    def mutate(self, rng, sigma=SPAWN_MUTATION_SIGMA):
        """sigma is the mutation of the spawn preferences. The house and the brain use their own defaults."""
        return Genome(self.spawn_prefs.mutate(rng, sigma), self.house.mutate(rng), self.brain.mutate(rng))

    @staticmethod
    def crossover(a, b, rng):
        return Genome(SpawnPreferences.crossover(a.spawn_prefs, b.spawn_prefs, rng),
                      House.crossover(a.house, b.house, rng),
                      Brain.crossover(a.brain, b.brain, rng))
