using System;
using System.IO;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace CgPracticalLab.Core
{
    /// <summary>
    /// デスクトップアプリ自身の設定。
    /// 保存先: %APPDATA%\CGPracticalLab\settings.json
    /// </summary>
    public sealed class AppSettings
    {
        [JsonPropertyName("unityProjectPath")]
        public string UnityProjectPath { get; set; }

        [JsonIgnore]
        public string FilePath { get; private set; }

        public static string SettingsDirectory(string roamingAppDataDir)
        {
            return Path.Combine(roamingAppDataDir, "CGPracticalLab");
        }

        public static AppSettings Load(string roamingAppDataDir)
        {
            string dir = SettingsDirectory(roamingAppDataDir);
            string path = Path.Combine(dir, "settings.json");
            var settings = new AppSettings { FilePath = path };
            try
            {
                if (File.Exists(path))
                {
                    var loaded = JsonSerializer.Deserialize<AppSettings>(File.ReadAllText(path));
                    if (loaded != null)
                    {
                        settings.UnityProjectPath = loaded.UnityProjectPath;
                    }
                }
            }
            catch (Exception)
            {
                // 壊れた設定ファイルで起動を止めない。初期値で続行する。
            }
            return settings;
        }

        public void Save()
        {
            string dir = Path.GetDirectoryName(FilePath);
            if (!string.IsNullOrEmpty(dir))
            {
                Directory.CreateDirectory(dir);
            }
            var options = new JsonSerializerOptions { WriteIndented = true };
            File.WriteAllText(FilePath, JsonSerializer.Serialize(this, options));
        }
    }
}
