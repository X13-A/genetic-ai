using Evolve.Housing;
using Evolve.Housing.Tests;
using Evolve.Wind;
using NUnit.Framework;

namespace Evolve.Simulation.Tests
{
    public sealed class HouseGenomeEvaluatorTests
    {
        [Test]
        public void Evaluator_AppliesTheMaterialBudget()
        {
            var cabin = TestGenomes.Cabin(8);
            var wind = new WindSettings();
            var generous = new HouseGenomeEvaluator(new HouseSettings { materialBudget = 1000f }, wind).Evaluate(cabin);
            var tight = new HouseGenomeEvaluator(new HouseSettings { materialBudget = generous.WallVolume - 0.01f }, wind).Evaluate(cabin);

            Assert.That(generous.IsValid, Is.True);
            Assert.That(generous.Fitness, Is.EqualTo(generous.Wind.CriticalSpeed));
            Assert.That(tight.IsWithinBudget, Is.False);
            Assert.That(tight.Fitness, Is.EqualTo(0f));
        }
    }
}
