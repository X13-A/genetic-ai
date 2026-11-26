using Evolve.Core;

namespace Evolve.Genetics
{
    public readonly struct RecordedIndividual
    {
        public RecordedIndividual(Genome genome, float fitness)
        {
            Genome = genome;
            Fitness = fitness;
        }

        public Genome Genome { get; }

        public float Fitness { get; }
    }
}
