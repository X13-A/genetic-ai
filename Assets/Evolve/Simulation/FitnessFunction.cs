namespace Evolve.Simulation
{
    /// <summary>Gives the fitness of a house: its critical wind speed, in m/s.</summary>
    /// <remarks>The fitness is 0 if the house is not habitable or uses more wall material than the budget.</remarks>
    public static class FitnessFunction
    {
        public static float Score(bool isHabitable, bool isWithinBudget, float criticalSpeed)
        {
            return isHabitable && isWithinBudget ? criticalSpeed : 0f;
        }
    }
}
