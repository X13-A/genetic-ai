using System;
using System.Collections.Generic;
using Unity.Mathematics;
using Random = Unity.Mathematics.Random;

namespace Evolve
{
    /// <summary>Evolves a population of houses, one generation at a time.</summary>
    /// <remarks>
    /// For each generation, set the fitness of each individual, then call <see cref="Rank"/>, then <see cref="Step"/>.
    /// Two runs with the same seed and the same fitness values give the same result.
    /// </remarks>
    public sealed class GeneticAlgorithm
    {
        private static readonly Comparison<Individual> ByFitnessDescending = (a, b) => b.Fitness.CompareTo(a.Fitness);

        private readonly GaSettings _settings;
        private Random _rng;
        private Individual[] _population;

        public GeneticAlgorithm(GaSettings settings, HouseSettings house)
        {
            if (settings == null) throw new ArgumentNullException(nameof(settings));
            if (house == null) throw new ArgumentNullException(nameof(house));
            if (settings.populationSize < 2) throw new ArgumentOutOfRangeException(nameof(settings), "Population size must be at least 2.");
            if (settings.tournamentSize < 1) throw new ArgumentOutOfRangeException(nameof(settings), "Tournament size must be at least 1.");

            _settings = settings.Clone();
            _rng = new Random(math.max(1u, (uint)settings.seed));

            _population = new Individual[settings.populationSize];
            for (int i = 0; i < _population.Length; i++)
                _population[i] = new Individual(InitialGenomes.Create(house, ref _rng));
        }

        public int Generation { get; private set; }

        /// <summary>Current population. After <see cref="Rank"/>, it is sorted by descending fitness.</summary>
        public IReadOnlyList<Individual> Population => _population;

        public Individual Best => _population[0];

        /// <summary>Statistics of the last call to <see cref="Rank"/>.</summary>
        public GenerationStats Stats { get; private set; }

        /// <summary>Sorts the population by fitness. Call it when all the individuals have an evaluation.</summary>
        public void Rank()
        {
            Array.Sort(_population, ByFitnessDescending);

            float sum = 0f;
            foreach (var individual in _population)
                sum += individual.Fitness;
            Stats = new GenerationStats(Generation, _population[0].Fitness, sum / _population.Length);
        }

        /// <summary>Replaces the population with the next generation. Call <see cref="Rank"/> first.</summary>
        public void Step()
        {
            var next = new Individual[_population.Length];
            int elites = math.clamp(_settings.eliteCount, 0, next.Length);
            Array.Copy(_population, next, elites);

            for (int i = elites; i < next.Length; i++)
                next[i] = new Individual(Breed());

            _population = next;
            Generation++;
        }

        private Genome Breed()
        {
            var first = SelectParent().Genome;
            var second = SelectParent().Genome;
            var genes = new bool[first.Length];
            float rate = _settings.mutationRate > 0f ? _settings.mutationRate : 1f / genes.Length;
            GeneticOperators.Crossover(first.Genes, second.Genes, genes, ref _rng);
            GeneticOperators.Mutate(genes, rate, ref _rng);
            return new Genome(genes);
        }

        /// <summary>Picks random candidates and returns the best of them.</summary>
        private Individual SelectParent()
        {
            var winner = _population[_rng.NextInt(_population.Length)];
            for (int i = 1; i < _settings.tournamentSize; i++)
            {
                var candidate = _population[_rng.NextInt(_population.Length)];
                if (candidate.Fitness > winner.Fitness)
                    winner = candidate;
            }
            return winner;
        }
    }
}
