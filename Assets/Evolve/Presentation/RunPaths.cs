using System;
using System.IO;
using System.Linq;
using UnityEngine;

namespace Evolve.Presentation
{
    public static class RunPaths
    {
        public const string Extension = ".hevo";

        /// <summary>The Runs folder, next to the Assets folder. Call from the main thread.</summary>
        public static string Directory => Path.GetFullPath(Path.Combine(Application.dataPath, "..", "Runs"));

        public static string CreateNew() => Path.Combine(Directory, $"run_{DateTime.Now:yyyyMMdd_HHmmss}{Extension}");

        /// <summary>Returns the path of the most recent run file, or null if there is none.</summary>
        public static string FindLatest()
        {
            if (!System.IO.Directory.Exists(Directory))
                return null;

            return new DirectoryInfo(Directory)
                .GetFiles("*" + Extension)
                .OrderByDescending(file => file.LastWriteTimeUtc)
                .Select(file => file.FullName)
                .FirstOrDefault();
        }
    }
}
