using NUnit.Framework;
using Unity.Mathematics;

namespace Evolve.Core.Tests
{
    public sealed class VoxelRaycastTests
    {
        [Test]
        public void Hits_SolidVoxelAhead()
        {
            var grid = GridWithSolid(new int3(3, 1, 1));

            Assert.That(VoxelRaycast.Hits(grid, new float3(0.5f, 1.5f, 1.5f), new float3(1f, 0f, 0f)), Is.True);
        }

        [Test]
        public void Misses_SolidVoxelBehind()
        {
            var grid = GridWithSolid(new int3(3, 1, 1));

            Assert.That(VoxelRaycast.Hits(grid, new float3(2.5f, 1.5f, 1.5f), new float3(-1f, 0f, 0f)), Is.False);
        }

        [Test]
        public void Hits_FromOutsideTheGrid()
        {
            var grid = GridWithSolid(new int3(0, 1, 1));

            Assert.That(VoxelRaycast.Hits(grid, new float3(-5f, 1.5f, 1.5f), new float3(1f, 0f, 0f)), Is.True);
            Assert.That(VoxelRaycast.Hits(grid, new float3(-5f, 1.5f, 1.5f), new float3(-1f, 0f, 0f)), Is.False);
        }

        [Test]
        public void Hits_VoxelCornerThatTheRayOnlyClips()
        {
            // The ray crosses voxel (1, 0, 1) on a length of about 0.07 voxel.
            var grid = GridWithSolid(new int3(1, 0, 1));
            var direction = math.normalize(new float3(1f, 0f, 1f));

            Assert.That(VoxelRaycast.Hits(grid, new float3(0.05f, 0.5f, 1f), direction), Is.True);
        }

        private static VoxelGrid GridWithSolid(int3 voxel)
        {
            var grid = new VoxelGrid(4, 1f);
            grid.Cells[GridIndex.Of(voxel.x, voxel.y, voxel.z, grid.Resolution)] = true;
            return grid;
        }
    }
}
