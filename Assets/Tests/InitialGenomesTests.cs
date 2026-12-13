using NUnit.Framework;
using Random = Unity.Mathematics.Random;

namespace Evolve.Tests
{
    public sealed class InitialGenomesTests
    {
        [Test]
        public void InitialHouses_HaveTheMinimumInterior()
        {
            var settings = new HouseSettings();
            var builder = new HouseBuilder(settings);
            var house = builder.CreateHouse();
            var rng = new Random(1);

            for (int i = 0; i < 20; i++)
            {
                builder.Build(InitialGenomes.Create(settings, ref rng), house);
                Assert.That(house.InteriorVolume, Is.GreaterThanOrEqualTo(settings.minInteriorVolume));
            }
        }
    }
}
