using System;
using System.IO;
using System.IO.Compression;

namespace CgPracticalLab.Core
{
    /// <summary>
    /// リリースフォルダ内の教材ペイロード（Blender アドオン / AE パネル /
    /// Unity パッケージ）の場所の解決。
    ///
    /// 配置の前提: このアプリ（CGPracticalLab.exe）はリリースフォルダの
    /// `05_DesktopApp` の中に置かれる。ペイロードはその兄弟フォルダ
    /// （01_Blender / 02_Unity / 03_AfterEffects）にある。
    /// exe をリリース直下に置いた場合の配置にも対応する。
    ///
    /// Blender アドオンはインストーラー（windows_setup.ps1）と同じ
    /// 自己修復ルール: 配布 ZIP があればそれを使い、無ければ
    /// ソースフォルダから一時 ZIP を自動生成する。
    ///
    /// v0.1.2: exe 単体コピー・zip 未展開起動への対応として、
    /// ペイロード不在の検出（IsPayloadMissing）と、ユーザーが選んだ
    /// 展開済みフォルダへの差し替え（TrySetReleaseRoot）を追加した。
    /// 不在判定は自己修復ルート（ソースからの ZIP 生成・リポジトリ側
    /// フォールバック）も「見つかっている」として扱うため、
    /// GitHub ZIP からの実行のような代替経路では誤って警告しない。
    /// </summary>
    public sealed class PayloadResolver
    {
        /// <summary>リリースルート（01_Blender 等を含むフォルダ）。</summary>
        public string ReleaseRoot { get; private set; }

        /// <summary>exe の置き場所（不在案内で「探した場所」を示すため保持）。</summary>
        public string ExeDirectory { get; private set; }

        public PayloadResolver(string exeDirectory)
            : this(exeDirectory, null)
        {
        }

        /// <summary>
        /// explicitReleaseRoot（前回ユーザーが選んだ展開済みフォルダ等）が
        /// 有効なリリースルートならそれを優先し、無効なら exe の場所から探す。
        /// </summary>
        public PayloadResolver(string exeDirectory, string explicitReleaseRoot)
        {
            ExeDirectory = exeDirectory;
            string normalized;
            if (TryNormalizeReleaseRoot(explicitReleaseRoot, out normalized))
            {
                ReleaseRoot = normalized;
            }
            else
            {
                ReleaseRoot = FindReleaseRoot(exeDirectory);
            }
        }

        public static string FindReleaseRoot(string exeDirectory)
        {
            if (string.IsNullOrEmpty(exeDirectory))
            {
                return exeDirectory;
            }
            string normalized;
            if (TryNormalizeReleaseRoot(exeDirectory, out normalized))
            {
                return normalized;
            }
            return exeDirectory;
        }

        /// <summary>
        /// フォルダがリリースルートらしいか
        /// （01_Blender または 03_AfterEffects を直下に持つか）。
        /// </summary>
        public static bool IsReleaseRoot(string dir)
        {
            if (string.IsNullOrEmpty(dir))
            {
                return false;
            }
            return Directory.Exists(Path.Combine(dir, "01_Blender"))
                || Directory.Exists(Path.Combine(dir, "03_AfterEffects"));
        }

