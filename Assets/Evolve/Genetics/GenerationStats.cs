namespace Evolve.Genetics
{
    public readonly struct GenerationStats
    {
        public GenerationStats(int generation, float bestFitness, float meanFitness)
        {
            Generation = generation;
            BestFitness = bestFitness;
            MeanFitness = meanFitness;
        }

        public int Generation { get; }

        public float BestFitness { get; }

        public float MeanFitness { get; }
    }
}
