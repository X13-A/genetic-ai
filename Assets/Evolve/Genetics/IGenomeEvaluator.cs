using Evolve.Core;

namespace Evolve.Genetics
{
    /// <summary>Evaluates genomes.</summary>
    /// <remarks>Each worker thread gets its own instance. The same genome must always give the same result.</remarks>
    public interface IGenomeEvaluator<TEvaluation>
        where TEvaluation : struct, IEvaluation
    {
        TEvaluation Evaluate(Genome genome);
    }
}
