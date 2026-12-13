using System;

namespace Evolve
{
    /// <summary>The genes of one individual. Each gene is on or off.</summary>
    public sealed class Genome
    {
        private readonly bool[] _genes;

        public Genome(bool[] genes)
        {
            _genes = genes ?? throw new ArgumentNullException(nameof(genes));
        }

        public int Length => _genes.Length;

        public bool this[int index] => _genes[index];

        public ReadOnlySpan<bool> Genes => _genes;
    }
}
