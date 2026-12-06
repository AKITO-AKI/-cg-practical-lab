using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Security.Principal;
using System.Text;
using CgPracticalLab.Core;

namespace CgPracticalLab
{
    /// <summary>
    /// セットアップの実行まわり（プロセス起動・権限・埋め込み資源）。
    /// 判定ロジック自体は Core 側にあり、ここは Windows 実行の都合を担う。
    /// </summary>
    public static class SetupActions
    {
        public static bool IsAdmin()
        {
            try
            {
                var identity = WindowsIdentity.GetCurrent();
                var principal = new WindowsPrincipal(identity);
                return principal.IsInRole(WindowsBuiltInRole.Administrator);
            }
            catch (Exception)
            {
                return false;
            }
        }

        /// <summary>埋め込み資源を実ファイルとして取り出す（無ければ null）。</summary>
        public static string ExtractEmbeddedResource(string logicalName, string destPath)
        {
            var assembly = Assembly.GetExecutingAssembly();
            using (var stream = assembly.GetManifestResourceStream(logicalName))
            {
                if (stream == null)
                {
                    return null;
                }
                Directory.CreateDirectory(Path.GetDirectoryName(destPath));
                // 前回の残骸が読み取り専用でも書き直せるよう、属性解除＋リトライで書く
                FileOps.Retry(() =>
                {
                    FileOps.ClearReadOnlyRecursive(destPath);
                    using (var file = File.Create(destPath))
                    {
                        stream.Position = 0;
                        stream.CopyTo(file);
                    }
                });
                return destPath;
            }
        }

        public sealed class BlenderInstallResult
        {
            public bool Success;
            public string Output;
        }

        /// <summary>
        /// blender.exe --background --python install_blender_addon.py -- &lt;zip&gt;
        /// を実行し、標準出力の CPL_INSTALL_OK マーカーで成否を判定する
        /// （インストーラーと同じ方式）。
        /// </summary>
        public static BlenderInstallResult RunBlenderAddonInstall(
            string blenderExe, string pythonScriptPath, string zipPath)
        {
            var result = new BlenderInstallResult();
            var startInfo = new ProcessStartInfo
            {
                FileName = blenderExe,
                Arguments = "--background --python \"" + pythonScriptPath + "\" -- \"" + zipPath + "\"",
                UseShellExecute = false,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                CreateNoWindow = true,
                StandardOutputEncoding = Encoding.UTF8,
                StandardErrorEncoding = Encoding.UTF8,
            };
            var output = new StringBuilder();
            using (var process = new Process())
            {
                process.StartInfo = startInfo;
                process.OutputDataReceived += (sender, e) =>
                {
                    if (e.Data != null)
                    {
                        lock (output) { output.AppendLine(e.Data); }
                    }
                };
                process.ErrorDataReceived += (sender, e) =>
                {
                    if (e.Data != null)
                    {
                        lock (output) { output.AppendLine(e.Data); }
                    }
                };
                process.Start();
                process.BeginOutputReadLine();
                process.BeginErrorReadLine();
                process.WaitForExit();
            }
            result.Output = output.ToString();
            result.Success = result.Output.Contains("CPL_INSTALL_OK");
            return result;
        }

        /// <summary>Blender のアドオンが導入済みか（scripts\addons の配置で判定する目安）。</summary>
        public static bool IsBlenderAddonPlaced(string roamingAppDataDir)
        {
            if (string.IsNullOrEmpty(roamingAppDataDir))
            {
                return false;
            }
            string baseDir = Path.Combine(roamingAppDataDir, "Blender Foundation", "Blender");
            if (!Directory.Exists(baseDir))
            {
                return false;
            }
            foreach (var versionDir in Directory.GetDirectories(baseDir))
            {
                string addon = Path.Combine(
                    versionDir, "scripts", "addons", "blender_practical_lab", "__init__.py");
                if (File.Exists(addon))
                {
                    return true;
                }
            }
            return false;
        }

        /// <summary>AE パネルがコピー済みか。</summary>
        public static bool IsAePanelPlaced(string panelsDir)
        {
            return !string.IsNullOrEmpty(panelsDir)
                && File.Exists(Path.Combine(panelsDir, "CG_Practical_Lab.jsx"));
        }
    }

