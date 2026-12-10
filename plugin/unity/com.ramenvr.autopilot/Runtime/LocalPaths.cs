using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;

namespace Autopilot.Playtest
{
    /// <summary>Local paths and process announcements used by the agent service.</summary>
    public static class LocalPaths
    {
        public const string OwnBrainFile = "brain.json";
        public const string FolderName = "Autopilot";
        public static string FolderOverride;

        public static string SettingsFolder()
        {
            var home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            if (RuntimeInformation.IsOSPlatform(OSPlatform.Windows))
            {
                var local = Environment.GetEnvironmentVariable("LOCALAPPDATA");
                return string.IsNullOrEmpty(local) ? Path.Combine(home, "AppData", "Local") : local;
            }
            if (RuntimeInformation.IsOSPlatform(OSPlatform.OSX)) return Path.Combine(home, "Library", "Application Support");
            var xdg = Environment.GetEnvironmentVariable("XDG_CONFIG_HOME");
            return string.IsNullOrEmpty(xdg) ? Path.Combine(home, ".config") : xdg;
        }

        public static string Folder() => FolderOverride ?? Path.Combine(SettingsFolder(), FolderName);

        public static string AnnouncedUrl(string file) => Announced(file, out _);

        public static string Announced(string file, out int pid)
        {
            pid = 0;
            try
            {
                var path = Path.Combine(Folder(), file);
                if (!File.Exists(path)) return null;
                var url = ParseAnnouncement(File.ReadAllText(path), out var announcedPid);
                if (url == null || !Running(announcedPid)) return null;
                pid = announcedPid;
                return url;
            }
            catch (Exception)
            {
                return null;
            }
        }

        public static string ParseAnnouncement(string text, out int pid)
        {
            pid = 0;
            try
            {
                if (!(Json.Parse(text ?? "") is Dictionary<string, object> said)) return null;
                var url = Json.Str(said, "url");
                var announcedPid = (int)Json.Num(said, "pid", 0);
                if (string.IsNullOrEmpty(url) || announcedPid <= 0) return null;
                if (!url.StartsWith("ws://127.0.0.1:") && !url.StartsWith("ws://localhost:")) return null;
                pid = announcedPid;
                return url;
            }
            catch (Exception)
            {
                return null;
            }
        }

        public static bool Running(int pid)
        {
            try
            {
                using (var process = Process.GetProcessById(pid)) return !process.HasExited;
            }
            catch (Exception)
            {
                return false;
            }
        }
    }
}
