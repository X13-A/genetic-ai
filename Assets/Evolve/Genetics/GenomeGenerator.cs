using Evolve.Core;
using Random = Unity.Mathematics.Random;

namespace Evolve.Genetics
{
    /// <summary>Creates a genome of the initial population.</summary>
    public delegate Genome GenomeGenerator(ref Random rng);
}
