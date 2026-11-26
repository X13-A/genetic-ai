using System;

namespace Evolve.Housing
{
    [Serializable]
    public sealed class HouseSettings
    {
        /// <summary>Size of the building volume, in meters.</summary>
        public float cubeSize = 8f;

        /// <summary>Control points on each axis of the lattice.</summary>
        public int latticeResolution = 8;

        /// <summary>Voxels on each axis of the evaluation grid.</summary>
        public int gridResolution = 32;

        /// <summary>Wall thickness, in voxels.</summary>
        public int wallThickness = 1;

        /// <summary>Density of the wall material, in kg/m³.</summary>
        public float materialDensity = 450f;

        /// <summary>Minimum floor area with sufficient headroom, in m².</summary>
        public float minFloorArea = 6f;

        /// <summary>Minimum interior height, in meters.</summary>
        public float minHeadroom = 2f;

        /// <summary>Maximum wall volume, in m³. A house that uses more cannot be built.</summary>
        public float materialBudget = 20f;

        /// <summary>Standard deviation of the random noise in the genomes of the first generation.</summary>
        public float initialNoise = 0.3f;

        public float VoxelSize => cubeSize / gridResolution;

        public int GenomeLength => latticeResolution * latticeResolution * latticeResolution;

        public HouseSettings Clone() => (HouseSettings)MemberwiseClone();
    }
}
