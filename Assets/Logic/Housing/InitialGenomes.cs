using System;
using Unity.Mathematics;
using Random = Unity.Mathematics.Random;

namespace Evolve
{
    public static class InitialGenomes
    {
        private const int MaxAttempts = 100;

        /// <summary>Creates a genome for the first generation: a smooth random shape with a closed interior.</summary>
        /// <remarks>
        /// The field is a sum of random blobs. The shape is the set of voxels with the highest field values.
        /// Its voxel count is random, from the minimum interior volume to the full grid.
        /// A shape with less interior than the minimum is replaced.
        /// </remarks>
        public static Genome Create(HouseSettings settings, ref Random rng)
        {
            var builder = new HouseBuilder(settings);
            var house = builder.CreateHouse();
            int count = settings.GenomeLength;
            float voxelVolume = settings.VoxelSize * settings.VoxelSize * settings.VoxelSize;
            int minCount = math.clamp((int)math.ceil(settings.minInteriorVolume / voxelVolume), 1, count);
            var field = new float[count];
            var order = new int[count];

            Genome genome = null;
            for (int attempt = 0; attempt < MaxAttempts; attempt++)
            {
                FillBlobField(field, settings.resolution, settings.initialBlobCount, ref rng);
                genome = HighestVoxels(field, order, rng.NextInt(minCount, count + 1));
                builder.Build(genome, house);
                if (house.InteriorVolume >= settings.minInteriorVolume)
                    break;
            }
            return genome;
        }

        /// <summary>Sets each voxel to a sum of Gaussian blobs. The blob centers are in the lower half of the grid.</summary>
        private static void FillBlobField(float[] field, int n, int blobCount, ref Random rng)
        {
            Array.Clear(field, 0, field.Length);
            for (int b = 0; b < blobCount; b++)
            {
                float3 center = rng.NextFloat3(new float3(n, 0.5f * n, n));
                float radius = rng.NextFloat(n / 8f, n / 3f);
                float weight = rng.NextFloat(0.5f, 1f);
                float falloff = 1f / (2f * radius * radius);

                for (int z = 0; z < n; z++)
                for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                {
                    float3 offset = new float3(x, y, z) + 0.5f - center;
                    field[GridIndex.Of(x, y, z, n)] += weight * math.exp(-math.lengthsq(offset) * falloff);
                }
            }
        }

        /// <summary>Returns a genome with the <paramref name="count"/> voxels that have the highest field values.</summary>
        private static Genome HighestVoxels(float[] field, int[] order, int count)
        {
            var keys = new float[field.Length];
            for (int i = 0; i < field.Length; i++)
            {
                order[i] = i;
                keys[i] = -field[i];
            }
            Array.Sort(keys, order);

            var genes = new bool[field.Length];
            for (int i = 0; i < count; i++)
                genes[order[i]] = true;
            return new Genome(genes);
        }
    }
}
