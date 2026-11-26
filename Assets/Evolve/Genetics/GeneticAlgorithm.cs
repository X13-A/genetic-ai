using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Evolve.Core;
using Unity.Mathematics;
using Random = Unity.Mathematics.Random;

namespace Evolve.Genetics
{
    /// <summary>Evolves a population of genomes, one generation at a time.</summary>
    /// <remarks>Two runs with the same seed give the same result.</remarks>
    public sealed class GeneticAlgorithm<TEvaluation> : IDisposable
        where TEvaluation : struct, IEvaluation
    {
        private static readonly Comparison<Individual<TEvaluation>> ByFitnessDescending = (a, b) => b.Fitness.CompareTo(a.Fitness);

        private readonly GaSettings _settings;
        private readonly ThreadLocal<IGenomeEvaluator<TEvaluation>> _evaluators;
        private Random _rng;
        private Individual<TEvaluation>[] _population;

        /// <param name="createGenome">Creates each genome of the initial population.</param>
        /// <param name="createEvaluator">Creates the evaluator of one worker thread.</param>
        public GeneticAlgorithm(GaSettings settings, GenomeGenerator createGenome, Func<IGenomeEvaluator<TEvaluation>> createEvaluator)
        {
            if (settings == null) throw new ArgumentNullException(nameof(settings));
            if (createGenome == null) throw new ArgumentNullException(nameof(createGenome));
            if (createEvaluator == null) throw new ArgumentNullException(nameof(createEvaluator));
            if (settings.populationSize < 2) throw new ArgumentOutOfRangeException(nameof(settings), "Population size must be at least 2.");
            if (settings.tournamentSize < 1) throw new ArgumentOutOfRangeException(nameof(settings), "Tournament size must be at least 1.");

            _settings = settings.Clone();
            _evaluators = new ThreadLocal<IGenomeEvaluator<TEvaluation>>(createEvaluator);
            _rng = new Random(math.max(1u, (uint)settings.seed));

            _population = new Individual<TEvaluation>[settings.populationSize];
            for (int i = 0; i < _population.Length; i++)
                _population[i] = new Individual<TEvaluation>(createGenome(ref _rng));

            EvaluateFrom(0);
            Commit();
        }

        public int Generation { get; private set; }

        /// <summary>Current population, sorted by descending fitness.</summary>
        public IReadOnlyList<Individual<TEvaluation>> Population => _population;

        public Individual<TEvaluation> Best => _population[0];

        public GenerationStats Stats { get; private set; }

        public void Step()
        {
            var next = new Individual<TEvaluation>[_population.Length];
            int elites = math.clamp(_settings.eliteCount, 0, next.Length);
            Array.Copy(_population, next, elites);

            for (int i = elites; i < next.Length; i++)
                next[i] = new Individual<TEvaluation>(Breed());

            _population = next;
            EvaluateFrom(elites);
            Generation++;
            Commit();
        }

        public void Dispose() => _evaluators.Dispose();

        private Genome Breed()
        {
            var first = SelectParent().Genome;
            var second = SelectParent().Genome;
            var genes = new float[first.Length];
            GeneticOperators.Crossover(first.Weights, second.Weights, genes, _settings.blendAlpha, ref _rng);
            GeneticOperators.Mutate(genes, _settings.mutationRate, _settings.mutationSigma, ref _rng);
            return new Genome(genes);
        }

        private Individual<TEvaluation> SelectParent()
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

        private void EvaluateFrom(int start)
        {
            Parallel.For(start, _population.Length, i =>
            {
                var individual = _population[i];
                individual.Evaluation = _evaluators.Value.Evaluate(individual.Genome);
            });
        }

        private void Commit()
        {
            Array.Sort(_population, ByFitnessDescending);

            float sum = 0f;
            foreach (var individual in _population)
                sum += individual.Fitness;
            Stats = new GenerationStats(Generation, _population[0].Fitness, sum / _population.Length);
        }
    }
}
