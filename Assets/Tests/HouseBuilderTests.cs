using System.Collections.Generic;
using NUnit.Framework;
using Unity.Mathematics;

namespace Evolve.Tests
{
    public sealed class HouseBuilderTests
    {
        private const int CabinVoxels = 8 * 8 * 8;

        // The walls and the roof are 1 voxel thick. The ground is the floor.
        private const int CabinInteriorVoxels = 6 * 7 * 6;

        private static readonly HouseSettings Settings = new HouseSettings();
        private static readonly int N = Settings.resolution;

        [Test]
        public void Cabin_IsHollowAndOnTheGround()
        {
            var house = Build(TestGenomes.Cabin(N));

            Assert.That(house.SolidVoxelCount, Is.EqualTo(CabinVoxels));
            Assert.That(house.InteriorVoxelCount, Is.EqualTo(CabinInteriorVoxels));
            Assert.That(house.Structure.Mass, Is.GreaterThan(0f));
            Assert.That(house.Structure.Footprint.Count, Is.GreaterThanOrEqualTo(3));

            float lowest = float.MaxValue;
            foreach (var vertex in house.Structure.Vertices)
                lowest = math.min(lowest, vertex.y);
            Assert.That(lowest, Is.EqualTo(0f).Within(1e-5f));
        }

        [Test]
        public void FloatingParts_AreRemoved()
        {
            var genes = TestGenomes.Cabin(N).Genes.ToArray();
            TestGenomes.Fill(genes, N, new int3(0, 14, 0), new int3(1, 15, 1), true);

            Assert.That(Build(new Genome(genes)).SolidVoxelCount, Is.EqualTo(CabinVoxels));
        }

        [Test]
        public void LargestPart_IsKeptAndDropsToTheGround()
        {
            var genes = TestGenomes.Box(N, new int3(4, 6, 4), new int3(11, 13, 11)).Genes.ToArray();
            TestGenomes.Fill(genes, N, new int3(0, 0, 0), new int3(1, 1, 1), true);

            var house = Build(new Genome(genes));

            Assert.That(house.SolidVoxelCount, Is.EqualTo(CabinVoxels));
            Assert.That(house.Structure.Footprint.Count, Is.GreaterThanOrEqualTo(3));
        }

        [Test]
        public void ClosedRoomOnTheGround_IsInterior()
        {
            var house = Build(TestGenomes.Room(N));

            Assert.That(house.SolidVoxelCount, Is.EqualTo(CabinVoxels));
            Assert.That(house.InteriorVoxelCount, Is.EqualTo(CabinInteriorVoxels));
        }

        [Test]
        public void RoomWithAHole_HasNoInterior()
        {
            var genes = TestGenomes.Room(N).Genes.ToArray();
            TestGenomes.Fill(genes, N, new int3(4, 1, 7), new int3(4, 2, 8), false);

            Assert.That(Build(new Genome(genes)).InteriorVoxelCount, Is.EqualTo(0));
        }

        [Test]
        public void Surface_IsClosedAndOrientedOutward()
        {
            var house = Build(TestGenomes.Cabin(N));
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
            Assert.That(volume, Is.EqualTo(house.Volume).Within(0.15f * house.Volume));
        }

        [Test]
        public void Smoothing_RoundsTheShapeAndKeepsTheFloorOnTheGround()
        {
            var raw = Settings.Clone();
            raw.smoothingIterations = 0;
            var rough = Build(TestGenomes.Cabin(N), raw).Structure.Vertices;
            var smooth = Build(TestGenomes.Cabin(N)).Structure.Vertices;

            Assert.That(smooth.Count, Is.EqualTo(rough.Count));
            Assert.That(CountOnGround(smooth), Is.EqualTo(CountOnGround(rough)));
            bool moved = false;
            for (int i = 0; i < smooth.Count; i++)
                moved |= math.distance(smooth[i], rough[i]) > 1e-4f;
            Assert.That(moved, Is.True);
        }

        private static int CountOnGround(List<float3> vertices)
        {
            int count = 0;
            foreach (var vertex in vertices)
            {
                if (math.abs(vertex.y) < 1e-4f)
                    count++;
            }
            return count;
        }

        private static House Build(Genome genome) => Build(genome, Settings);

        private static House Build(Genome genome, HouseSettings settings)
        {
            var builder = new HouseBuilder(settings);
            var house = builder.CreateHouse();
            builder.Build(genome, house);
            return house;
        }
    }
}
