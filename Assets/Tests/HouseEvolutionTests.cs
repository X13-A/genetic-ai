using NUnit.Framework;

namespace Evolve.Tests
{
    public sealed class HouseEvolutionTests
    {
        [Test]
        public void InitialPopulation_HasAPositiveBestFitness()
        {
            var ga = new GaSettings { seed = 1, populationSize = 12 };
            using var evolution = new HouseEvolution(new HouseSettings(), new WindSettings(), ga);

            Assert.That(evolution.Best.Fitness, Is.GreaterThan(0f));
        }
    }
}
