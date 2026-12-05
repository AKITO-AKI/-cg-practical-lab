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
    /// </summary>
    public sealed class PayloadResolver
    {
        /// <summary>リリースルート（01_Blender 等を含むフォルダ）。</summary>
        public string ReleaseRoot { get; private set; }

        public PayloadResolver(string exeDirectory)
        {
            ReleaseRoot = FindReleaseRoot(exeDirectory);
        }

        public static string FindReleaseRoot(string exeDirectory)
        {
            if (string.IsNullOrEmpty(exeDirectory))
            {
                return exeDirectory;
            }
            if (LooksLikeReleaseRoot(exeDirectory))
            {
                return exeDirectory;
            }
            string parent = Path.GetDirectoryName(exeDirectory.TrimEnd(
                Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar));
            if (!string.IsNullOrEmpty(parent) && LooksLikeReleaseRoot(parent))
            {
                return parent;
            }
            return exeDirectory;
        }

        private static bool LooksLikeReleaseRoot(string dir)
        {
            return Directory.Exists(Path.Combine(dir, "01_Blender"))
                || Directory.Exists(Path.Combine(dir, "03_AfterEffects"));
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
            try
            {
                string tmpRoot = Path.GetDirectoryName(zipPath);
                if (!string.IsNullOrEmpty(tmpRoot) && Directory.Exists(tmpRoot))
                {
                    Directory.Delete(tmpRoot, true);
                }
            }
            catch (Exception)
            {
                // 片付けの失敗でセットアップを失敗扱いにしない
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

    /// <summary>ファイルコピーの共通処理（インストーラーと同じ「自分のコピー先だけ」方針）。</summary>
    public static class FileOps
    {
        /// <summary>フォルダを再帰コピーする（コピー先は上書き更新）。</summary>
        public static void CopyDirectory(string sourceDir, string destDir, string[] skipDirNames = null)
        {
            Directory.CreateDirectory(destDir);
            foreach (var file in Directory.GetFiles(sourceDir))
            {
                string dest = Path.Combine(destDir, Path.GetFileName(file));
                File.Copy(file, dest, true);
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
        /// AE パネルを ScriptUI Panels へコピーする。
        /// jsx 本体は上書き、Lessons は自分のコピー先だけを入れ替える。
        /// </summary>
        public static void CopyAePanel(string payloadDir, string panelsDir)
        {
            Directory.CreateDirectory(panelsDir);
            string jsx = Path.Combine(payloadDir, "CG_Practical_Lab.jsx");
            File.Copy(jsx, Path.Combine(panelsDir, "CG_Practical_Lab.jsx"), true);
            string lessonsSrc = Path.Combine(payloadDir, "Lessons");
            string lessonsDest = Path.Combine(panelsDir, "Lessons");
            if (Directory.Exists(lessonsDest))
            {
                Directory.Delete(lessonsDest, true);
            }
            CopyDirectory(lessonsSrc, lessonsDest);
        }

        /// <summary>
        /// Unity パッケージをプロジェクトの Packages へコピーする。
        /// コピー先（自分のパッケージ）だけを入れ替える。
        /// </summary>
        public static void CopyUnityPackage(string packageDir, string projectDir)
        {
            string packagesDir = Path.Combine(projectDir, "Packages");
            Directory.CreateDirectory(packagesDir);
            string dest = Path.Combine(packagesDir, "com.cg-practical-lab.unity");
            if (Directory.Exists(dest))
            {
                Directory.Delete(dest, true);
            }
            CopyDirectory(packageDir, dest);
        }
    }
}
