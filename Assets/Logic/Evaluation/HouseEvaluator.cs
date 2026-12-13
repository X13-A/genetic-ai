namespace Evolve
{
    /// <summary>Evaluates how well the house of a genome resists the wind. The wood comes from the material budget.</summary>
    /// <remarks>Not thread safe: an instance reuses its buffers.</remarks>
    public sealed class HouseEvaluator
    {
        private readonly HouseSettings _settings;
        private readonly HouseBuilder _builder;
        private readonly WindEvaluator _wind;
        private readonly House _house;

        public HouseEvaluator(HouseSettings houseSettings, WindSettings windSettings)
        {
            _settings = houseSettings;
            _builder = new HouseBuilder(houseSettings);
            _wind = new WindEvaluator(windSettings);
            _house = _builder.CreateHouse();
        }

        public void Evaluate(Individual individual)
        {
            _builder.Build(individual.Genome, _house);
            individual.Wind = _wind.Evaluate(_house.Structure);
            individual.Fitness = FitnessFunction.Score(_house, individual.Wind, _settings, _settings.materialBudget);
        }
    }
}
