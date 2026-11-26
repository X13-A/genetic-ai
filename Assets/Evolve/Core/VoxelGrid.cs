using Unity.Mathematics;

namespace Evolve.Core
{
    /// <summary>Cubic occupancy grid.</summary>
    public sealed class VoxelGrid
    {
        public VoxelGrid(int resolution, float voxelSize)
        {
            Resolution = resolution;
            VoxelSize = voxelSize;
            Cells = new bool[resolution * resolution * resolution];
        }

        public int Resolution { get; }

        public float VoxelSize { get; }

        /// <summary>True for a solid voxel.</summary>
        public bool[] Cells { get; }

        /// <summary>Position of the minimum corner of voxel (0, 0, 0).</summary>
        public float3 Origin { get; set; }

        public float3 BoundsMin => Origin;

        public float3 BoundsMax => Origin + Resolution * VoxelSize;

        /// <summary>Returns true if the voxel at <paramref name="position"/> is solid. The space outside the grid is empty.</summary>
        public bool IsSolidAt(float3 position)
        {
            int3 voxel = (int3)math.floor((position - Origin) / VoxelSize);
            if (math.any(voxel < 0) || math.any(voxel >= Resolution))
                return false;
            return Cells[GridIndex.Of(voxel.x, voxel.y, voxel.z, Resolution)];
        }
    }
}
