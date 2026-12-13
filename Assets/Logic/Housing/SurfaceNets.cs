using System;
using System.Collections.Generic;
using Unity.Mathematics;

namespace Evolve
{
    /// <summary>Makes a triangle mesh of the surface of a density field.</summary>
    /// <remarks>The space outside the grid counts as empty, thus the mesh is always closed.</remarks>
    public sealed class SurfaceNets
    {
        // Corner pairs of the 12 cell edges. Corner c is at offset (c & 1, (c >> 1) & 1, (c >> 2) & 1).
        private static readonly int[] EdgeCorners =
        {
            0, 1, 2, 3, 4, 5, 6, 7,
            0, 2, 1, 3, 4, 6, 5, 7,
            0, 4, 1, 5, 2, 6, 3, 7,
        };

        private readonly int _resolution;
        private readonly int _cellsPerAxis;
        private readonly int[] _cellVertex;
        private readonly float[] _corner = new float[8];
        private readonly List<int3> _vertexCell = new List<int3>();
        private readonly List<int> _edges = new List<int>();
        private readonly float3[] _neighborSum;
        private readonly int[] _neighborCount;

        public SurfaceNets(int resolution)
        {
            _resolution = resolution;
            _cellsPerAxis = resolution + 1;
            _cellVertex = new int[_cellsPerAxis * _cellsPerAxis * _cellsPerAxis];
            _neighborSum = new float3[_cellVertex.Length];
            _neighborCount = new int[_cellVertex.Length];
        }

        /// <summary>Makes the surface mesh of <paramref name="field"/>.</summary>
        /// <remarks>The vertices are in grid space: the center of voxel i is at (i + 0.5) * <paramref name="voxelSize"/>.</remarks>
        /// <param name="smoothingIterations">Number of passes of <see cref="Relax"/>. Zero keeps the vertices at the cell centers of the crossings.</param>
        public void Extract(float[] field, float voxelSize, int smoothingIterations, List<float3> vertices, List<int> triangles)
        {
            vertices.Clear();
            triangles.Clear();
            _vertexCell.Clear();
            _edges.Clear();
            PlaceVertices(field, voxelSize, vertices);
            ConnectQuads(field, triangles);
            for (int i = 0; i < smoothingIterations; i++)
                Relax(vertices, voxelSize);
        }

        /// <summary>Places one vertex in each cell that the surface crosses.</summary>
        private void PlaceVertices(float[] field, float voxelSize, List<float3> vertices)
        {
            // Cell c spans samples c to c + 1 on each axis.
            int last = _resolution - 1;
            for (int z = -1; z <= last; z++)
            for (int y = -1; y <= last; y++)
            for (int x = -1; x <= last; x++)
            {
                int mask = 0;
                for (int c = 0; c < 8; c++)
                {
                    float value = Sample(field, x + (c & 1), y + ((c >> 1) & 1), z + ((c >> 2) & 1));
                    _corner[c] = value;
                    if (value > 0f)
                        mask |= 1 << c;
                }

                int cell = CellIndex(new int3(x, y, z));
                if (mask == 0 || mask == 0xFF)
                {
                    _cellVertex[cell] = -1;
                    continue;
                }

                float3 sum = float3.zero;
                int crossings = 0;
                for (int e = 0; e < EdgeCorners.Length; e += 2)
                {
                    int a = EdgeCorners[e];
                    int b = EdgeCorners[e + 1];
                    if (((mask >> a) & 1) == ((mask >> b) & 1))
                        continue;

                    float t = _corner[a] / (_corner[a] - _corner[b]);
                    sum += math.lerp(CornerOffset(a), CornerOffset(b), t);
                    crossings++;
                }

                float3 sample = new float3(x, y, z) + sum / crossings;
                _cellVertex[cell] = vertices.Count;
                _vertexCell.Add(new int3(x, y, z));
                vertices.Add((sample + 0.5f) * voxelSize);
            }
        }

