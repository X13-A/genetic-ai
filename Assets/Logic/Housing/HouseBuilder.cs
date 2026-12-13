using System;
using System.Collections.Generic;
using Unity.Mathematics;

namespace Evolve
{
    /// <summary>Builds the phenotype of a genome.</summary>
    /// <remarks>Not thread safe: an instance reuses its buffers.</remarks>
    public sealed class HouseBuilder
    {
        private readonly HouseSettings _settings;
        private readonly SurfaceNets _surfaceNets;
        private readonly int _n;
        private readonly float _voxelSize;
        private readonly int[] _queue;
        private readonly int[] _labels;
        private readonly bool[] _scratch;
        private readonly List<float2> _hullPoints = new List<float2>();

        public HouseBuilder(HouseSettings settings)
        {
            _settings = settings ?? throw new ArgumentNullException(nameof(settings));
            _n = settings.resolution;
            _voxelSize = settings.VoxelSize;
            _surfaceNets = new SurfaceNets(_n);

            int count = _n * _n * _n;
            _queue = new int[count];
            _labels = new int[count];
            _scratch = new bool[count];
        }

        public House CreateHouse() => new House(_n, _voxelSize);

        public void Build(Genome genome, House house)
        {
            var solid = house.Structure.Occupancy.Cells;
            if (house.Resolution != _n || genome.Length != solid.Length)
                throw new ArgumentException("Genome or house size does not match the settings.");

            genome.Genes.CopyTo(solid);
            KeepLargestPart(solid);
            DropToGround(solid);
            FillCavities(solid);
            Hollow(house);

            for (int i = 0; i < solid.Length; i++)
                house.DensityField[i] = solid[i] ? 1f : House.EmptyFieldValue;
            _surfaceNets.Extract(house.DensityField, _voxelSize, _settings.smoothingIterations, house.Structure.Vertices, house.Structure.Triangles);

            PlaceInHouseFrame(house);
            ComputeFootprint(house);
            ComputeMassProperties(house);
        }

        /// <summary>Removes all the parts of the house, except the largest one.</summary>
        private void KeepLargestPart(bool[] solid)
        {
            Array.Clear(_labels, 0, _labels.Length);
            int label = 0;
            int keptLabel = 0;
            int keptSize = 0;
            for (int i = 0; i < solid.Length; i++)
            {
                if (!solid[i] || _labels[i] != 0)
                    continue;

                label++;
                _labels[i] = label;
                _queue[0] = i;
                int size = Flood(solid, label, 1);
                if (size <= keptSize)
                    continue;
                keptSize = size;
                keptLabel = label;
            }

            for (int i = 0; i < solid.Length; i++)
                solid[i] = solid[i] && _labels[i] == keptLabel;
        }

        /// <summary>Moves the house down until its lowest voxel is on the ground layer.</summary>
        private void DropToGround(bool[] solid)
        {
            int lowest = LowestSolidLayer(solid);
            if (lowest <= 0)
                return;

            // The source index is always larger than the target index, thus the copy can be in place.
            int shift = lowest * _n;
            for (int z = 0; z < _n; z++)
            for (int y = 0; y < _n; y++)
            for (int x = 0; x < _n; x++)
            {
                int i = GridIndex.Of(x, y, z, _n);
                solid[i] = y + lowest < _n && solid[i + shift];
            }
        }

        private int LowestSolidLayer(bool[] solid)
        {
            for (int y = 0; y < _n; y++)
            for (int z = 0; z < _n; z++)
            for (int x = 0; x < _n; x++)
            {
                if (solid[GridIndex.Of(x, y, z, _n)])
                    return y;
            }
            return -1;
        }

        /// <summary>Fills the air that the outside air cannot reach. The ground closes the bottom of the grid.</summary>
        private void FillCavities(bool[] solid)
        {
            Array.Clear(_labels, 0, _labels.Length);
            int seeds = 0;
            for (int z = 0; z < _n; z++)
            for (int y = 0; y < _n; y++)
            for (int x = 0; x < _n; x++)
            {
                int i = GridIndex.Of(x, y, z, _n);
                _scratch[i] = !solid[i];
                bool onOpenSide = x == 0 || x == _n - 1 || y == _n - 1 || z == 0 || z == _n - 1;
                if (!onOpenSide || solid[i])
                    continue;
                _labels[i] = 1;
                _queue[seeds++] = i;
            }

            Flood(_scratch, 1, seeds);
            for (int i = 0; i < solid.Length; i++)
                solid[i] |= _labels[i] == 0;
        }

