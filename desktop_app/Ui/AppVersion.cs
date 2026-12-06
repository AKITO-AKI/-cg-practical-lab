using System;
using System.Reflection;

namespace CgPracticalLab
{
    /// <summary>
    /// アプリの表示バージョン。csproj の Version /
    /// InformationalVersion（v0.1.2）を正本とし、画面表示は
    /// ここから取る（表示箇所ごとに文字列を書かない）。
    /// </summary>
    public static class AppVersion
    {
        /// <summary>表示用バージョン（例: "v0.1.2"）。</summary>
        public static string Display
        {
            get
            {
                var assembly = Assembly.GetExecutingAssembly();
                var info = assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>();
                string version = info != null ? info.InformationalVersion : null;
                if (string.IsNullOrEmpty(version))
                {
                    var v = assembly.GetName().Version;
                    version = v != null ? v.ToString(3) : "0.0.0";
                }
                // "+<コミットハッシュ>" 等の付加情報は表示しない
                int plus = version.IndexOf('+');
                if (plus >= 0)
                {
                    version = version.Substring(0, plus);
                }
                return "v" + version;
            }
        }
    }
}
