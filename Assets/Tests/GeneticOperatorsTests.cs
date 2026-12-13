using NUnit.Framework;
using Random = Unity.Mathematics.Random;

namespace Evolve.Tests
{
    public sealed class GeneticOperatorsTests
    {
        [Test]
        public void Crossover_KeepsTheGenesThatBothParentsShare()
        {
            var rng = new Random(11);
            var a = TestProblem.RandomGenome(ref rng);
            var b = TestProblem.RandomGenome(ref rng);
            var child = new bool[a.Length];

            GeneticOperators.Crossover(a.Genes, b.Genes, child, ref rng);

            for (int i = 0; i < child.Length; i++)
            {
                if (a[i] == b[i])
                    Assert.That(child[i], Is.EqualTo(a[i]));
            }
        }

        [Test]
        public void Crossover_TakesGenesFromBothParents()
        {
            var rng = new Random(5);
            var a = new bool[TestProblem.GenomeLength];
            var b = new bool[TestProblem.GenomeLength];
            System.Array.Fill(a, true);
            var child = new bool[a.Length];

            GeneticOperators.Crossover(a, b, child, ref rng);

            Assert.That(child, Has.Some.True);
            Assert.That(child, Has.Some.False);
        }

        [Test]
        public void Mutate_FlipsGenesWithTheGivenRate()
        {
            var rng = new Random(3);
            var always = new bool[TestProblem.GenomeLength];
            var never = new bool[TestProblem.GenomeLength];

            GeneticOperators.Mutate(always, 1f, ref rng);
            GeneticOperators.Mutate(never, 0f, ref rng);

            Assert.That(always, Is.All.True);
            Assert.That(never, Is.All.False);
        }
    }
}
