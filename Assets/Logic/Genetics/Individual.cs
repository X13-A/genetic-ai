namespace Evolve
{
    /// <summary>One house of the population: its genome and the result of its evaluation.</summary>
    public sealed class Individual
    {
        public Individual(Genome genome)
        {
            Genome = genome;
        }

        public Genome Genome { get; }

        /// <summary>Score to maximize, in m/s. See <see cref="FitnessFunction"/>.</summary>
        public float Fitness { get; set; }

        /// <summary>Result of the wind test. Not set for an individual read from a run file.</summary>
        public WindResult Wind { get; set; }
    }
}
