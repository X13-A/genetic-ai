using Evolve.Core;
using NUnit.Framework;
using Unity.Mathematics;

namespace Evolve.Wind.Tests
{
    public sealed class WindEvaluatorTests
    {
        private static readonly int3 Cabin = new int3(18, 20, 18);
        private static readonly int3 Tower = new int3(4, 32, 4);
        private static readonly int3 LongAlongX = new int3(24, 12, 8);

        [Test]
        public void CriticalSpeed_ScalesWithSquareRootOfDensity()
        {
            var wind = new WindSettings { maxWindSpeed = float.MaxValue };

            float lightSpeed = Evaluate(wind, TestStructures.Box(Cabin, 100f)).CriticalSpeed;
            float heavySpeed = Evaluate(wind, TestStructures.Box(Cabin, 400f)).CriticalSpeed;

            Assert.That(heavySpeed, Is.EqualTo(2f * lightSpeed).Within(1e-3f * heavySpeed));
        }

        [Test]
        public void TallTower_IsWeakerThanLowCabin()
        {
            var wind = new WindSettings();

            float towerSpeed = Evaluate(wind, TestStructures.Box(Tower)).CriticalSpeed;
            float cabinSpeed = Evaluate(wind, TestStructures.Box(Cabin)).CriticalSpeed;

            Assert.That(towerSpeed, Is.LessThan(cabinSpeed));
        }

        [Test]
        public void Sliding_RoofSuctionDecreasesFriction()
        {
            // q·1 > 0.5·(10 - q·0.5)  gives  q > 4.
            float pressure = WindEvaluator.SlidingPressure(new float3(1f, 0.5f, 0f), 10f, 0.5f);

            Assert.That(pressure, Is.EqualTo(4f).Within(1e-5f));
        }

        [Test]
        public void Sliding_DownforceIncreasesFriction()
        {
            // q·1 > 0.5·(10 + q·0.5)  gives  q > 20/3.
            float pressure = WindEvaluator.SlidingPressure(new float3(1f, -0.5f, 0f), 10f, 0.5f);

            Assert.That(pressure, Is.EqualTo(20f / 3f).Within(1e-5f));
        }

        [Test]
        public void Uplift_OccursOnlyWithUpwardForce()
        {
            Assert.That(WindEvaluator.UpliftPressure(new float3(0f, 0.5f, 0f), 10f), Is.EqualTo(20f).Within(1e-5f));
            Assert.That(WindEvaluator.UpliftPressure(new float3(0f, -0.5f, 0f), 10f), Is.EqualTo(float.PositiveInfinity));
        }

        [Test]
        public void Omnidirectional_IsTheWorstOfAllDirections()
        {
            var longHouse = TestStructures.Box(LongAlongX);
            var omni = new WindSettings { omnidirectional = true, directionCount = 8 };

            float omniSpeed = Evaluate(omni, longHouse).CriticalSpeed;
            for (int i = 0; i < 8; i++)
            {
                var single = new WindSettings { directionDegrees = 45f * i };
                Assert.That(omniSpeed, Is.LessThanOrEqualTo(Evaluate(single, longHouse).CriticalSpeed + 1e-4f));
            }
        }

        [Test]
        public void LongHouse_IsWeakerAgainstWindOnItsLongSide()
        {
            var longHouse = TestStructures.Box(LongAlongX);

            float windAlongLength = Evaluate(new WindSettings { directionDegrees = 0f }, longHouse).CriticalSpeed;
            float windOnLongSide = Evaluate(new WindSettings { directionDegrees = 90f }, longHouse).CriticalSpeed;

            Assert.That(windOnLongSide, Is.LessThan(windAlongLength));
        }

        private static WindResult Evaluate(WindSettings wind, Structure structure) => new WindEvaluator(wind).Evaluate(structure);
    }
}
