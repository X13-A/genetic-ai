namespace Evolve.Unity
{
    internal static class HouseSummary
    {
        public static string Describe(HouseView view)
        {
            var house = view.House;
            if (house == null)
                return "-";
            return $"{view.Wind.CriticalSpeed:F1} m/s ({view.Wind.FailureMode}), " +
                   $"interior {house.InteriorVolume:F1} m³, wall {house.WallVolume:F1} m³, " +
                   $"{house.Structure.Mass / 1000f:F1} t";
        }
    }
}
