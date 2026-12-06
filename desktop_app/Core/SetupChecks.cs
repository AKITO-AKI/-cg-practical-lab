using System;
using System.IO;

namespace CgPracticalLab.Core
{
    /// <summary>
    /// セットアップ前の環境チェック（Unity プロジェクトまわり）。
    /// デモプレイ第2回で判明した「OneDrive 配下 + Unity 起動中ロックで
    /// 毎回失敗する」問題への事前案内のための判定をまとめる。
    /// </summary>
    public static class UnityProjectChecks
    {
        /// <summary>
        /// パスが OneDrive の同期フォルダ配下かどうか。
        /// パスの区切りで分割し、要素が「OneDrive」または
        /// 「OneDrive - …」（組織用）のものを検出する。
        /// 「OneDrive2」「MyOneDrive」のような別フォルダは対象外。
        /// 区切りは \ と / の両方を受け付ける（テスト・他OS表記でも判定できる）。
        /// </summary>
        public static bool IsUnderOneDrive(string path)
        {
            if (string.IsNullOrEmpty(path))
            {
                return false;
            }
            string[] segments = path.Split(new[] { '\\', '/' }, StringSplitOptions.RemoveEmptyEntries);
            foreach (var segment in segments)
            {
                string name = segment.Trim();
                if (string.Equals(name, "OneDrive", StringComparison.OrdinalIgnoreCase))
                {
                    return true;
                }
                if (name.StartsWith("OneDrive - ", StringComparison.OrdinalIgnoreCase) ||
                    name.StartsWith("OneDrive-", StringComparison.OrdinalIgnoreCase))
                {
                    return true;
                }
            }
            return false;
        }

        /// <summary>
        /// Unity Editor がそのプロジェクトを開いている兆候があるか。
        /// Unity はプロジェクトを開いている間 Temp/UnityLockfile を置くため、
        /// その存在で判定する（ファイルの中身やプロセスは見ない）。
        /// </summary>
        public static bool IsUnityEditorRunning(string projectDir)
        {
            if (string.IsNullOrEmpty(projectDir))
            {
                return false;
            }
            try
            {
                return File.Exists(Path.Combine(projectDir, "Temp", "UnityLockfile"));
            }
            catch (Exception)
            {
                // 判定できない場合は「起動していない」側に倒し、コピー側の
                // リトライと日本語エラーで拾う
                return false;
            }
        }

        /// <summary>フォルダが Unity プロジェクトらしいか（Assets と ProjectSettings があるか）。</summary>
        public static bool LooksLikeUnityProject(string projectDir)
        {
            if (string.IsNullOrEmpty(projectDir))
            {
                return false;
            }
            return Directory.Exists(Path.Combine(projectDir, "Assets")) &&
                   Directory.Exists(Path.Combine(projectDir, "ProjectSettings"));
        }
    }

    /// <summary>
    /// 例外を、学習者向けの日本語メッセージ（原因候補＋次の一手）に変換する。
    /// 生の英語例外は主メッセージに出さず、詳細はログの補助行として残す前提。
    /// </summary>
    public static class FriendlyErrors
    {
        /// <summary>
        /// 例外に対する日本語の案内文を返す。
        /// contextLabel は「Unity の教材コピー」のような手順名（省略可）。
        /// </summary>
        public static string Describe(Exception ex, string contextLabel = null)
        {
            string prefix = string.IsNullOrEmpty(contextLabel)
                ? ""
                : contextLabel + "で問題が起きました。";

            if (ex is UnauthorizedAccessException)
            {
                return prefix +
                    "ファイルにアクセスできませんでした。" +
                    "対象のソフト（Unity / After Effects / Blender）を閉じ、" +
                    "OneDrive を使っている場合は同期を一時停止してから、もう一度実行してください。" +
                    "Unity プロジェクトが OneDrive の中にある場合は、OneDrive の外（例: C:\\UnityProjects）へ移すと安定します。";
            }

            if (ex is FileNotFoundException || ex is DirectoryNotFoundException)
            {
                return prefix +
                    "必要なファイルが見つかりませんでした。" +
                    "配布しているリリース ZIP 一式を展開したフォルダから、このアプリを実行してください" +
                    "（アプリだけを別の場所へ移すと教材ファイルを見つけられません）。";
            }

            if (ex is PathTooLongException)
            {
                return prefix +
                    "フォルダの場所（パス）が長すぎて処理できませんでした。" +
                    "プロジェクトやリリースフォルダを、ドライブ直下に近い短い場所（例: C:\\CGPL）へ移してから再実行してください。";
            }

            if (ex is IOException ioEx)
            {
                if (LooksLikeSharingViolation(ioEx))
                {
                    return prefix +
                        "ファイルが別のソフトに使われているようです。" +
                        "Unity / After Effects / Blender を閉じてから、もう一度実行してください。" +
                        "OneDrive の同期が動いている場合も、同期が終わるまで待つか一時停止すると通ることがあります。";
                }
                return prefix +
                    "ファイルの読み書きで問題が起きました。" +
                    "対象のソフトを閉じ、ディスクの空き容量を確認してから、もう一度実行してください。" +
                    "何度も失敗する場合は、00_はじめに.md の「手動で入れる場合」の手順をお試しください。";
            }

            return prefix +
                "予期しない問題が起きました。もう一度実行しても直らない場合は、" +
                "00_はじめに.md の「手動で入れる場合」の手順をお試しください。";
        }

        /// <summary>ログの補助行として残す詳細（例外の種類と元の文）。</summary>
        public static string Detail(Exception ex)
        {
            if (ex == null)
            {
                return "";
            }
            return ex.GetType().Name + ": " + ex.Message;
        }

        private static bool LooksLikeSharingViolation(IOException ex)
        {
            // Windows の共有違反は HResult 0x80070020 / 0x80070021。
            // 判定できない環境では文面でも拾う（詳細はログに残るので誤判定の害は小さい）。
            int hr = ex.HResult & 0xFFFF;
            if (hr == 0x20 || hr == 0x21)
            {
                return true;
            }
            string message = ex.Message ?? "";
            return message.IndexOf("being used", StringComparison.OrdinalIgnoreCase) >= 0 ||
                   message.IndexOf("使用中", StringComparison.Ordinal) >= 0 ||
                   message.IndexOf("別のプロセス", StringComparison.Ordinal) >= 0;
        }
    }
}
