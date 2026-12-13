using Random = Unity.Mathematics.Random;

namespace Evolve.Tests
{
    /// <summary>Test problem for the genetic algorithm. The fitness is the fraction of genes that are on.</summary>
    internal static class TestProblem
    {
        public const int GenomeLength = 64;

        public static Genome RandomGenome(ref Random rng)
        {
            var genes = new bool[GenomeLength];
            for (int i = 0; i < genes.Length; i++)
                genes[i] = rng.NextBool();
            return new Genome(genes);
        }

        /// <summary>Creates an algorithm with an evaluated and ranked population.</summary>
        public static GeneticAlgorithm CreateAlgorithm(int seed)
        {
            var settings = new GaSettings { seed = seed, populationSize = 12, eliteCount = 2 };
            var algorithm = new GeneticAlgorithm(settings, new HouseSettings());
            Evaluate(algorithm);
            return algorithm;
        }

        public static void Step(GeneticAlgorithm algorithm)
        {
            algorithm.Step();
            Evaluate(algorithm);
        }

        private static void Evaluate(GeneticAlgorithm algorithm)
        {
            foreach (var individual in algorithm.Population)
            {
                int on = 0;
                foreach (bool gene in individual.Genome.Genes)
                {
                    if (gene)
                        on++;
                }
                individual.Fitness = (float)on / individual.Genome.Length;
            }
            algorithm.Rank();
        }
    }
}
