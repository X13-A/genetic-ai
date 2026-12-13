using System;
using System.IO;
using NUnit.Framework;

namespace Evolve.Tests
{
    public sealed class GeneticAlgorithmTests
    {
        [Test]
        public void SameSeed_GivesSameRun()
        {
            var first = TestProblem.CreateAlgorithm(5);
            var second = TestProblem.CreateAlgorithm(5);

            for (int i = 0; i < 3; i++)
            {
                TestProblem.Step(first);
                TestProblem.Step(second);
            }

            for (int i = 0; i < first.Population.Count; i++)
                Assert.That(second.Population[i].Fitness, Is.EqualTo(first.Population[i].Fitness));
        }

        [Test]
        public void Elitism_BestFitnessDoesNotDecrease()
        {
            var ga = TestProblem.CreateAlgorithm(9);

            float previous = ga.Stats.BestFitness;
            for (int i = 0; i < 4; i++)
            {
                TestProblem.Step(ga);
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
                var ga = TestProblem.CreateAlgorithm(2);
                int genomeLength = ga.Best.Genome.Length;

                using (var recorder = new RunRecorder(path, "{}", ga.Population.Count, genomeLength))
                {
                    recorder.Write(ga.Generation, ga.Population);
                    TestProblem.Step(ga);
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
