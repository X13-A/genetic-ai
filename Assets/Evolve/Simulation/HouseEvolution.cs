using System;
using System.Collections.Generic;
using Evolve.Core;
using Evolve.Genetics;
using Evolve.Housing;
using Evolve.Wind;
using Random = Unity.Mathematics.Random;

namespace Evolve.Simulation
{
    /// <summary>Evolves houses that resist the wind.</summary>
    public sealed class HouseEvolution : IDisposable
    {
        private readonly HouseSettings _house;
        private readonly WindSettings _wind;
        private readonly GeneticAlgorithm<HouseEvaluation> _algorithm;

        public HouseEvolution(HouseSettings houseSettings, WindSettings windSettings, GaSettings gaSettings)
        {
            _house = houseSettings.Clone();
            _wind = windSettings.Clone();
            _algorithm = new GeneticAlgorithm<HouseEvaluation>(gaSettings, CreateGenome, CreateEvaluator);
            Report = CreateReport();
        }

        public int Generation => _algorithm.Generation;

        public int GenomeLength => _house.GenomeLength;

        /// <summary>Current population, sorted by descending fitness.</summary>
        public IReadOnlyList<Individual<HouseEvaluation>> Population => _algorithm.Population;

        public Individual<HouseEvaluation> Best => _algorithm.Best;

        public GenerationReport Report { get; private set; }

        public void Step()
        {
            _algorithm.Step();
            Report = CreateReport();
        }

        public void Dispose() => _algorithm.Dispose();

        private Genome CreateGenome(ref Random rng) => InitialGenomes.Create(_house, ref rng);

        private IGenomeEvaluator<HouseEvaluation> CreateEvaluator() => new HouseGenomeEvaluator(_house, _wind);

        private GenerationReport CreateReport()
        {
            int habitable = 0;
            int valid = 0;
            foreach (var individual in _algorithm.Population)
            {
                if (individual.Evaluation.IsHabitable)
                    habitable++;
                if (individual.Evaluation.IsValid)
                    valid++;
            }
            return new GenerationReport(_algorithm.Stats, habitable, valid);
        }
    }
}
