namespace Evolve.Genetics
{
    /// <summary>Binary format of a run file, which keeps all the generations of a run.</summary>
    /// <remarks>
    /// The header holds the population size, the genome length and free-form metadata.
    /// Each generation is a fixed-size record: the generation number, then the fitness and the genome
    /// of each individual, from the best to the worst.
    /// </remarks>
    internal static class RunFile
    {
        public const int Magic = 0x4F564548; // "HEVO"
        public const int Version = 1;

        public static long RecordSize(int populationSize, int genomeLength) =>
            sizeof(int) + (long)populationSize * (sizeof(float) + (long)genomeLength * sizeof(float));
    }
}
