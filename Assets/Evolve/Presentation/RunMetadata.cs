using System;
using Evolve.Genetics;
using Evolve.Housing;
using Evolve.Wind;
using UnityEngine;

namespace Evolve.Presentation
{
    /// <summary>Settings of a run, stored as JSON in the run file header.</summary>
    [Serializable]
    public sealed class RunMetadata
    {
        public HouseSettings house;
        public WindSettings wind;
        public GaSettings ga;

        public RunMetadata(HouseSettings house, WindSettings wind, GaSettings ga)
        {
            this.house = house;
            this.wind = wind;
            this.ga = ga;
        }

        public string ToJson() => JsonUtility.ToJson(this, true);

        public static RunMetadata FromJson(string json) => JsonUtility.FromJson<RunMetadata>(json);
    }
}
