using System;
using System.Collections.Generic;
using Evolve.Simulation;
using UnityEngine;

namespace Evolve.Presentation
{
    /// <summary>Line chart of the best and mean fitness of each generation, drawn into a texture.</summary>
    public sealed class FitnessPlot : IDisposable
    {
        private static readonly Color32 Background = new Color32(20, 22, 26, 220);
        private static readonly Color32 Grid = new Color32(60, 64, 72, 255);
        private static readonly Color32 BestColor = new Color32(240, 150, 60, 255);
        private static readonly Color32 MeanColor = new Color32(90, 160, 240, 255);
        private const int GridLines = 4;

        private readonly Color32[] _pixels;
        private readonly int _width;
        private readonly int _height;

        public FitnessPlot(int width, int height)
        {
            _width = width;
            _height = height;
            _pixels = new Color32[width * height];
            Texture = new Texture2D(width, height, TextureFormat.RGBA32, false)
            {
                filterMode = FilterMode.Point,
                wrapMode = TextureWrapMode.Clamp,
            };
        }

        public Texture2D Texture { get; }

        /// <summary>Highest value on the vertical axis.</summary>
        public float Scale { get; private set; }

        public void Redraw(IReadOnlyList<GenerationReport> history)
        {
            Array.Fill(_pixels, Background);
            for (int i = 1; i < GridLines; i++)
                DrawLine(0, i * _height / GridLines, _width - 1, i * _height / GridLines, Grid);

            Scale = 1f;
            foreach (var stats in history)
                Scale = Mathf.Max(Scale, stats.BestFitness);

            if (history.Count >= 2)
            {
                DrawSeries(history, s => s.MeanFitness, MeanColor);
                DrawSeries(history, s => s.BestFitness, BestColor);
            }

            Texture.SetPixels32(_pixels);
            Texture.Apply(false);
        }

        public void Dispose() => UnityEngine.Object.Destroy(Texture);

        private void DrawSeries(IReadOnlyList<GenerationReport> history, Func<GenerationReport, float> value, Color32 color)
        {
            int last = history.Count - 1;
            int previousX = 0;
            int previousY = ToPixelY(value(history[0]));
            for (int i = 1; i <= last; i++)
            {
                int x = i * (_width - 1) / last;
                int y = ToPixelY(value(history[i]));
                DrawLine(previousX, previousY, x, y, color);
                previousX = x;
                previousY = y;
            }
        }

        private int ToPixelY(float value) => Mathf.Clamp(Mathf.RoundToInt(value / Scale * (_height - 1)), 0, _height - 1);

        private void DrawLine(int x0, int y0, int x1, int y1, Color32 color)
        {
            int dx = Math.Abs(x1 - x0);
            int dy = -Math.Abs(y1 - y0);
            int sx = x0 < x1 ? 1 : -1;
            int sy = y0 < y1 ? 1 : -1;
            int error = dx + dy;
            while (true)
            {
                _pixels[x0 + y0 * _width] = color;
                if (x0 == x1 && y0 == y1)
                    return;
                int doubled = 2 * error;
                if (doubled >= dy)
                {
                    error += dy;
                    x0 += sx;
                }
                if (doubled <= dx)
                {
                    error += dx;
                    y0 += sy;
                }
            }
        }
    }
}
