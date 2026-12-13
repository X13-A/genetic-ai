using System;

namespace Evolve
{
    [Serializable]
    public sealed class HouseSettings
    {
        /// <summary>Size of the building volume, in meters.</summary>
        public float cubeSize = 4f;

        /// <summary>Voxels on each axis. The genome has one gene for each voxel.</summary>
        public int resolution = 16;

        /// <summary>Wall thickness, in voxels.</summary>
        public int wallThickness = 1;

        /// <summary>Smoothing passes on the surface mesh. Zero gives the raw Surface Nets mesh.</summary>
        public int smoothingIterations = 4;

        /// <summary>Density of the wall material, in kg/m³.</summary>
        public float materialDensity = 450f;

        /// <summary>Minimum interior volume, in m³. A house with less interior gets a lower fitness.</summary>
        public float minInteriorVolume = 8f;

        /// <summary>Fitness factor of a house without interior. The factor increases to 1 at the minimum interior volume.</summary>
        public float volumePenaltyFloor = 0.1f;

        /// <summary>Wall volume, in m³, that each house can use when no island gives the wood.</summary>
        public float materialBudget = 6f;

        /// <summary>Number of random blobs that make the shape of each house of the first generation.</summary>
        public int initialBlobCount = 4;

        public float VoxelSize => cubeSize / resolution;

        public int GenomeLength => resolution * resolution * resolution;

        public HouseSettings Clone() => (HouseSettings)MemberwiseClone();
    }
}
