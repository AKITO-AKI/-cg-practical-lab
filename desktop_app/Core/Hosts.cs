using System;
using System.Collections.Generic;
using System.IO;

namespace CgPracticalLab.Core
{
    /// <summary>
    /// ホストアプリ（Blender / Unity / After Effects）の検出と、
    /// 進捗ファイルの場所の解決。
    /// 検出ロジックはインストーラー（windows_setup.ps1）からの移植で、
    /// 優先順位も同じ:
    ///   Blender: 環境変数 CPL_BLENDER_BIN → %ProgramFiles%\Blender Foundation\
    ///            の "Blender *" フォルダ（名前の降順＝新しい順）→
    ///            バージョンなしフォルダ → PATH
    ///   AE     : 環境変数 CPL_AE_APP_DIR → %ProgramFiles%\Adobe\
    ///            の "Adobe After Effects *"（辞書順で最後＝最新）
    /// テストしやすいよう、基準フォルダは引数で差し替えられる。
    /// </summary>
    public static class HostDetection
    {
        public static string DefaultProgramFiles
        {
            get { return Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles); }
        }

        /// <summary>blender.exe のパス。見つからなければ null。</summary>
        public static string FindBlender(string programFilesDir)
        {
            string fromEnv = Environment.GetEnvironmentVariable("CPL_BLENDER_BIN");
            if (!string.IsNullOrEmpty(fromEnv) && File.Exists(fromEnv))
            {
                return fromEnv;
            }
            if (!string.IsNullOrEmpty(programFilesDir))
            {
                string baseDir = Path.Combine(programFilesDir, "Blender Foundation");
                if (Directory.Exists(baseDir))
                {
                    var versioned = new List<string>();
                    foreach (var dir in Directory.GetDirectories(baseDir))
                    {
                        if (Path.GetFileName(dir).StartsWith("Blender ", StringComparison.Ordinal))
                        {
                            versioned.Add(dir);
                        }
                    }
                    versioned.Sort(StringComparer.Ordinal);
                    versioned.Reverse(); // 名前の降順（新しい順）
                    foreach (var dir in versioned)
                    {
                        string exe = Path.Combine(dir, "blender.exe");
                        if (File.Exists(exe))
                        {
                            return exe;
                        }
                    }
                    string plain = Path.Combine(baseDir, "Blender", "blender.exe");
                    if (File.Exists(plain))
                    {
                        return plain;
                    }
                }
            }
            return FindOnPath("blender.exe") ?? FindOnPath("blender");
        }

        /// <summary>AE の ScriptUI Panels フォルダ。見つからなければ null。</summary>
        public static string FindAePanelsDir(string programFilesDir)
        {
            string fromEnv = Environment.GetEnvironmentVariable("CPL_AE_APP_DIR");
            if (!string.IsNullOrEmpty(fromEnv))
            {
                return Path.Combine(fromEnv, "Support Files", "Scripts", "ScriptUI Panels");
            }
            if (string.IsNullOrEmpty(programFilesDir))
            {
                return null;
            }
            string adobe = Path.Combine(programFilesDir, "Adobe");
            if (!Directory.Exists(adobe))
            {
                return null;
            }
            var candidates = new List<string>();
            foreach (var dir in Directory.GetDirectories(adobe))
            {
                if (Path.GetFileName(dir).StartsWith("Adobe After Effects ", StringComparison.Ordinal))
                {
                    candidates.Add(dir);
                }
            }
            candidates.Sort(StringComparer.Ordinal);
            string best = null;
            foreach (var dir in candidates)
            {
                string scripts = Path.Combine(dir, "Support Files", "Scripts");
                if (Directory.Exists(scripts))
                {
                    best = Path.Combine(scripts, "ScriptUI Panels");
                }
            }
            return best;
        }

        /// <summary>
        /// Unity Hub と Editor の検出（情報表示用。セットアップ対象ではない）。
        /// </summary>
        public static void FindUnity(string programFilesDir, out string hubExe, out List<string> editorExes)
        {
            hubExe = null;
            editorExes = new List<string>();
            if (string.IsNullOrEmpty(programFilesDir))
            {
                return;
            }
            string hub = Path.Combine(programFilesDir, "Unity Hub", "Unity Hub.exe");
            if (File.Exists(hub))
            {
                hubExe = hub;
            }
            string editorRoot = Path.Combine(programFilesDir, "Unity", "Hub", "Editor");
            if (Directory.Exists(editorRoot))
            {
                var versions = new List<string>(Directory.GetDirectories(editorRoot));
                versions.Sort(StringComparer.Ordinal);
                foreach (var versionDir in versions)
                {
                    string exe = Path.Combine(versionDir, "Editor", "Unity.exe");
                    if (File.Exists(exe))
                    {
                        editorExes.Add(exe);
                    }
                }
            }
        }

