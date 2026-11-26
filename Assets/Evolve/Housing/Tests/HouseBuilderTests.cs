using System.Collections.Generic;
using Evolve.Core;
using NUnit.Framework;
using Unity.Mathematics;

namespace Evolve.Housing.Tests
{
    public sealed class HouseBuilderTests
    {
        private static readonly HouseSettings Settings = new HouseSettings();

        [Test]
        public void LatticeDecoder_ConstantWeights_GiveConstantField()
        {
            var decoder = new LatticeDecoder(8, 32);
            var weights = TestGenomes.Constant(8, 0.25f);
            var field = new float[decoder.SampleCount];

            decoder.Decode(weights.Weights, field);

            foreach (float value in field)
                Assert.That(value, Is.EqualTo(0.25f).Within(1e-5f));
        }

        [Test]
        public void Cabin_IsHabitableAndOnTheGround()
        {
            var house = Build(TestGenomes.Cabin(Settings.latticeResolution));

            Assert.That(house.IsHabitable, Is.True);
            Assert.That(house.LivableArea, Is.GreaterThanOrEqualTo(Settings.minFloorArea));
            Assert.That(house.Structure.Mass, Is.GreaterThan(0f));
            Assert.That(house.Structure.Footprint.Count, Is.GreaterThanOrEqualTo(3));

            float lowest = float.MaxValue;
            foreach (var vertex in house.Structure.Vertices)
                lowest = math.min(lowest, vertex.y);
            Assert.That(lowest, Is.EqualTo(0f).Within(1e-5f));
        }

        [Test]
        public void ElevatedShape_DropsToTheGround()
        {
            var elevated = Build(TestGenomes.Box(8, new int3(2, 2, 2), new int3(5, 6, 5)));

            Assert.That(elevated.SolidVoxelCount, Is.GreaterThan(0));
            Assert.That(elevated.Structure.Footprint.Count, Is.GreaterThanOrEqualTo(3));
            Assert.That(elevated.IsHabitable, Is.True);
        }

        [Test]
        public void FloatingParts_AreRemoved()
        {
            var cabin = TestGenomes.Cabin(8);
            var weights = cabin.Weights.ToArray();
            TestGenomes.Fill(weights, 8, new int3(0, 7, 0), new int3(1, 7, 1), 1f);

            var reference = Build(cabin);
            var withFloatingPart = Build(new Genome(weights));

            Assert.That(withFloatingPart.SolidVoxelCount, Is.EqualTo(reference.SolidVoxelCount));
        }

        [Test]
        public void SmallerGroundedPart_IsRemoved()
        {
            var large = TestGenomes.Box(8, new int3(1, 0, 1), new int3(3, 3, 6));
            var weights = large.Weights.ToArray();
            TestGenomes.Fill(weights, 8, new int3(5, 0, 2), new int3(6, 2, 3), 1f);

            var reference = Build(large);
            var withSecondPart = Build(new Genome(weights));

            Assert.That(withSecondPart.SolidVoxelCount, Is.EqualTo(reference.SolidVoxelCount));
        }

        [Test]
        public void FlatSlab_IsNotHabitable()
        {
            var house = Build(TestGenomes.Box(8, new int3(0, 0, 0), new int3(7, 0, 7)));

            Assert.That(house.IsHabitable, Is.False);
        }

        [Test]
        public void Surface_IsClosedAndOrientedOutward()
        {
            var house = Build(TestGenomes.Cabin(8));
            var triangles = house.Structure.Triangles;
            var vertices = house.Structure.Vertices;

            // Each directed edge appears once, and its reverse appears once.
            var edges = new Dictionary<(int, int), int>();
            for (int t = 0; t < triangles.Count; t += 3)
            {
                for (int k = 0; k < 3; k++)
                {
                    var edge = (triangles[t + k], triangles[t + (k + 1) % 3]);
                    edges.TryGetValue(edge, out int count);
                    edges[edge] = count + 1;
                }
            }
            foreach (var pair in edges)
            {
                Assert.That(pair.Value, Is.EqualTo(1), "Directed edge used more than once.");
                Assert.That(edges.ContainsKey((pair.Key.Item2, pair.Key.Item1)), Is.True, "Open edge.");
            }

            // Divergence theorem: outward triangles give a positive volume.
            float volume = 0f;
            for (int t = 0; t < triangles.Count; t += 3)
                volume += math.dot(vertices[triangles[t]], math.cross(vertices[triangles[t + 1]], vertices[triangles[t + 2]])) / 6f;
            float voxelVolume = house.SolidVoxelCount * math.pow(house.VoxelSize, 3);
            Assert.That(volume, Is.EqualTo(voxelVolume).Within(0.15f * voxelVolume));
        }

        private static House Build(Genome genome)
        {
            var builder = new HouseBuilder(Settings);
            var house = builder.CreateHouse();
            builder.Build(genome, house);
            return house;
        }
    }
}
