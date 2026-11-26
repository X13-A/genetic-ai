using System.IO;
using UnityEngine;

namespace Evolve.Presentation
{
    /// <summary>Shows the progress of a <see cref="SimulationRunner"/> and a chart of its fitness.</summary>
    public sealed class SimulationHud : MonoBehaviour
    {
        private const float Margin = 10f;
        private const float PanelWidth = 320f;
        private const int PlotHeight = 140;

        [SerializeField] private SimulationRunner _runner;

        private FitnessPlot _plot;
        private int _plottedCount = -1;

        private void Awake()
        {
            _plot = new FitnessPlot((int)PanelWidth, PlotHeight);
        }

        private void OnDestroy()
        {
            _plot.Dispose();
        }

        private void Update()
        {
            if (_runner == null || _runner.History.Count == _plottedCount)
                return;
            _plottedCount = _runner.History.Count;
            _plot.Redraw(_runner.History);
        }

        private void OnGUI()
        {
            if (_runner == null || _runner.History.Count == 0)
                return;

            var report = _runner.History[_runner.History.Count - 1];
            var view = _runner.BestHouseView;
            string status = _runner.IsRunning ? "running" : "stopped";
            string run = _runner.RunPath != null ? Path.GetFileName(_runner.RunPath) : "not recorded";

            string text =
                $"Generation {report.Generation} / {_runner.MaxGenerations} ({status})\n" +
                $"Best: {report.BestFitness:F1} m/s    Mean: {report.MeanFitness:F1} m/s\n" +
                $"Run: {run}";

            var area = new Rect(Margin, Margin, PanelWidth, 100f);
            GUI.Box(new Rect(area.x - 4f, area.y - 4f, area.width + 8f, area.height + PlotHeight + 30f), GUIContent.none);
            GUI.Label(area, text);

            var plotArea = new Rect(area.x, area.yMax, PanelWidth, PlotHeight);
            GUI.DrawTexture(plotArea, _plot.Texture);
            GUI.Label(new Rect(plotArea.x, plotArea.yMax, PanelWidth, 20f),
                $"<color=#F0963C>best</color>  <color=#5AA0F0>mean</color>   max {_plot.Scale:F0} m/s");
        }
    }
}
