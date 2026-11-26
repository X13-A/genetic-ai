using Evolve.Genetics;
using Evolve.Housing;
using Evolve.Wind;
using UnityEngine;

namespace Evolve.Presentation
{
    [CreateAssetMenu(fileName = "SimulationConfig", menuName = "Evolve/Simulation Config")]
    public sealed class SimulationConfig : ScriptableObject
    {
        [SerializeField] private HouseSettings _house = new HouseSettings();
        [SerializeField] private WindSettings _wind = new WindSettings();
        [SerializeField] private GaSettings _ga = new GaSettings();

        public HouseSettings House => _house;

        public WindSettings Wind => _wind;

        public GaSettings Ga => _ga;
    }
}
