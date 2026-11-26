using Evolve.Core;
using Unity.Mathematics;

namespace Evolve.Housing.Tests
{
    public static class TestGenomes
    {
        /// <summary>Genome with weight +1 in the given lattice box (inclusive) and -1 elsewhere.</summary>
        public static Genome Box(int resolution, int3 min, int3 max)
        {
            var weights = new float[resolution * resolution * resolution];
            Fill(weights, resolution, new int3(0), new int3(resolution - 1), -1f);
            Fill(weights, resolution, min, max, 1f);
            return new Genome(weights);
        }

        public static void Fill(float[] weights, int resolution, int3 min, int3 max, float value)
        {
            for (int z = min.z; z <= max.z; z++)
            for (int y = min.y; y <= max.y; y++)
            for (int x = min.x; x <= max.x; x++)
                weights[GridIndex.Of(x, y, z, resolution)] = value;
        }

        public static Genome Constant(int resolution, float value)
        {
            var weights = new float[resolution * resolution * resolution];
            for (int i = 0; i < weights.Length; i++)
                weights[i] = value;
            return new Genome(weights);
        }

        /// <summary>A habitable house: about 4.6 m wide and 5 m tall.</summary>
        public static Genome Cabin(int resolution) => Box(resolution, new int3(2, 0, 2), new int3(5, 4, 5));
    }
}
