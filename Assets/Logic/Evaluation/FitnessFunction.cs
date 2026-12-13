using Unity.Mathematics;

namespace Evolve
{
    public static class FitnessFunction
    {
        /// <summary>Returns the fitness of a house: its critical wind speed, in m/s, after the penalties.</summary>
        /// <param name="wood">Wood that the builder has, in m³. With less wood than the wall volume, the house is weaker.</param>
        /// <param name="resistance">Factor on the forces that keep the house in place, from other sources than the wood.</param>
        /// <remarks>
        /// A house with less interior than the minimum gets a penalty. The factor goes from the penalty floor, without interior,
        /// to 1 at the minimum interior volume, with the square of the volume ratio.
        /// </remarks>
        public static float Score(House house, WindResult wind, HouseSettings settings, float wood, float resistance = 1f)
        {
            float quality = house.WallVolume > 0f ? math.saturate(wood / house.WallVolume) : 0f;
            float ratio = settings.minInteriorVolume > 0f ? math.saturate(house.InteriorVolume / settings.minInteriorVolume) : 1f;
            float floor = math.saturate(settings.volumePenaltyFloor);
            float size = floor + (1f - floor) * ratio * ratio;

            // The critical pressure is proportional to the forces that keep the house in place, thus the speed to their square root.
            return wind.CriticalSpeed * math.sqrt(quality * resistance) * size;
        }
    }
}