        /// <summary>
        /// ユーザーが選んだフォルダをリリースルートへ正規化する。
        /// 次のどれでも受け付ける:
        /// ①フォルダ自体がリリースルート（CG_PRACTICAL_LAB_v0.1 等）
        /// ②リリース内のサブフォルダ（05_DesktopApp 等。親がルート）
        /// ③リリースフォルダを含む親フォルダ（直下の子がルート）
        /// どれでもなければ false（normalized は null）。
        /// </summary>
        public static bool TryNormalizeReleaseRoot(string candidate, out string normalized)
        {
            normalized = null;
            if (string.IsNullOrEmpty(candidate))
            {
                return false;
            }
            string dir = candidate.TrimEnd(
                Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
            if (string.IsNullOrEmpty(dir))
            {
                dir = candidate;
            }
            if (IsReleaseRoot(dir))
            {
                normalized = dir;
                return true;
            }
            string parent = Path.GetDirectoryName(dir);
            if (!string.IsNullOrEmpty(parent) && IsReleaseRoot(parent))
            {
                normalized = parent;
                return true;
            }
            // 展開先の親フォルダを選んだ場合: 直下の子フォルダを探す
            try
            {
                if (Directory.Exists(dir))
                {
                    string[] children = Directory.GetDirectories(dir);
                    Array.Sort(children, StringComparer.OrdinalIgnoreCase);
                    foreach (var child in children)
                    {
                        if (IsReleaseRoot(child))
                        {
                            normalized = child;
                            return true;
                        }
                    }
                }
            }
            catch (Exception)
            {
                // 列挙できないフォルダは「ルートではない」として扱う
            }
            return false;
        }

        /// <summary>
        /// 展開済みフォルダの指定を受けてリリースルートを差し替える。
        /// 正規化できなければ現在の解決は変えずに false を返す。
        /// </summary>
        public bool TrySetReleaseRoot(string candidate)
        {
            string normalized;
            if (!TryNormalizeReleaseRoot(candidate, out normalized))
            {
                return false;
            }
            ReleaseRoot = normalized;
            return true;
        }

        /// <summary>
        /// Blender のペイロードが使える状態か。
        /// 配布 ZIP があるか、自己修復（ソースからの ZIP 生成）が
        /// 効く場合は true。
        /// </summary>
        public bool HasBlenderPayload
        {
            get { return AddonZipPath != null || FindAddonSourceDir() != null; }
        }

        /// <summary>Unity のペイロードが使える状態か（リポジトリ側フォールバック含む）。</summary>
        public bool HasUnityPayload
        {
            get { return FindUnityPackageDir() != null; }
        }

        /// <summary>どれか1つでもペイロードが解決できるか。</summary>
        public bool HasAnyPayload
        {
            get { return HasBlenderPayload || HasAePayload || HasUnityPayload; }
        }

        /// <summary>
        /// ペイロード不在か（exe 単体コピー・zip 未展開起動の検出）。
        /// 自己修復ルートで解決できる場合は不在とみなさない。
        /// </summary>
        public bool IsPayloadMissing
        {
            get { return !HasAnyPayload; }
        }

        /// <summary>
        /// 見つかっていないペイロードの説明（不在案内ダイアログ用）。
        /// 例: "Blender（01_Blender）"。
        /// </summary>
        public string[] MissingPayloadDescriptions()
        {
            var missing = new System.Collections.Generic.List<string>();
            if (!HasBlenderPayload)
            {
                missing.Add("Blender（01_Blender）");
            }
            if (!HasAePayload)
            {
                missing.Add("After Effects（03_AfterEffects）");
            }
            if (!HasUnityPayload)
            {
                missing.Add("Unity（02_Unity）");
            }
            return missing.ToArray();
        }

        /// <summary>リポジトリ直下（リリースの2つ上）。GitHub 配置での代替探索用。</summary>
        public string RepoRoot
        {
            get
            {
                string parent = Path.GetDirectoryName(ReleaseRoot);
                return parent == null ? null : Path.GetDirectoryName(parent);
            }
        }

        /// <summary>配布用アドオン ZIP。無ければ null。</summary>
        public string AddonZipPath
        {
            get
            {
                string path = Path.Combine(ReleaseRoot, "01_Blender", "blender_practical_lab.zip");
                return File.Exists(path) ? path : null;
            }
        }

        /// <summary>
        /// アドオンのソースフォルダ（__init__.py を含む blender_practical_lab）。
        /// リリース内 → リポジトリ直下の順に探す。無ければ null。
        /// </summary>
        public string FindAddonSourceDir()
        {
            string inRelease = Path.Combine(ReleaseRoot, "01_Blender", "blender_practical_lab");
            if (File.Exists(Path.Combine(inRelease, "__init__.py")))
            {
                return inRelease;
            }
            string repoRoot = RepoRoot;
            if (!string.IsNullOrEmpty(repoRoot))
            {
                string inRepo = Path.Combine(repoRoot, "blender_practical_lab");
                if (File.Exists(Path.Combine(inRepo, "__init__.py")))
                {
                    return inRepo;
                }
            }
            return null;
        }

        /// <summary>
        /// インストールに使うアドオン ZIP を決める。
        /// 配布 ZIP があればそれを、無ければソースフォルダから一時 ZIP を
        /// 生成して返す（生成した場合は builtFromSource=true）。
        /// どちらも無ければ null。
        /// </summary>
        public string ResolveAddonZip(out bool builtFromSource, out string sourceDirUsed)
        {
            builtFromSource = false;
            sourceDirUsed = null;
            string zip = AddonZipPath;
            if (zip != null)
            {
                return zip;
            }
            string source = FindAddonSourceDir();
            if (source == null)
            {
                return null;
            }
            sourceDirUsed = source;
            builtFromSource = true;
            return BuildAddonZip(source);
        }

        /// <summary>
        /// ソースフォルダから一時 ZIP を作る。ZIP の直下に
        /// blender_practical_lab フォルダ自体が入る構造にする
        /// （Blender の「ディスクからインストール」と同じ形）。
        /// __pycache__ は含めない。
        /// </summary>
        public static string BuildAddonZip(string sourceDir)
        {
            string tmpRoot = Path.Combine(
                Path.GetTempPath(), "cgpl_blender_" + Guid.NewGuid().ToString("N"));
            string stage = Path.Combine(tmpRoot, "stage");
            string stagedAddon = Path.Combine(stage, "blender_practical_lab");
            Directory.CreateDirectory(stage);
            FileOps.CopyDirectory(sourceDir, stagedAddon, skipDirNames: new[] { "__pycache__" });
            string zipPath = Path.Combine(tmpRoot, "blender_practical_lab.zip");
            ZipFile.CreateFromDirectory(stage, zipPath, CompressionLevel.Optimal, false);
            return zipPath;
        }

        /// <summary>一時 ZIP（とその作業フォルダ）の後片付け。配布 ZIP には触らない。</summary>
        public void CleanupTempZip(string zipPath, bool builtFromSource)
        {
            if (!builtFromSource || string.IsNullOrEmpty(zipPath))
            {
                return;
            }
            string tmpRoot = Path.GetDirectoryName(zipPath);
            if (!string.IsNullOrEmpty(tmpRoot))
            {
                // 片付けの失敗でセットアップを失敗扱いにしない
                FileOps.TryDeleteDirectory(tmpRoot);
            }
        }

        /// <summary>AE パネルのペイロードフォルダ（jsx と Lessons を含む）。</summary>
        public string AePayloadDir
        {
            get { return Path.Combine(ReleaseRoot, "03_AfterEffects"); }
        }

        public bool HasAePayload
        {
            get { return File.Exists(Path.Combine(AePayloadDir, "CG_Practical_Lab.jsx")); }
        }

        /// <summary>
        /// Unity パッケージのフォルダ。リリース内 → リポジトリ側の正本の順。
        /// 無ければ null。
        /// </summary>
        public string FindUnityPackageDir()
        {
            string inRelease = Path.Combine(ReleaseRoot, "02_Unity", "com.cg-practical-lab.unity");
            if (File.Exists(Path.Combine(inRelease, "package.json")))
            {
                return inRelease;
            }
            string repoRoot = RepoRoot;
            if (!string.IsNullOrEmpty(repoRoot))
            {
                string inRepo = Path.Combine(
                    repoRoot, "unity_practical_lab", "com.cg-practical-lab.unity");
                if (File.Exists(Path.Combine(inRepo, "package.json")))
                {
                    return inRepo;
                }
            }
            return null;
        }
    }

