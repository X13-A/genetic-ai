using System;

namespace Evolve.Genetics
{
    [Serializable]
    public sealed class GaSettings
    {
        public int seed = 1;
        public int populationSize = 100;
        public int tournamentSize = 3;
        public int eliteCount = 2;

        /// <summary>How far a child gene can go outside the range of its two parent genes, as a fraction of that range.</summary>
        public float blendAlpha = 0.5f;

        /// <summary>Probability that a gene mutates.</summary>
        public float mutationRate = 0.05f;

        /// <summary>Standard deviation of a gene mutation.</summary>
        public float mutationSigma = 0.1f;

        public GaSettings Clone() => (GaSettings)MemberwiseClone();
    }
}
