using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Evolve
{
    /// <summary>Evolves houses that resist the wind, without the island. The evaluation uses all the processor cores.</summary>
    public sealed class HouseEvolution : IDisposable
    {
        private readonly HouseSettings _house;
        private readonly GeneticAlgorithm _algorithm;
        private readonly ThreadLocal<HouseEvaluator> _evaluators;

        public HouseEvolution(HouseSettings houseSettings, WindSettings windSettings, GaSettings gaSettings)
        {
            _house = houseSettings.Clone();
            var wind = windSettings.Clone();
            _evaluators = new ThreadLocal<HouseEvaluator>(() => new HouseEvaluator(_house, wind));
            _algorithm = new GeneticAlgorithm(gaSettings, _house);
            Evaluate();
        }

        public int Generation => _algorithm.Generation;

        public int GenomeLength => _house.GenomeLength;

        /// <summary>Current population, sorted by descending fitness.</summary>
        public IReadOnlyList<Individual> Population => _algorithm.Population;

        public Individual Best => _algorithm.Best;

        public GenerationStats Stats => _algorithm.Stats;

        public void Step()
        {
            _algorithm.Step();
            Evaluate();
        }

        public void Dispose() => _evaluators.Dispose();

        private void Evaluate()
        {
            var population = _algorithm.Population;
            Parallel.For(0, population.Count, i => _evaluators.Value.Evaluate(population[i]));
            _algorithm.Rank();
        }
    }
}
