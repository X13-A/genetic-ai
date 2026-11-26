namespace Evolve.Genetics
{
    /// <summary>Result of the evaluation of a genome.</summary>
    public interface IEvaluation
    {
        /// <summary>Score to maximize.</summary>
        float Fitness { get; }
    }
}
