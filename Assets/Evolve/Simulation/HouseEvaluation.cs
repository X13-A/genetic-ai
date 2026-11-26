using Evolve.Genetics;
using Evolve.Wind;

namespace Evolve.Simulation
{
    public readonly struct HouseEvaluation : IEvaluation
    {
        public HouseEvaluation(bool isHabitable, bool isWithinBudget, float wallVolume, WindResult wind)
        {
            IsHabitable = isHabitable;
            IsWithinBudget = isWithinBudget;
            WallVolume = wallVolume;
            Wind = wind;
        }

        public bool IsHabitable { get; }

        public bool IsWithinBudget { get; }

        /// <summary>Volume of the walls, in m³.</summary>
        public float WallVolume { get; }

        public WindResult Wind { get; }

        public bool IsValid => IsHabitable && IsWithinBudget;

        /// <summary>See <see cref="FitnessFunction"/>.</summary>
        public float Fitness => FitnessFunction.Score(IsHabitable, IsWithinBudget, Wind.CriticalSpeed);
    }
}
