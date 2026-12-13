using System;
using UnityEngine;

namespace Evolve.Unity
{
    [Serializable]
    public sealed class IslandSettings
    {
        [Min(1)] public int daysPerYear = 365;

        [Tooltip("Real time of one day, in seconds.")]
        [Min(0f)] public float secondsPerDay = 0.2f;

        [Tooltip("Days before a harvested tree has apples again.")]
        [Min(1)] public int appleRegrowDays = 10;

        [Min(1)] public int applesPerHarvest = 5;

        [Tooltip("Wood that one tree gives, in m³.")]
        [Min(0f)] public float woodPerTree = 1f;

        [Tooltip("Largest increase of the house resistance that apples give. 0.5 makes the house up to 50% stronger.")]
        [Min(0f)] public float appleBonus = 0.5f;

        [Tooltip("Number of apples that gives half of the apple bonus.")]
        [Min(1f)] public float appleReference = 50f;

        [Tooltip("Increase of the wind speed for each meter above the sea level, as a fraction.")]
        [Min(0f)] public float windGainPerMeter = 0.005f;

        public float seaLevel;

        [Tooltip("Time that the houses stay visible after the storm, in seconds.")]
        [Min(0f)] public float stormSeconds = 3f;

        [Tooltip("Layers of the island ground. Do not include the trees.")]
        public LayerMask groundMask = ~0;
    }
}