    /// <summary>
    /// 管理者に昇格した子プロセスとして起動されたときの AE コピー専用モード。
    /// 使い方: CGPracticalLab.exe --ae-copy --result &lt;結果ファイルのパス&gt;
    ///         [--payload-root &lt;リリースルート&gt;]
    /// 結果ファイルには1行目に OK / ERROR、2行目以降にメッセージを書く。
    /// --payload-root は、ペイロード不在案内でユーザーが選んだ
    /// 展開済みフォルダを昇格先へ引き継ぐためのもの（v0.1.2）。
    /// 省略時は設定ファイルの保存値、それも無ければ exe の場所から探す。
    /// </summary>
    public static class AeCopyMode
    {
        public static int Run(string[] args)
        {
            string resultPath = null;
            string payloadRoot = null;
            for (int i = 0; i + 1 < args.Length; i++)
            {
                if (args[i] == "--result")
                {
                    resultPath = args[i + 1];
                }
                else if (args[i] == "--payload-root")
                {
                    payloadRoot = args[i + 1];
                }
            }
            string message;
            bool ok = TryCopy(payloadRoot, out message);
            if (!string.IsNullOrEmpty(resultPath))
            {
                try
                {
                    File.WriteAllText(
                        resultPath,
                        (ok ? "OK" : "ERROR") + Environment.NewLine + message,
                        new UTF8Encoding(true));
                }
                catch (Exception)
                {
                    // 結果ファイルに書けなくても終了コードで伝える
                }
            }
            return ok ? 0 : 1;
        }

        private static bool TryCopy(string payloadRootArg, out string message)
        {
            try
            {
                string programFiles = HostDetection.DefaultProgramFiles;
                string panelsDir = HostDetection.FindAePanelsDir(programFiles);
                if (panelsDir == null)
                {
                    message = "After Effects が見つかりませんでした。";
                    return false;
                }
                var payload = new PayloadResolver(
                    AppContext.BaseDirectory, ResolvePayloadRootArg(payloadRootArg));
                if (!payload.HasAePayload)
                {
                    message = "AE パネルの教材ファイルが見つかりませんでした: " + payload.AePayloadDir;
                    return false;
                }
                string warning = null;
                FileOps.CopyAePanel(payload.AePayloadDir, panelsDir, w => warning = w);
                message = "コピー先: " + panelsDir +
                    (warning == null ? "" : "（" + warning + "）");
                return true;
            }
            catch (Exception ex)
            {
                // 主メッセージは学習者向け日本語、詳細は2行目以降の補助として残す
                message = FriendlyErrors.Describe(ex, "After Effects の教材コピー") +
                    Environment.NewLine + "詳細: " + FriendlyErrors.Detail(ex);
                return false;
            }
        }

        /// <summary>
        /// --payload-root 引数が無ければ、設定ファイルに保存された
        /// 展開済みフォルダを使う（どちらも無ければ null＝自動探索）。
        /// </summary>
        private static string ResolvePayloadRootArg(string payloadRootArg)
        {
            if (!string.IsNullOrEmpty(payloadRootArg))
            {
                return payloadRootArg;
            }
            try
            {
                string appData = Environment.GetFolderPath(
                    Environment.SpecialFolder.ApplicationData);
                return AppSettings.Load(appData).ReleaseRootOverride;
            }
            catch (Exception)
            {
                return null;
            }
        }

        /// <summary>
        /// 親プロセス側: 自分自身を管理者に昇格して --ae-copy で起動し、
        /// 終了を待って結果メッセージを返す。UAC でキャンセルされた場合は
        /// cancelled=true。payloadRoot は現在のリリースルート
        /// （ユーザーが選んだ展開済みフォルダを含む）を子へ引き継ぐ。
        /// </summary>
        public static bool RunElevated(out string message, out bool cancelled, string payloadRoot = null)
        {
            cancelled = false;
            string resultPath = Path.Combine(
                Path.GetTempPath(), "cgpl_ae_result_" + Guid.NewGuid().ToString("N") + ".txt");
            try
            {
                string arguments = "--ae-copy --result \"" + resultPath + "\"";
                if (!string.IsNullOrEmpty(payloadRoot))
                {
                    arguments += " --payload-root \"" + payloadRoot + "\"";
                }
                var startInfo = new ProcessStartInfo
                {
                    FileName = Environment.ProcessPath,
                    Arguments = arguments,
                    Verb = "runas",
                    UseShellExecute = true,
                    WindowStyle = ProcessWindowStyle.Hidden,
                };
                Process process;
                try
                {
                    process = Process.Start(startInfo);
                }
                catch (Win32Exception)
                {
                    // UAC で「いいえ」が選ばれた場合など
                    cancelled = true;
                    message = "管理者権限が得られませんでした。";
                    return false;
                }
                if (process == null)
                {
                    message = "管理者での再起動に失敗しました。";
                    return false;
                }
                process.WaitForExit();
                if (File.Exists(resultPath))
                {
                    string[] lines = File.ReadAllLines(resultPath);
                    bool ok = lines.Length > 0 && lines[0].Trim() == "OK";
                    // 2行目以降はすべてメッセージ（詳細行も含めて親へ渡す）
                    message = lines.Length > 1
                        ? string.Join(Environment.NewLine, lines, 1, lines.Length - 1)
                        : "";
                    return ok;
                }
                message = process.ExitCode == 0 ? "" : "コピーに失敗しました。";
                return process.ExitCode == 0;
            }
            finally
            {
                try
                {
                    if (File.Exists(resultPath))
                    {
                        File.Delete(resultPath);
                    }
                }
                catch (Exception)
                {
                    // 後片付けの失敗は無視する
                }
            }
        }
    }
}
