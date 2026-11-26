using Unity.Mathematics;
using Random = Unity.Mathematics.Random;

namespace Evolve.Core
{
    public static class RandomExtensions
    {
        /// <summary>Returns a random value from the standard normal distribution (mean 0, standard deviation 1).</summary>
        public static float NextGaussian(ref this Random rng)
        {
            float u1 = 1f - rng.NextFloat();
            float u2 = rng.NextFloat();
            return math.sqrt(-2f * math.log(u1)) * math.cos(2f * math.PI * u2);
        }
    }
}