        /// <summary>Finds the air inside the walls, and counts the wall and interior voxels. The ground is the floor.</summary>
        private void Hollow(House house)
        {
            var solid = house.Structure.Occupancy.Cells;
            var interior = house.Interior;
            Array.Copy(solid, interior, interior.Length);

            for (int pass = 0; pass < _settings.wallThickness; pass++)
            {
                for (int z = 0; z < _n; z++)
                for (int y = 0; y < _n; y++)
                for (int x = 0; x < _n; x++)
                {
                    int i = GridIndex.Of(x, y, z, _n);
                    _scratch[i] = interior[i]
                        && x > 0 && x < _n - 1 && y < _n - 1 && z > 0 && z < _n - 1
                        && interior[i - 1] && interior[i + 1]
                        && (y == 0 || interior[i - _n]) && interior[i + _n]
                        && interior[i - _n * _n] && interior[i + _n * _n];
                }
                Array.Copy(_scratch, interior, interior.Length);
            }

            int solidCount = 0;
            int interiorCount = 0;
            for (int i = 0; i < solid.Length; i++)
            {
                if (solid[i])
                    solidCount++;
                if (interior[i])
                    interiorCount++;
            }
            house.SolidVoxelCount = solidCount;
            house.InteriorVoxelCount = interiorCount;
            house.ShellVoxelCount = solidCount - interiorCount;
        }

        /// <summary>Centers the building and puts the lowest vertex on the ground.</summary>
        private void PlaceInHouseFrame(House house)
        {
            var vertices = house.Structure.Vertices;
            float lowest = 0f;
            if (vertices.Count > 0)
            {
                lowest = float.MaxValue;
                foreach (var v in vertices)
                    lowest = math.min(lowest, v.y);
            }

            float half = 0.5f * _n * _voxelSize;
            var origin = new float3(-half, -lowest, -half);
            for (int i = 0; i < vertices.Count; i++)
                vertices[i] += origin;
            house.Structure.Occupancy.Origin = origin;
        }

        private void ComputeFootprint(House house)
        {
            _hullPoints.Clear();
            var solid = house.Structure.Occupancy.Cells;
            for (int z = 0; z < _n; z++)
            {
                int first = -1;
                int last = -1;
                for (int x = 0; x < _n; x++)
                {
                    if (!solid[GridIndex.Of(x, 0, z, _n)])
                        continue;
                    if (first < 0)
                        first = x;
                    last = x;
                }
                if (first < 0)
                    continue;

                _hullPoints.Add(VoxelCorner(house, first, z));
                _hullPoints.Add(VoxelCorner(house, first, z + 1));
                _hullPoints.Add(VoxelCorner(house, last + 1, z));
                _hullPoints.Add(VoxelCorner(house, last + 1, z + 1));
            }
            ConvexHull.Compute(_hullPoints, house.Structure.Footprint);
        }

        private float2 VoxelCorner(House house, int x, int z) => house.Structure.Occupancy.Origin.xz + new float2(x, z) * _voxelSize;

        private void ComputeMassProperties(House house)
        {
            var solid = house.Structure.Occupancy.Cells;
            var interior = house.Interior;
            var sum = float3.zero;
            for (int z = 0; z < _n; z++)
            for (int y = 0; y < _n; y++)
            for (int x = 0; x < _n; x++)
            {
                int i = GridIndex.Of(x, y, z, _n);
                if (solid[i] && !interior[i])
                    sum += new float3(x, y, z);
            }

            int shell = house.ShellVoxelCount;
            var structure = house.Structure;
            float3 origin = structure.Occupancy.Origin;
            structure.Mass = house.WallVolume * _settings.materialDensity;
            structure.CenterOfMass = shell > 0 ? origin + (sum / shell + 0.5f) * _voxelSize : origin;
        }

        /// <summary>
        /// Gives <paramref name="label"/> to the connected region of <paramref name="mask"/> that contains the seeds.
        /// Returns the size of the region.
        /// </summary>
        /// <remarks>The seeds are the first <paramref name="seedCount"/> entries of the queue. They must have the label already.</remarks>
        private int Flood(bool[] mask, int label, int seedCount)
        {
            int head = 0;
            int tail = seedCount;
            int layer = _n * _n;
            while (head < tail)
            {
                int i = _queue[head++];
                int x = i % _n;
                int y = i / _n % _n;
                int z = i / layer;
                if (x > 0) Visit(i - 1, mask, label, ref tail);
                if (x < _n - 1) Visit(i + 1, mask, label, ref tail);
                if (y > 0) Visit(i - _n, mask, label, ref tail);
                if (y < _n - 1) Visit(i + _n, mask, label, ref tail);
                if (z > 0) Visit(i - layer, mask, label, ref tail);
                if (z < _n - 1) Visit(i + layer, mask, label, ref tail);
            }
            return tail;
        }

        private void Visit(int i, bool[] mask, int label, ref int tail)
        {
            if (!mask[i] || _labels[i] != 0)
                return;
            _labels[i] = label;
            _queue[tail++] = i;
        }
    }
}
