using Evolve.Core;
using Unity.Mathematics;
using Random = Unity.Mathematics.Random;

namespace Evolve.Housing
{
    public static class InitialGenomes
    {
        // Ellipsoid near the ground, in normalized lattice space.
        private static readonly float3 BlobCenter = new float3(0.5f, 0.3f, 0.5f);
        private static readonly float3 BlobRadii = new float3(0.35f, 0.4f, 0.35f);

        /// <summary>Creates a random genome for the first generation. Most of these genomes give a habitable house.</summary>
        public static Genome Create(HouseSettings settings, ref Random rng)
        {
            int n = settings.latticeResolution;
            var weights = new float[n * n * n];
            float scale = 1f / (n - 1);

            for (int z = 0; z < n; z++)
            for (int y = 0; y < n; y++)
            for (int x = 0; x < n; x++)
            {
                float3 p = new float3(x, y, z) * scale;
                float bias = 1f - math.length((p - BlobCenter) / BlobRadii);
                float weight = bias + settings.initialNoise * rng.NextGaussian();
                weights[GridIndex.Of(x, y, z, n)] = math.clamp(weight, Genome.MinWeight, Genome.MaxWeight);
            }
            return new Genome(weights);
        }
    }
}
