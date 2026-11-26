using Evolve.Core;
using Random = Unity.Mathematics.Random;

namespace Evolve.Genetics.Tests
{
    internal readonly struct TestEvaluation : IEvaluation
    {
        public TestEvaluation(float fitness)
        {
            Fitness = fitness;
        }

        public float Fitness { get; }
    }

    /// <summary>Test evaluator. The fitness is the mean value of the genes.</summary>
    internal sealed class MeanGeneEvaluator : IGenomeEvaluator<TestEvaluation>
    {
        public TestEvaluation Evaluate(Genome genome)
        {
            float sum = 0f;
            foreach (float weight in genome.Weights)
                sum += weight;
            return new TestEvaluation(sum / genome.Length);
        }
    }

    internal static class TestProblem
    {
        public const int GenomeLength = 64;

        public static Genome RandomGenome(ref Random rng)
        {
            var weights = new float[GenomeLength];
            for (int i = 0; i < weights.Length; i++)
                weights[i] = rng.NextFloat(Genome.MinWeight, Genome.MaxWeight);
            return new Genome(weights);
        }

        public static GeneticAlgorithm<TestEvaluation> CreateAlgorithm(int seed)
        {
            var settings = new GaSettings { seed = seed, populationSize = 12 };
            return new GeneticAlgorithm<TestEvaluation>(settings, RandomGenome, () => new MeanGeneEvaluator());
        }
    }
}
