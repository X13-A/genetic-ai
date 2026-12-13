using System;
using Random = Unity.Mathematics.Random;

namespace Evolve
{
    public static class GeneticOperators
    {
        /// <summary>Makes a child. Each gene comes from one of the two parents, at random.</summary>
        public static void Crossover(ReadOnlySpan<bool> a, ReadOnlySpan<bool> b, Span<bool> child, ref Random rng)
        {
            if (a.Length != b.Length || child.Length != a.Length)
                throw new ArgumentException("Parents and child have different lengths.");

            for (int i = 0; i < child.Length; i++)
                child[i] = rng.NextBool() ? a[i] : b[i];
        }

        /// <summary>Flips each gene with the probability <paramref name="rate"/>.</summary>
        public static void Mutate(Span<bool> genes, float rate, ref Random rng)
        {
            for (int i = 0; i < genes.Length; i++)
            {
                if (rng.NextFloat() < rate)
                    genes[i] = !genes[i];
            }
        }
    }
}