    /// <summary>
    /// ファイルコピーの共通処理（インストーラーと同じ「自分のコピー先だけ」方針）。
    ///
    /// 堅牢化の方針（デモプレイ第2回フィードバック対応）:
    /// - フォルダの入れ替えは「削除→コピー」ではなく
    ///   「ステージングへ完全コピー→旧フォルダをリネーム退避→本名へリネーム」
    ///   方式にする。コピーが途中で失敗しても旧フォルダは無傷で残るため、
    ///   「半端に消えた状態が残って毎回同じ場所で失敗する」ことがなくなる。
    /// - コピー・削除・リネームの前に読み取り専用属性を再帰的に解除する
    ///   （OneDrive 同期が付ける属性で全体が落ちないようにする）。
    /// - IOException / UnauthorizedAccessException には短い待機付きで
    ///   数回リトライする（同期エンジンやウイルス対策の一時的な掴みを吸収する）。
    /// - 退避フォルダの後片付けはベストエフォート。失敗しても入れ替え自体は
    ///   成功扱いにし、警告として呼び出し側へ知らせる。
    /// </summary>
    public static class FileOps
    {
        /// <summary>リトライ回数（初回＋再試行の合計ではなく「試行の総数」）。</summary>
        public const int DefaultAttempts = 3;

