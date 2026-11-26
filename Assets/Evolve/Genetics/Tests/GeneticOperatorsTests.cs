using System;
using Evolve.Core;
using NUnit.Framework;
using Random = Unity.Mathematics.Random;

namespace Evolve.Genetics.Tests
{
    public sealed class GeneticOperatorsTests
    {
        [Test]
        public void Crossover_OfIdenticalParents_IsIdentical()
        {
            var rng = new Random(7);
            var parent = TestProblem.RandomGenome(ref rng);
            var child = new float[parent.Length];

            GeneticOperators.Crossover(parent.Weights, parent.Weights, child, 0.5f, ref rng);

            for (int i = 0; i < parent.Length; i++)
                Assert.That(child[i], Is.EqualTo(parent[i]));
        }

        [Test]
        public void Crossover_GenesStayInExtendedParentInterval()
        {
            const float alpha = 0.5f;
            var rng = new Random(11);
            var a = TestProblem.RandomGenome(ref rng);
            var b = TestProblem.RandomGenome(ref rng);
            var child = new float[a.Length];

            GeneticOperators.Crossover(a.Weights, b.Weights, child, alpha, ref rng);

            for (int i = 0; i < child.Length; i++)
            {
                float lo = Math.Min(a[i], b[i]);
                float hi = Math.Max(a[i], b[i]);
                float extension = alpha * (hi - lo);
                Assert.That(child[i], Is.InRange(lo - extension - 1e-6f, hi + extension + 1e-6f));
            }
        }

        [Test]
        public void Mutate_KeepsWeightsInRange()
        {
            var rng = new Random(3);
            var genes = new float[TestProblem.GenomeLength];
            Array.Fill(genes, Genome.MaxWeight);

            GeneticOperators.Mutate(genes, 1f, 10f, ref rng);

            foreach (float weight in genes)
                Assert.That(weight, Is.InRange(Genome.MinWeight, Genome.MaxWeight));
        }
    }
}
