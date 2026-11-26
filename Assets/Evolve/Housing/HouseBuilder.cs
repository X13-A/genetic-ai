using System;
using System.Collections.Generic;
using Evolve.Core;
using Unity.Mathematics;

namespace Evolve.Housing
{
    /// <summary>Builds the phenotype of a genome.</summary>
    /// <remarks>Not thread safe: an instance reuses its buffers.</remarks>
    public sealed class HouseBuilder
    {
        private readonly HouseSettings _settings;
        private readonly LatticeDecoder _decoder;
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
            _n = settings.gridResolution;
            _voxelSize = settings.VoxelSize;
            _decoder = new LatticeDecoder(settings.latticeResolution, _n);
            _surfaceNets = new SurfaceNets(_n);

            int count = _n * _n * _n;
            _queue = new int[count];
            _labels = new int[count];
            _scratch = new bool[count];
        }

        public House CreateHouse() => new House(_n, _voxelSize);

        public void Build(Genome genome, House house)
        {
            if (house.Resolution != _n)
                throw new ArgumentException("House resolution does not match the settings.", nameof(house));

            _decoder.Decode(genome.Weights, house.DensityField);
            Threshold(house);
            DropToGround(house);
            KeepLargestGroundedPart(house);
            Hollow(house);
            _surfaceNets.Extract(house.DensityField, _voxelSize, house.Structure.Vertices, house.Structure.Triangles);
            PlaceInHouseFrame(house);
            ComputeFootprint(house);
            ComputeMassProperties(house);
            ComputeLivableArea(house);
        }

        private static void Threshold(House house)
        {
            var field = house.DensityField;
            var solid = house.Structure.Occupancy.Cells;
            for (int i = 0; i < field.Length; i++)
                solid[i] = field[i] > 0f;
        }

        private void DropToGround(House house)
        {
            int lowest = LowestSolidLayer(house.Structure.Occupancy.Cells);
            if (lowest <= 0)
                return;

            var field = house.DensityField;
            var solid = house.Structure.Occupancy.Cells;
            int shift = lowest * _n;
            for (int y = 0; y < _n; y++)
            {
                bool hasSource = y + lowest < _n;
                for (int z = 0; z < _n; z++)
                for (int x = 0; x < _n; x++)
                {
                    int target = GridIndex.Of(x, y, z, _n);
                    if (hasSource)
                    {
                        field[target] = field[target + shift];
                        solid[target] = solid[target + shift];
                    }
                    else
                    {
                        field[target] = House.EmptyFieldValue;
                        solid[target] = false;
                    }
                }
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

        /// <summary>Removes all the parts of the house, except the largest part that touches the ground.</summary>
        private void KeepLargestGroundedPart(House house)
        {
            var solid = house.Structure.Occupancy.Cells;
            Array.Clear(_labels, 0, _labels.Length);

            int label = 0;
            int keptLabel = 0;
            int keptSize = 0;
            for (int z = 0; z < _n; z++)
            for (int x = 0; x < _n; x++)
            {
                int i = GridIndex.Of(x, 0, z, _n);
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

            var field = house.DensityField;
            for (int i = 0; i < solid.Length; i++)
            {
                if (!solid[i] || _labels[i] == keptLabel)
                    continue;
                solid[i] = false;
                field[i] = House.EmptyFieldValue;
            }
            house.SolidVoxelCount = keptSize;
        }

        /// <summary>Finds the air inside the walls, and counts the wall and interior voxels.</summary>
        private void Hollow(House house)
        {
            var interior = house.Interior;
            Array.Copy(house.Structure.Occupancy.Cells, interior, interior.Length);

            for (int pass = 0; pass < _settings.wallThickness; pass++)
            {
                for (int z = 0; z < _n; z++)
                for (int y = 0; y < _n; y++)
                for (int x = 0; x < _n; x++)
                {
                    int i = GridIndex.Of(x, y, z, _n);
                    _scratch[i] = interior[i]
                        && x > 0 && x < _n - 1 && y > 0 && y < _n - 1 && z > 0 && z < _n - 1
                        && interior[i - 1] && interior[i + 1]
                        && interior[i - _n] && interior[i + _n]
                        && interior[i - _n * _n] && interior[i + _n * _n];
                }
                Array.Copy(_scratch, interior, interior.Length);
            }

            int interiorCount = 0;
            for (int i = 0; i < interior.Length; i++)
            {
                if (interior[i])
                    interiorCount++;
            }
            house.InteriorVoxelCount = interiorCount;
            house.ShellVoxelCount = house.SolidVoxelCount - interiorCount;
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

        /// <summary>Computes the livable area, i.e. the area inside the house where a person can stand.</summary>
        private void ComputeLivableArea(House house)
        {
            int requiredRun = (int)math.ceil(_settings.minHeadroom / _voxelSize - 1e-4f);
            int requiredColumns = (int)math.ceil(_settings.minFloorArea / (_voxelSize * _voxelSize) - 1e-4f);
            int minRoomSize = requiredRun * requiredColumns;

            var interior = house.Interior;
            Array.Clear(_labels, 0, _labels.Length);
            int label = 0;
            int bestColumns = 0;

            for (int i = 0; i < interior.Length; i++)
            {
                if (!interior[i] || _labels[i] != 0)
                    continue;

                label++;
                _labels[i] = label;
                _queue[0] = i;
                int size = Flood(interior, label, 1);
                if (size >= minRoomSize)
                    bestColumns = math.max(bestColumns, CountLivableColumns(label, requiredRun));
            }

            house.LivableArea = bestColumns * _voxelSize * _voxelSize;
            house.IsHabitable = house.ShellVoxelCount > 0 && bestColumns >= requiredColumns;
        }

        private int CountLivableColumns(int label, int requiredRun)
        {
            int columns = 0;
            for (int z = 0; z < _n; z++)
            for (int x = 0; x < _n; x++)
            {
                int run = 0;
                for (int y = 0; y < _n; y++)
                {
                    run = _labels[GridIndex.Of(x, y, z, _n)] == label ? run + 1 : 0;
                    if (run < requiredRun)
                        continue;
                    columns++;
                    break;
                }
            }
            return columns;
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
