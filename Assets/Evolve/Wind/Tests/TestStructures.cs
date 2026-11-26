using Evolve.Core;
using Unity.Mathematics;

namespace Evolve.Wind.Tests
{
    internal static class TestStructures
    {
        private const int Resolution = 32;
        private const float VoxelSize = 0.25f;

        // Corner c of a box is at (c & 1, (c >> 1) & 1, (c >> 2) & 1). Each quad is counterclockwise seen from outside.
        private static readonly int[] FaceCorners =
        {
            0, 4, 6, 2, // -X
            1, 3, 7, 5, // +X
            0, 1, 5, 4, // -Y
            2, 6, 7, 3, // +Y
            0, 2, 3, 1, // -Z
            4, 5, 7, 6, // +Z
        };

        /// <summary>Solid box on the ground, centered on the vertical axis.</summary>
        /// <param name="size">Size in voxels.</param>
        /// <param name="density">Mass per volume of the box, in kg/m³.</param>
        public static Structure Box(int3 size, float density = 100f)
        {
            var structure = new Structure(Resolution, VoxelSize);
            var occupancy = structure.Occupancy;
            float half = 0.5f * Resolution * VoxelSize;
            occupancy.Origin = new float3(-half, 0f, -half);

            var min = new int3((Resolution - size.x) / 2, 0, (Resolution - size.z) / 2);
            for (int z = min.z; z < min.z + size.z; z++)
            for (int y = min.y; y < min.y + size.y; y++)
            for (int x = min.x; x < min.x + size.x; x++)
                occupancy.Cells[GridIndex.Of(x, y, z, Resolution)] = true;

            float3 lo = occupancy.Origin + (float3)min * VoxelSize;
            float3 hi = lo + (float3)size * VoxelSize;
            for (int c = 0; c < 8; c++)
                structure.Vertices.Add(math.select(lo, hi, new bool3((c & 1) != 0, (c & 2) != 0, (c & 4) != 0)));

            for (int f = 0; f < FaceCorners.Length; f += 4)
            {
                structure.Triangles.Add(FaceCorners[f]);
                structure.Triangles.Add(FaceCorners[f + 1]);
                structure.Triangles.Add(FaceCorners[f + 2]);
                structure.Triangles.Add(FaceCorners[f]);
                structure.Triangles.Add(FaceCorners[f + 2]);
                structure.Triangles.Add(FaceCorners[f + 3]);
            }

            structure.Footprint.Add(lo.xz);
            structure.Footprint.Add(new float2(hi.x, lo.z));
            structure.Footprint.Add(hi.xz);
            structure.Footprint.Add(new float2(lo.x, hi.z));

            float3 extent = hi - lo;
            structure.Mass = density * extent.x * extent.y * extent.z;
            structure.CenterOfMass = 0.5f * (lo + hi);
            return structure;
        }
    }
}
