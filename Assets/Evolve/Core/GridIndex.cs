using System.Runtime.CompilerServices;

namespace Evolve.Core
{
    /// <summary>Converts the 3D coordinates of a cell in a cubic grid to an array index.</summary>
    /// <remarks>X is the fastest axis. Y is the vertical axis.</remarks>
    public static class GridIndex
    {
        [MethodImpl(MethodImplOptions.AggressiveInlining)]
        public static int Of(int x, int y, int z, int resolution) => x + resolution * (y + resolution * z);
    }
}