        private static string FindOnPath(string fileName)
        {
            string pathEnv = Environment.GetEnvironmentVariable("PATH");
            if (string.IsNullOrEmpty(pathEnv))
            {
                return null;
            }
            foreach (var dir in pathEnv.Split(Path.PathSeparator))
            {
                if (string.IsNullOrEmpty(dir))
                {
                    continue;
                }
                try
                {
                    string candidate = Path.Combine(dir.Trim(), fileName);
                    if (File.Exists(candidate))
                    {
                        return candidate;
                    }
                }
                catch (ArgumentException)
                {
                    // PATH の不正な要素は読み飛ばす
                }
            }
            return null;
        }
    }

    /// <summary>3ホストの progress.json の場所。</summary>
    public static class ProgressLocations
    {
        /// <summary>
        /// Blender: %APPDATA%\Blender Foundation\Blender\&lt;バージョン&gt;\config\
        /// cg_practical_lab\progress.json
        /// （Blender の bpy.utils.user_resource("CONFIG") の実フォルダ。
        ///   バージョンが複数ある場合は全部を候補にする）
        /// </summary>
        public static List<string> BlenderProgressCandidates(string roamingAppDataDir)
        {
            var result = new List<string>();
            if (string.IsNullOrEmpty(roamingAppDataDir))
            {
                return result;
            }
            string baseDir = Path.Combine(roamingAppDataDir, "Blender Foundation", "Blender");
            if (!Directory.Exists(baseDir))
            {
                return result;
            }
            var versions = new List<string>(Directory.GetDirectories(baseDir));
            versions.Sort(StringComparer.Ordinal);
            foreach (var versionDir in versions)
            {
                result.Add(Path.Combine(
                    versionDir, "config", "cg_practical_lab", "progress.json"));
            }
            return result;
        }

        /// <summary>
        /// Blender（v0.1.2 以降）: ドキュメント\CG_Practical_Lab\progress_blender.json
        /// （Unity・AEとフォルダを統一し、ファイル名でホストが分かる形。
        ///   Blender設定フォルダ配下だった旧保存先はBlender更新で
        ///   進捗が消えたように見えるため移した。旧保存先は
        ///   BlenderProgressCandidates で互換読み込みする）
        /// </summary>
        public static string BlenderProgressPath(string myDocumentsDir)
        {
            if (string.IsNullOrEmpty(myDocumentsDir))
            {
                return null;
            }
            return Path.Combine(myDocumentsDir, "CG_Practical_Lab", "progress_blender.json");
        }

        /// <summary>After Effects: ドキュメント\CG_Practical_Lab\progress.json</summary>
        public static string AeProgressPath(string myDocumentsDir)
        {
            if (string.IsNullOrEmpty(myDocumentsDir))
            {
                return null;
            }
            return Path.Combine(myDocumentsDir, "CG_Practical_Lab", "progress.json");
        }

        /// <summary>
        /// Unity（v0.1.2 以降）: ドキュメント\CG_Practical_Lab\progress_unity.json
        /// （After Effects とフォルダを統一し、ファイル名でホストが分かる形。
        ///   Library 配下だった旧保存先は Library 削除で消えるため移した）
        /// </summary>
        public static string UnityProgressPath(string myDocumentsDir)
        {
            if (string.IsNullOrEmpty(myDocumentsDir))
            {
                return null;
            }
            return Path.Combine(myDocumentsDir, "CG_Practical_Lab", "progress_unity.json");
        }

        /// <summary>
        /// Unity の旧保存先（v0.1.1 以前）:
        /// &lt;プロジェクト&gt;\Library\CgPracticalLab\progress.json
        /// 新保存先が無い場合のフォールバック読み込みに使う。
        /// </summary>
        public static string UnityLegacyProgressPath(string projectDir)
        {
            if (string.IsNullOrEmpty(projectDir))
            {
                return null;
            }
            return Path.Combine(projectDir, "Library", "CgPracticalLab", "progress.json");
        }
    }
}