        /// <summary>Adds one quad for each grid edge that the surface crosses.</summary>
        private void ConnectQuads(float[] field, List<int> triangles)
        {
            int last = _resolution - 1;
            for (int z = -1; z <= last; z++)
            for (int y = -1; y <= last; y++)
            for (int x = -1; x <= last; x++)
            {
                var p = new int3(x, y, z);
                bool inside = Sample(field, p) > 0f;

                for (int axis = 0; axis < 3; axis++)
                {
                    int axisU = (axis + 1) % 3;
                    int axisV = (axis + 2) % 3;
                    if (p[axisU] < 0 || p[axisV] < 0)
                        continue;

                    if (inside == Sample(field, p + Unit(axis)) > 0f)
                        continue;

                    int3 u = Unit(axisU);
                    int3 v = Unit(axisV);
                    int v00 = _cellVertex[CellIndex(p - u - v)];
                    int v10 = _cellVertex[CellIndex(p - v)];
                    int v11 = _cellVertex[CellIndex(p)];
                    int v01 = _cellVertex[CellIndex(p - u)];

                    // Counterclockwise in (u, v) gives a normal along +axis, which is outward when the start sample is inside.
                    if (inside)
                        AddQuad(triangles, v00, v10, v11, v01);
                    else
                        AddQuad(triangles, v00, v01, v11, v10);
                    AddQuadEdges(v00, v10, v11, v01);
                }
            }
        }

        /// <summary>Moves each vertex to the mean of its neighbors.</summary>
        /// <remarks>A vertex stays in its cell, thus the mesh stays near the voxels. A vertex below the first layer of voxels stays on the ground.</remarks>
        private void Relax(List<float3> vertices, float voxelSize)
        {
            int count = vertices.Count;
            Array.Clear(_neighborSum, 0, count);
            Array.Clear(_neighborCount, 0, count);
            for (int e = 0; e < _edges.Count; e += 2)
            {
                int a = _edges[e];
                int b = _edges[e + 1];
                _neighborSum[a] += vertices[b];
                _neighborSum[b] += vertices[a];
                _neighborCount[a]++;
                _neighborCount[b]++;
            }

            for (int i = 0; i < count; i++)
            {
                if (_neighborCount[i] == 0)
                    continue;

                float3 cellMin = ((float3)_vertexCell[i] + 0.5f) * voxelSize;
                float3 p = math.clamp(_neighborSum[i] / _neighborCount[i], cellMin, cellMin + voxelSize);
                if (_vertexCell[i].y < 0)
                    p.y = vertices[i].y;
                vertices[i] = p;
            }
        }

        private void AddQuadEdges(int a, int b, int c, int d)
        {
            _edges.Add(a); _edges.Add(b);
            _edges.Add(b); _edges.Add(c);
            _edges.Add(c); _edges.Add(d);
            _edges.Add(d); _edges.Add(a);
        }

        private static void AddQuad(List<int> triangles, int a, int b, int c, int d)
        {
            triangles.Add(a);
            triangles.Add(b);
            triangles.Add(c);
            triangles.Add(a);
            triangles.Add(c);
            triangles.Add(d);
        }

        private float Sample(float[] field, int3 p) => Sample(field, p.x, p.y, p.z);

        private float Sample(float[] field, int x, int y, int z)
        {
            if ((uint)x >= (uint)_resolution || (uint)y >= (uint)_resolution || (uint)z >= (uint)_resolution)
                return House.EmptyFieldValue;
            return field[GridIndex.Of(x, y, z, _resolution)];
        }

        private int CellIndex(int3 cell) => GridIndex.Of(cell.x + 1, cell.y + 1, cell.z + 1, _cellsPerAxis);

        private static float3 CornerOffset(int c) => new float3(c & 1, (c >> 1) & 1, (c >> 2) & 1);

        private static int3 Unit(int axis) => new int3(axis == 0 ? 1 : 0, axis == 1 ? 1 : 0, axis == 2 ? 1 : 0);
    }
}
