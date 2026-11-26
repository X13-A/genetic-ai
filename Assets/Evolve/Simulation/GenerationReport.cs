using Evolve.Genetics;

namespace Evolve.Simulation
{
    /// <summary>Statistics of one generation of houses.</summary>
    public readonly struct GenerationReport
    {
        public GenerationReport(GenerationStats stats, int habitableCount, int validCount)
        {
            Generation = stats.Generation;
            BestFitness = stats.BestFitness;
            MeanFitness = stats.MeanFitness;
            HabitableCount = habitableCount;
            ValidCount = validCount;
        }

        public int Generation { get; }

        public float BestFitness { get; }

        public float MeanFitness { get; }

        public int HabitableCount { get; }

        /// <summary>Houses that are habitable and within the material budget.</summary>
        public int ValidCount { get; }
    }
}
