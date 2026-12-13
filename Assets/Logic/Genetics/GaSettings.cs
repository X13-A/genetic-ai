using System;

namespace Evolve
{
    [Serializable]
    public sealed class GaSettings
    {
        public int seed = 1;
        public int populationSize = 100;

        /// <summary>Number of random candidates for each parent. The best candidate is the parent.</summary>
        public int tournamentSize = 3;

        /// <summary>Number of best individuals that go to the next generation without change.</summary>
        public int eliteCount = 10;

        /// <summary>Probability that a gene flips. When 0 or less, the rate is 1 / genome length.</summary>
        public float mutationRate;

        public GaSettings Clone() => (GaSettings)MemberwiseClone();
    }
}
