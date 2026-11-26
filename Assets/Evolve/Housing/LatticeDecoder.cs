using System;
using Unity.Mathematics;

namespace Evolve.Housing
{
    /// <summary>Converts the weights of a genome into a smooth density value for each voxel.</summary>
    /// <remarks>The weights are the control points of a cubic B-spline volume.</remarks>
    public sealed class LatticeDecoder
    {
        private const int Taps = 4;

        private readonly int _lattice;
        private readonly int _grid;
        private readonly int[] _taps;
        private readonly float[] _basis;
        private readonly float[] _passX;
        private readonly float[] _passY;

        public LatticeDecoder(int latticeResolution, int gridResolution)
        {
            if (latticeResolution < 2) throw new ArgumentOutOfRangeException(nameof(latticeResolution));
            if (gridResolution < 1) throw new ArgumentOutOfRangeException(nameof(gridResolution));

            _lattice = latticeResolution;
            _grid = gridResolution;
            _taps = new int[_grid * Taps];
            _basis = new float[_grid * Taps];
            _passX = new float[_grid * _lattice * _lattice];
            _passY = new float[_grid * _grid * _lattice];

            for (int g = 0; g < _grid; g++)
            {
                float t = (g + 0.5f) / _grid * (_lattice - 1);
                int i = math.min((int)t, _lattice - 2);
                float f = t - i;
                float f2 = f * f;
                float f3 = f2 * f;
                float u = 1f - f;

                _basis[g * Taps + 0] = u * u * u / 6f;
                _basis[g * Taps + 1] = (3f * f3 - 6f * f2 + 4f) / 6f;
                _basis[g * Taps + 2] = (-3f * f3 + 3f * f2 + 3f * f + 1f) / 6f;
                _basis[g * Taps + 3] = f3 / 6f;

                for (int k = 0; k < Taps; k++)
                    _taps[g * Taps + k] = math.clamp(i - 1 + k, 0, _lattice - 1);
            }
        }

        public int WeightCount => _lattice * _lattice * _lattice;

        public int SampleCount => _grid * _grid * _grid;

        public void Decode(ReadOnlySpan<float> weights, Span<float> field)
        {
            if (weights.Length != WeightCount) throw new ArgumentException("Wrong number of lattice weights.", nameof(weights));
            if (field.Length != SampleCount) throw new ArgumentException("Wrong field size.", nameof(field));

            int n = _lattice;
            int g = _grid;

            for (int z = 0; z < n; z++)
            for (int y = 0; y < n; y++)
            for (int x = 0; x < g; x++)
                _passX[x + g * (y + n * z)] = Convolve(x, weights, n * (y + n * z), 1);

            for (int z = 0; z < n; z++)
            for (int y = 0; y < g; y++)
            for (int x = 0; x < g; x++)
                _passY[x + g * (y + g * z)] = Convolve(y, _passX, x + g * n * z, g);

            for (int z = 0; z < g; z++)
            for (int y = 0; y < g; y++)
            for (int x = 0; x < g; x++)
                field[x + g * (y + g * z)] = Convolve(z, _passY, x + g * y, g * g);
        }

        /// <summary>Returns the smoothed value at <paramref name="sample"/>, along one axis.</summary>
        private float Convolve(int sample, ReadOnlySpan<float> source, int start, int stride)
        {
            int offset = sample * Taps;
            float sum = 0f;
            for (int k = offset; k < offset + Taps; k++)
                sum += _basis[k] * source[start + _taps[k] * stride];
            return sum;
        }
    }
}
