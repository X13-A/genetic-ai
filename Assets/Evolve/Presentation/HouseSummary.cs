namespace Evolve.Presentation
{
    internal static class HouseSummary
    {
        public static string Describe(HouseView view)
        {
            var house = view.House;
            if (house == null)
                return "-";
            return $"{view.Wind.CriticalSpeed:F1} m/s ({view.Wind.FailureMode}), " +
                   $"wall {house.WallVolume:F1} / {view.MaterialBudget:F1} m³, " +
                   $"{house.Structure.Mass / 1000f:F1} t, {house.LivableArea:F1} m² livable";
        }
    }
}
