
namespace Evolve
{
    /// <summary>Phenotype of the house genome.</summary>
    public sealed class House
    {
        /// <summary>Density of empty voxels and of the space outside the grid.</summary>
        public const float EmptyFieldValue = -1f;

        public House(int resolution, float voxelSize)
        {
            Structure = new Structure(resolution, voxelSize);
            int count = resolution * resolution * resolution;
            DensityField = new float[count];
            Interior = new bool[count];
        }

        public Structure Structure { get; }

        public int Resolution => Structure.Occupancy.Resolution;

        public float VoxelSize => Structure.Occupancy.VoxelSize;

        /// <summary>Density of each voxel. A voxel is solid when its density is positive.</summary>
        public float[] DensityField { get; }

        /// <summary>True for each voxel of air inside the walls.</summary>
        public bool[] Interior { get; }

        /// <summary>Number of voxels inside the outer surface: walls and interior.</summary>
        public int SolidVoxelCount { get; internal set; }

        /// <summary>Number of wall voxels.</summary>
        public int ShellVoxelCount { get; internal set; }

        public int InteriorVoxelCount { get; internal set; }

        /// <summary>Volume inside the outer surface, in m³.</summary>
        public float Volume => SolidVoxelCount * VoxelSize * VoxelSize * VoxelSize;

        /// <summary>Volume of the closed space inside the walls, in m³. Air that the outside air can reach does not count.</summary>
        public float InteriorVolume => InteriorVoxelCount * VoxelSize * VoxelSize * VoxelSize;

        /// <summary>Volume of the walls, in m³.</summary>
        public float WallVolume => ShellVoxelCount * VoxelSize * VoxelSize * VoxelSize;
    }
}
