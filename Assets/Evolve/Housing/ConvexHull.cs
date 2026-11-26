using System.Collections.Generic;
using Unity.Mathematics;

namespace Evolve.Housing
{
    public static class ConvexHull
    {
        private static readonly Comparer<float2> LexicographicOrder = Comparer<float2>.Create((a, b) =>
        {
            int order = a.x.CompareTo(b.x);
            return order != 0 ? order : a.y.CompareTo(b.y);
        });

        /// <summary>Computes the smallest convex outline that contains all the points.</summary>
        /// <remarks>
        /// The hull is counterclockwise and has no collinear points. This method sorts <paramref name="points"/>.
        /// </remarks>
        public static void Compute(List<float2> points, List<float2> hull)
        {
            hull.Clear();
            if (points.Count < 3)
            {
                hull.AddRange(points);
                return;
            }

            points.Sort(LexicographicOrder);

            for (int i = 0; i < points.Count; i++)
                Push(hull, points[i], 2);

            int lowerCount = hull.Count + 1;
            for (int i = points.Count - 2; i >= 0; i--)
                Push(hull, points[i], lowerCount);

            hull.RemoveAt(hull.Count - 1);
        }

        private static void Push(List<float2> hull, float2 point, int minCount)
        {
            while (hull.Count >= minCount && Cross(hull[hull.Count - 2], hull[hull.Count - 1], point) <= 0f)
                hull.RemoveAt(hull.Count - 1);
            hull.Add(point);
        }

        private static float Cross(float2 o, float2 a, float2 b) => (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x);
    }
}
