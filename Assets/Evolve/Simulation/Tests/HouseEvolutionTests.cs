using Evolve.Genetics;
using Evolve.Housing;
using Evolve.Wind;
using NUnit.Framework;

namespace Evolve.Simulation.Tests
{
    public sealed class HouseEvolutionTests
    {
        [Test]
        public void InitialPopulation_ContainsValidHouses()
        {
            var ga = new GaSettings { seed = 1, populationSize = 12 };
            using var evolution = new HouseEvolution(new HouseSettings(), new WindSettings(), ga);

            Assert.That(evolution.Report.ValidCount, Is.GreaterThan(0));
        }
    }
}
