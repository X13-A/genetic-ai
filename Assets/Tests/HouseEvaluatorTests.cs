using NUnit.Framework;

namespace Evolve.Tests
{
    public sealed class HouseEvaluatorTests
    {
        private static readonly WindSettings Wind = new WindSettings();

        [Test]
        public void Fitness_UsesTheMaterialBudget()
        {
            var enough = Evaluate(new HouseSettings { materialBudget = 1000f, minInteriorVolume = 1f });
            var none = Evaluate(new HouseSettings { materialBudget = 0f, minInteriorVolume = 1f });

            Assert.That(enough.Fitness, Is.GreaterThan(0f));
            Assert.That(enough.Fitness, Is.EqualTo(enough.Wind.CriticalSpeed));
            Assert.That(none.Fitness, Is.EqualTo(0f));
        }

        [Test]
        public void HouseBelowTheMinimumInterior_GetsAPenalty()
        {
            // The interior of the cabin is 6 x 7 x 6 voxels of 0.25 m, thus 3.9375 m³.
            var enough = Evaluate(new HouseSettings { materialBudget = 1000f, minInteriorVolume = 3.9375f, volumePenaltyFloor = 0.1f });
            var quarter = Evaluate(new HouseSettings { materialBudget = 1000f, minInteriorVolume = 4f * 3.9375f, volumePenaltyFloor = 0.1f });

            // Factor: 0.1 + 0.9 * 0.25².
            Assert.That(quarter.Fitness, Is.EqualTo(enough.Fitness * 0.15625f).Within(1e-3f * enough.Fitness));
        }

        private static Individual Evaluate(HouseSettings settings)
        {
            var individual = new Individual(TestGenomes.Cabin(settings.resolution));
            new HouseEvaluator(settings, Wind).Evaluate(individual);
            return individual;
        }
    }
}