        /// <summary>
        /// IOException / UnauthorizedAccessException のときだけ、
        /// 短い待機を挟んで再試行する。それ以外の例外はそのまま投げる。
        /// retryDelayMs はテストで 0 にできるよう引数化してある。
        /// </summary>
        public static void Retry(Action action, int attempts = DefaultAttempts, int retryDelayMs = 200)
        {
            if (action == null)
            {
                throw new ArgumentNullException(nameof(action));
            }
            if (attempts < 1)
            {
                attempts = 1;
            }
            for (int attempt = 1; ; attempt++)
            {
                try
                {
                    action();
                    return;
                }
                catch (Exception ex) when (ex is IOException || ex is UnauthorizedAccessException)
                {
                    if (attempt >= attempts)
                    {
                        throw;
                    }
                    if (retryDelayMs > 0)
                    {
                        System.Threading.Thread.Sleep(retryDelayMs * attempt);
                    }
                }
            }
        }

        /// <summary>
        /// ファイル／フォルダの読み取り専用属性を再帰的に解除する。
        /// 個別の失敗は握りつぶして続ける（解除できないものは後段のリトライと
        /// エラー案内で拾う）。対象が無ければ何もしない。
        /// </summary>
        public static void ClearReadOnlyRecursive(string path)
        {
            if (string.IsNullOrEmpty(path))
            {
                return;
            }
            try
            {
                if (File.Exists(path))
                {
                    ClearReadOnly(path);
                    return;
                }
                if (!Directory.Exists(path))
                {
                    return;
                }
                ClearReadOnly(path);
                foreach (var file in Directory.GetFiles(path, "*", SearchOption.AllDirectories))
                {
                    ClearReadOnly(file);
                }
                foreach (var dir in Directory.GetDirectories(path, "*", SearchOption.AllDirectories))
                {
                    ClearReadOnly(dir);
                }
            }
            catch (Exception)
            {
                // 列挙自体に失敗しても、コピー側のリトライに任せる
            }
        }

        private static void ClearReadOnly(string path)
        {
            try
            {
                var attrs = File.GetAttributes(path);
                if ((attrs & FileAttributes.ReadOnly) != 0)
                {
                    File.SetAttributes(path, attrs & ~FileAttributes.ReadOnly);
                }
            }
            catch (Exception)
            {
                // 1件の失敗で全体を止めない
            }
        }

        /// <summary>1ファイルを堅牢にコピーする（属性解除＋リトライ付き上書き）。</summary>
        public static void CopyFileRobust(string sourceFile, string destFile)
        {
            string destDir = Path.GetDirectoryName(destFile);
            if (!string.IsNullOrEmpty(destDir))
            {
                Directory.CreateDirectory(destDir);
            }
            Retry(() =>
            {
                ClearReadOnlyRecursive(destFile);
                File.Copy(sourceFile, destFile, true);
            });
        }

        /// <summary>
        /// フォルダを再帰削除する（属性解除＋リトライ付き）。
        /// 対象が無ければ何もしない。失敗しきった場合は例外を投げる。
        /// </summary>
        public static void DeleteDirectoryRobust(string dir)
        {
            if (string.IsNullOrEmpty(dir) || !Directory.Exists(dir))
            {
                return;
            }
            Retry(() =>
            {
                ClearReadOnlyRecursive(dir);
                Directory.Delete(dir, true);
            });
        }

        /// <summary>ベストエフォート削除。成功したら true、失敗しても例外は投げない。</summary>
        public static bool TryDeleteDirectory(string dir)
        {
            try
            {
                DeleteDirectoryRobust(dir);
                return !Directory.Exists(dir);
            }
            catch (Exception)
            {
                return false;
            }
        }

        /// <summary>フォルダを再帰コピーする（コピー先は上書き更新）。</summary>
        public static void CopyDirectory(string sourceDir, string destDir, string[] skipDirNames = null)
        {
            Directory.CreateDirectory(destDir);
            foreach (var file in Directory.GetFiles(sourceDir))
            {
                string dest = Path.Combine(destDir, Path.GetFileName(file));
                CopyFileRobust(file, dest);
            }
            foreach (var dir in Directory.GetDirectories(sourceDir))
            {
                string name = Path.GetFileName(dir);
                if (skipDirNames != null)
                {
                    bool skip = false;
                    foreach (var skipName in skipDirNames)
                    {
                        if (string.Equals(name, skipName, StringComparison.OrdinalIgnoreCase))
                        {
                            skip = true;
                            break;
                        }
                    }
                    if (skip)
                    {
                        continue;
                    }
                }
                CopyDirectory(dir, Path.Combine(destDir, name), skipDirNames);
            }
        }

