using System;
using System.IO;
using NUnit.Framework;

namespace Evolve.Genetics.Tests
{
    public sealed class GeneticAlgorithmTests
    {
        [Test]
        public void SameSeed_GivesSameRun()
        {
            using var first = TestProblem.CreateAlgorithm(5);
            using var second = TestProblem.CreateAlgorithm(5);

            for (int i = 0; i < 3; i++)
            {
                first.Step();
                second.Step();
            }

            for (int i = 0; i < first.Population.Count; i++)
                Assert.That(second.Population[i].Fitness, Is.EqualTo(first.Population[i].Fitness));
        }

        [Test]
        public void Elitism_BestFitnessDoesNotDecrease()
        {
            using var ga = TestProblem.CreateAlgorithm(9);

            float previous = ga.Stats.BestFitness;
            for (int i = 0; i < 4; i++)
            {
                ga.Step();
                Assert.That(ga.Stats.BestFitness, Is.GreaterThanOrEqualTo(previous));
                previous = ga.Stats.BestFitness;
            }
        }

        [Test]
        public void RunFile_RoundTrip()
        {
            string path = Path.Combine(Path.GetTempPath(), $"evolve_{Guid.NewGuid():N}.hevo");
            try
            {
                using var ga = TestProblem.CreateAlgorithm(2);
                int genomeLength = ga.Best.Genome.Length;

                using (var recorder = new RunRecorder(path, "{}", ga.Population.Count, genomeLength))
                {
                    recorder.Write(ga.Generation, ga.Population);
                    ga.Step();
                    recorder.Write(ga.Generation, ga.Population);
                }

                using var reader = new RunReader(path);
                Assert.That(reader.Metadata, Is.EqualTo("{}"));
                Assert.That(reader.GenerationCount, Is.EqualTo(2));

                var individuals = reader.ReadGeneration(1, out int generation);
                Assert.That(generation, Is.EqualTo(1));
                Assert.That(individuals[0].Fitness, Is.EqualTo(ga.Best.Fitness));
                for (int i = 0; i < genomeLength; i++)
                    Assert.That(individuals[0].Genome[i], Is.EqualTo(ga.Best.Genome[i]));
            }
            finally
            {
                File.Delete(path);
            }
        }
    }
}
