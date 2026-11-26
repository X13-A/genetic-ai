using Evolve.Core;
using Evolve.Genetics;
using Evolve.Housing;
using Evolve.Wind;

namespace Evolve.Simulation
{
    /// <summary>Evaluates how well the house of a genome resists the wind.</summary>
    /// <remarks>Not thread safe: an instance reuses its buffers.</remarks>
    public sealed class HouseGenomeEvaluator : IGenomeEvaluator<HouseEvaluation>
    {
        private readonly HouseBuilder _builder;
        private readonly WindEvaluator _wind;
        private readonly House _house;
        private readonly float _materialBudget;

        public HouseGenomeEvaluator(HouseSettings houseSettings, WindSettings windSettings)
        {
            _builder = new HouseBuilder(houseSettings);
            _wind = new WindEvaluator(windSettings);
            _house = _builder.CreateHouse();
            _materialBudget = houseSettings.materialBudget;
        }

        public HouseEvaluation Evaluate(Genome genome)
        {
            _builder.Build(genome, _house);
            float volume = _house.WallVolume;
            bool isWithinBudget = volume <= _materialBudget;
            if (!_house.IsHabitable || !isWithinBudget)
                return new HouseEvaluation(_house.IsHabitable, isWithinBudget, volume, default);

            return new HouseEvaluation(true, true, volume, _wind.Evaluate(_house.Structure));
        }
    }
}
