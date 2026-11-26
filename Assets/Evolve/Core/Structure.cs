using System.Collections.Generic;
using Unity.Mathematics;

namespace Evolve.Core
{
    /// <summary>A rigid object that stands on the ground (y = 0). Load models, such as the wind, test it.</summary>
    public sealed class Structure
    {
        public Structure(int resolution, float voxelSize)
        {
            Occupancy = new VoxelGrid(resolution, voxelSize);
        }

        /// <summary>The voxels inside the surface.</summary>
        public VoxelGrid Occupancy { get; }

        /// <summary>Vertices of the closed outer surface.</summary>
        public List<float3> Vertices { get; } = new List<float3>();

        /// <summary>Vertex indices of the surface triangles, three for each triangle.</summary>
        /// <remarks>Each triangle faces outward: the cross product of its edges points out of the structure.</remarks>
        public List<int> Triangles { get; } = new List<int>();

        /// <summary>Outline of the area where the structure touches the ground, seen from above (XZ plane).</summary>
        /// <remarks>The outline is convex and counterclockwise.</remarks>
        public List<float2> Footprint { get; } = new List<float2>();

        /// <summary>Mass, in kg.</summary>
        public float Mass { get; set; }

        public float3 CenterOfMass { get; set; }

        public bool IsEmpty => Triangles.Count == 0;
    }
}
