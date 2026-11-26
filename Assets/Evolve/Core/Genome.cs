using System;

namespace Evolve.Core
{
    /// <summary>The genes of one individual.</summary>
    public sealed class Genome
    {
        public const float MinWeight = -1f;
        public const float MaxWeight = 1f;

        private readonly float[] _weights;

        public Genome(float[] weights)
        {
            _weights = weights ?? throw new ArgumentNullException(nameof(weights));
        }

        public int Length => _weights.Length;

        public float this[int index] => _weights[index];

        public ReadOnlySpan<float> Weights => _weights;
    }
}
