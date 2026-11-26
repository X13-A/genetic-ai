using Unity.Mathematics;

namespace Evolve.Core
{
    /// <summary>Ray tests against a voxel grid.</summary>
    public static class VoxelRaycast
    {
        /// <summary>Returns true if the ray hits a solid voxel.</summary>
        public static bool Hits(VoxelGrid grid, float3 origin, float3 direction)
        {
            int n = grid.Resolution;
            float3 start = (origin - grid.Origin) / grid.VoxelSize;
            if (!EnterGrid(start, direction, n, out float entry))
                return false;

            float3 position = start + direction * entry;
            int3 voxel = math.clamp((int3)math.floor(position), 0, n - 1);
            int3 step = (int3)math.sign(direction);
            bool3 parallel = step == 0;

            float3 nextBoundary = voxel + math.max(step, 0);
            float3 tMax = math.select((nextBoundary - position) / direction, float.PositiveInfinity, parallel);
            float3 tDelta = math.select(math.abs(1f / direction), float.PositiveInfinity, parallel);

            while (true) // oof
            {
                if (grid.Cells[GridIndex.Of(voxel.x, voxel.y, voxel.z, n)])
                    return true;

                int axis = tMax.x < tMax.y ? (tMax.x < tMax.z ? 0 : 2) : (tMax.y < tMax.z ? 1 : 2);
                if (step[axis] == 0)
                    return false;

                voxel[axis] += step[axis];
                if (voxel[axis] < 0 || voxel[axis] >= n)
                    return false;
                tMax[axis] += tDelta[axis];
            }
        }

        /// <summary>Finds the distance, in voxels, at which the ray enters the grid. Returns false if the ray misses the grid.</summary>
        private static bool EnterGrid(float3 start, float3 direction, int n, out float entry)
        {
            entry = 0f;
            float exit = float.PositiveInfinity;
            for (int axis = 0; axis < 3; axis++)
            {
                if (direction[axis] == 0f)
                {
                    if (start[axis] < 0f || start[axis] > n)
                        return false;
                    continue;
                }

                float t0 = -start[axis] / direction[axis];
                float t1 = (n - start[axis]) / direction[axis];
                entry = math.max(entry, math.min(t0, t1));
                exit = math.min(exit, math.max(t0, t1));
            }
            return entry <= exit;
        }
    }
}
