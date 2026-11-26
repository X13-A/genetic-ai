using System;
using Evolve.Core;
using Unity.Mathematics;
using Random = Unity.Mathematics.Random;

namespace Evolve.Genetics
{
    public static class GeneticOperators
    {
        /// <summary>Mixes the genes of two parents to make a child.</summary>
        public static void Crossover(ReadOnlySpan<float> a, ReadOnlySpan<float> b, Span<float> child, float alpha, ref Random rng)
        {
            if (a.Length != b.Length || child.Length != a.Length)
                throw new ArgumentException("Parents and child have different lengths.");

            for (int i = 0; i < child.Length; i++)
            {
                float lo = math.min(a[i], b[i]);
                float hi = math.max(a[i], b[i]);
                float extension = alpha * (hi - lo);
                child[i] = math.clamp(rng.NextFloat(lo - extension, hi + extension), Genome.MinWeight, Genome.MaxWeight);
            }
        }

        /// <summary>Changes some genes by a small random amount.</summary>
        /// <param name="rate">Probability that a gene changes.</param>
        /// <param name="sigma">Standard deviation of a change.</param>
        public static void Mutate(Span<float> genes, float rate, float sigma, ref Random rng)
        {
            for (int i = 0; i < genes.Length; i++)
            {
                if (rng.NextFloat() < rate)
                    genes[i] = math.clamp(genes[i] + sigma * rng.NextGaussian(), Genome.MinWeight, Genome.MaxWeight);
            }
        }
    }
}
