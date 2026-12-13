using Unity.Mathematics;

namespace Evolve.Tests
{
    public static class TestGenomes
    {
        /// <summary>Genome that is solid in the given box (inclusive) and empty elsewhere.</summary>
        public static Genome Box(int resolution, int3 min, int3 max)
        {
            var genes = new bool[resolution * resolution * resolution];
            Fill(genes, resolution, min, max, true);
            return new Genome(genes);
        }

        public static void Fill(bool[] genes, int resolution, int3 min, int3 max, bool value)
        {
            for (int z = min.z; z <= max.z; z++)
            for (int y = min.y; y <= max.y; y++)
            for (int x = min.x; x <= max.x; x++)
                genes[GridIndex.Of(x, y, z, resolution)] = value;
        }

        /// <summary>A solid block of 8 × 8 × 8 voxels on the ground. The resolution must be 12 or more.</summary>
        public static Genome Cabin(int resolution) => Box(resolution, new int3(4, 0, 4), new int3(11, 7, 11));

        /// <summary>The cabin with an empty room inside. The room is open at the bottom, thus the ground closes it.</summary>
        public static Genome Room(int resolution)
        {
            var genes = Cabin(resolution).Genes.ToArray();
            Fill(genes, resolution, new int3(5, 0, 5), new int3(10, 6, 10), false);
            return new Genome(genes);
        }
    }
}
