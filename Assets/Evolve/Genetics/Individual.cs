using Evolve.Core;

namespace Evolve.Genetics
{
    public sealed class Individual<TEvaluation>
        where TEvaluation : struct, IEvaluation
    {
        public Individual(Genome genome)
        {
            Genome = genome;
        }

        public Genome Genome { get; }

        public TEvaluation Evaluation { get; internal set; }

        public float Fitness => Evaluation.Fitness;
    }
}