        /// <summary>
        /// フォルダをステージング＋入れ替え方式で置き換える。
        /// 手順: ①コピー先の隣のステージングフォルダへ完全コピー
        /// （失敗したらステージングを片付けて例外。旧フォルダは無傷）
        /// ②旧フォルダがあればリネームで退避 ③ステージングを本名へリネーム
        /// （失敗したら退避分を戻して例外） ④退避分をベストエフォート削除
        /// （失敗しても成功扱い。onWarning で知らせる）。
        /// ステージング／退避フォルダ名は "." 始まりにする。Unity は
        /// "." 始まりのフォルダをアセットとして取り込まないため、
        /// 残ってしまっても学習の邪魔をしない。
        /// </summary>
        public static void ReplaceDirectory(string sourceDir, string destDir, Action<string> onWarning = null)
        {
            if (string.IsNullOrEmpty(destDir))
            {
                throw new ArgumentException("コピー先が指定されていません。", nameof(destDir));
            }
            string parent = Path.GetDirectoryName(destDir.TrimEnd(
                Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar));
            if (string.IsNullOrEmpty(parent))
            {
                parent = ".";
            }
            Directory.CreateDirectory(parent);

            string token = Guid.NewGuid().ToString("N");
            string staging = Path.Combine(parent, ".cgpl-staging-" + token);
            string backup = Path.Combine(parent, ".cgpl-backup-" + token);

            // ① ステージングへ完全コピー（ここで失敗しても旧フォルダは無傷）
            try
            {
                CopyDirectory(sourceDir, staging);
            }
            catch (Exception)
            {
                TryDeleteDirectory(staging);
                throw;
            }

            bool hadDest = Directory.Exists(destDir);
            bool movedToBackup = false;
            try
            {
                // ② 旧フォルダを退避（削除ではなくリネーム。掴まれていても通りやすい）
                if (hadDest)
                {
                    Retry(() =>
                    {
                        ClearReadOnlyRecursive(destDir);
                        Directory.Move(destDir, backup);
                    });
                    movedToBackup = true;
                }
                // ③ ステージングを本名へ
                Retry(() => Directory.Move(staging, destDir));
            }
            catch (Exception)
            {
                // 入れ替えに失敗したら、退避した旧フォルダを戻す
                if (movedToBackup && !Directory.Exists(destDir) && Directory.Exists(backup))
                {
                    try
                    {
                        Directory.Move(backup, destDir);
                    }
                    catch (Exception)
                    {
                        // 戻せない場合は退避フォルダが残る（"." 始まりなので
                        // Unity には取り込まれない）。元の例外を優先して投げる。
                    }
                }
                TryDeleteDirectory(staging);
                throw;
            }

            // ④ 退避分の後片付け（失敗しても入れ替えは成功扱い）
            if (movedToBackup && !TryDeleteDirectory(backup))
            {
                if (onWarning != null)
                {
                    onWarning("古い教材フォルダの後片付けができませんでした（残っていても学習には影響しません）: " + backup);
                }
            }
        }

        /// <summary>
        /// AE パネルを ScriptUI Panels へコピーする。
        /// jsx 本体は堅牢コピー、Lessons はステージング入れ替えで置き換える。
        /// </summary>
        public static void CopyAePanel(string payloadDir, string panelsDir, Action<string> onWarning = null)
        {
            Directory.CreateDirectory(panelsDir);
            string jsx = Path.Combine(payloadDir, "CG_Practical_Lab.jsx");
            CopyFileRobust(jsx, Path.Combine(panelsDir, "CG_Practical_Lab.jsx"));
            string lessonsSrc = Path.Combine(payloadDir, "Lessons");
            string lessonsDest = Path.Combine(panelsDir, "Lessons");
            ReplaceDirectory(lessonsSrc, lessonsDest, onWarning);
        }

        /// <summary>
        /// Unity パッケージをプロジェクトの Packages へコピーする。
        /// コピー先（自分のパッケージ）だけをステージング入れ替えで置き換える。
        /// </summary>
        public static void CopyUnityPackage(string packageDir, string projectDir, Action<string> onWarning = null)
        {
            string packagesDir = Path.Combine(projectDir, "Packages");
            Directory.CreateDirectory(packagesDir);
            string dest = Path.Combine(packagesDir, "com.cg-practical-lab.unity");
            ReplaceDirectory(packageDir, dest, onWarning);
        }
    }
}
