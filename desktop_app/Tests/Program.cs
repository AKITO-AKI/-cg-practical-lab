using System;
using System.IO;
using System.IO.Compression;
using CgPracticalLab.Core;

namespace CgPracticalLab.CoreTests
{
    /// <summary>
    /// Core ロジックの検証ハーネス。
    /// 使い方: dotnet run --project Tests/CgPracticalLab.CoreTests.csproj
    /// カリキュラム JSON は、引数で渡すか、リポジトリ内の
    /// hub_app/data/curriculum.json を自動で探す。
    /// 全て PASS すれば終了コード 0、1件でも FAIL があれば 1。
    /// </summary>
    internal static class Program
    {
        private static int _passed;
        private static int _failed;

        private static int Main(string[] args)
        {
            // 検出テストを環境に左右されないようにする
            Environment.SetEnvironmentVariable("CPL_BLENDER_BIN", null);
            Environment.SetEnvironmentVariable("CPL_AE_APP_DIR", null);

            string curriculumPath = args.Length > 0 ? args[0] : FindCurriculumJson();
            if (curriculumPath == null)
            {
                Console.WriteLine("FAIL: curriculum.json が見つかりません");
                return 1;
            }
            Console.WriteLine("curriculum: " + curriculumPath);
            var index = CurriculumIndex.FromJson(File.ReadAllText(curriculumPath));

            TestCurriculumTotals(index);
            TestMergeRules(index);
            TestProgressLocations();
            TestUnityProgressFallback(index);
            TestDetection();
            TestAddonZipBuild();
            TestFileOps();
            TestStagingSwap();
            TestRetryAndAttributes();
            TestSetupChecks();
            TestFriendlyErrors();
            TestPayloadResolution();
            TestSettingsRoundtrip();

            Console.WriteLine();
            Console.WriteLine("passed: " + _passed + ", failed: " + _failed);
            return _failed == 0 ? 0 : 1;
        }

        private static string FindCurriculumJson()
        {
            // Tests/bin/... からリポジトリ内を探す（最大8階層さかのぼる）
            string dir = AppContext.BaseDirectory;
            for (int i = 0; i < 8 && dir != null; i++)
            {
                string candidate = Path.Combine(dir, "hub_app", "data", "curriculum.json");
                if (File.Exists(candidate))
                {
                    return candidate;
                }
                dir = Path.GetDirectoryName(dir);
            }
            return null;
        }

        private static void Check(bool condition, string name)
        {
            if (condition)
            {
                _passed += 1;
                Console.WriteLine("PASS: " + name);
            }
            else
            {
                _failed += 1;
                Console.WriteLine("FAIL: " + name);
            }
        }

        private static string Fixture(string name)
        {
            // フィクスチャはソースツリー側から探す
            string dir = AppContext.BaseDirectory;
            for (int i = 0; i < 8 && dir != null; i++)
            {
                string candidate = Path.Combine(dir, "Tests", "fixtures", name);
                if (File.Exists(candidate))
                {
                    return File.ReadAllText(candidate);
                }
                dir = Path.GetDirectoryName(dir);
            }
            throw new FileNotFoundException("fixture not found: " + name);
        }

        // ---------------- カリキュラム総数 ----------------

        private static void TestCurriculumTotals(CurriculumIndex index)
        {
            Check(index.LessonTotal == 99, "lessons == 99 (actual " + index.LessonTotal + ")");
            Check(index.DenominatorTotal == 888,
                "denominator (numbered+summary) == 888 (actual " + index.DenominatorTotal + ")");
            Check(index.ExTotal == 10, "ex == 10 (actual " + index.ExTotal + ")");
            Check(index.Modules.Count == 898, "modules == 898 (actual " + index.Modules.Count + ")");
        }

        // ---------------- 進捗の統合ルール ----------------

        private static void TestMergeRules(CurriculumIndex index)
        {
            var store = new ProgressStore(index);
            store.MergeJson(Fixture("blender_progress.json"));   // 形式A（ネスト）
            store.MergeJson(Fixture("ae_progress_legacy.json")); // 形式B（フラット・AE旧形式）
            store.MergeJson(Fixture("unity_progress.json"));     // 形式A（EX 含む）

            var blender = store.StatsFor("blender");
            Check(blender.Total == 318, "blender total == 318 (actual " + blender.Total + ")");
            Check(blender.Cleared == 2, "blender cleared == 2 (actual " + blender.Cleared + ")");
            Check(blender.InProgress == 2, "blender inProgress == 2 (actual " + blender.InProgress + ")");

            var ae = store.StatsFor("aftereffects");
            Check(ae.Total == 253, "ae total == 253 (actual " + ae.Total + ")");
            Check(ae.Cleared == 1, "ae cleared == 1 (actual " + ae.Cleared + ")");
            Check(ae.InProgress == 1, "ae inProgress == 1 (actual " + ae.InProgress + ")");

            var unity = store.StatsFor("unity");
            Check(unity.Total == 317, "unity total == 317 (actual " + unity.Total + ")");
            Check(unity.Cleared == 1, "unity cleared == 1 (actual " + unity.Cleared + ")");
            Check(unity.ExTotal == 10 && unity.ExCleared == 1,
                "unity ex == 1/10 cleared (actual " + unity.ExCleared + "/" + unity.ExTotal + ")");

            var total = store.TotalStats();
            Check(total.Total == 888, "total denominator == 888 (actual " + total.Total + ")");
            Check(total.Cleared == 4, "total cleared == 4 (actual " + total.Cleared + ")");
            Check(total.ExTotal == 10 && total.ExCleared == 1, "total ex == 1/10");

            // カリキュラムに無い ID は取り込まれない
            Check(store.EntryOf("XX-99-99") == null, "unknown module id is ignored");

            // 競合の解決（hub_app の書き出し形式＝形式B を後から統合）
            store.MergeJson(Fixture("export_progress.json"));

            var e1 = store.EntryOf("BL-00-01");
            Check(e1 != null && e1.Status == "CLEARED" && e1.Attempts == 2,
                "rank wins over attempts (BL-00-01 stays CLEARED att=2)");
            var e2 = store.EntryOf("BL-00-02");
            Check(e2 != null && e2.Status == "CLEARED",
                "higher rank wins (BL-00-02 becomes CLEARED)");
            var e3 = store.EntryOf("BL-00-03");
            Check(e3 != null && e3.ClearedAt == "2026-02-01T00:00:00+00:00",
                "later cleared_at wins on tie (BL-00-03)");
            var e4 = store.EntryOf("BL-00-04");
            Check(e4 != null && e4.Status == "IN_PROGRESS" && e4.Attempts == 3,
                "more attempts wins on rank tie (BL-00-04 att=3)");
            Check(store.StatsFor("blender").Cleared == 3,
                "blender cleared == 3 after export merge (actual " +
                store.StatsFor("blender").Cleared + ")");
        }

        // ---------------- 進捗ファイルの場所 ----------------

        private static void TestProgressLocations()
        {
            string root = NewTempDir();
            try
            {
                string appData = Path.Combine(root, "Roaming");
                foreach (var version in new[] { "4.5", "5.3" })
                {
                    string p = Path.Combine(appData, "Blender Foundation", "Blender", version,
                        "config", "cg_practical_lab", "progress.json");
                    Directory.CreateDirectory(Path.GetDirectoryName(p));
                    File.WriteAllText(p, "{}");
                }
                var candidates = ProgressLocations.BlenderProgressCandidates(appData);
                Check(candidates.Count == 2,
                    "blender progress candidates == 2 versions (actual " + candidates.Count + ")");
                Check(candidates.Exists(c => c.Contains("5.3")), "candidates include 5.3");

                string blenderNew = ProgressLocations.BlenderProgressPath(Path.Combine(root, "Docs"));
                Check(blenderNew != null && blenderNew.EndsWith(
                        Path.Combine("CG_Practical_Lab", "progress_blender.json")),
                    "blender progress path shape (documents/progress_blender.json)");
                Check(ProgressLocations.BlenderProgressPath("") == null,
                    "blender progress path is null without documents dir");

                string ae = ProgressLocations.AeProgressPath(Path.Combine(root, "Docs"));
                Check(ae != null && ae.EndsWith(Path.Combine("CG_Practical_Lab", "progress.json")),
                    "ae progress path shape");

                string unity = ProgressLocations.UnityProgressPath(Path.Combine(root, "Docs"));
                Check(unity != null && unity.EndsWith(
                        Path.Combine("CG_Practical_Lab", "progress_unity.json")),
                    "unity progress path shape (documents/progress_unity.json)");
                Check(ProgressLocations.UnityProgressPath("") == null,
                    "unity progress path is null without documents dir");

                string unityLegacy = ProgressLocations.UnityLegacyProgressPath(
                    Path.Combine(root, "Proj"));
                Check(unityLegacy != null && unityLegacy.EndsWith(
                        Path.Combine("Library", "CgPracticalLab", "progress.json")),
                    "unity legacy progress path shape (Library)");
                Check(ProgressLocations.UnityLegacyProgressPath("") == null,
                    "unity legacy progress path is null without project");
            }
            finally
            {
                Directory.Delete(root, true);
            }
        }

        // ---------------- Unity 進捗の新保存先と旧保存先フォールバック ----------------

        private static string UnityProgressJson(
            string moduleId, string status, int attempts, bool withSchemaVersion)
        {
            string schema = withSchemaVersion
                ? "\"schema_version\":1,\"host\":\"unity\",\"lab_version\":\"v0.1.2\","
                : "";
            return "{" + schema + "\"course_id\":\"cg_practical_lab\",\"lessons\":{"
                + "\"UN-00\":{\"status\":\"IN_PROGRESS\",\"modules\":{"
                + "\"" + moduleId + "\":{\"status\":\"" + status
                + "\",\"attempts\":" + attempts
                + ",\"cleared_at\":\"2026-01-03T00:00:00Z\",\"manual\":false}}}}}";
        }

        private static void TestUnityProgressFallback(CurriculumIndex index)
        {
            string root = NewTempDir();
            try
            {
                string docs = Path.Combine(root, "Docs");
                string project = Path.Combine(root, "Proj");
                string primary = ProgressLocations.UnityProgressPath(docs);
                string legacy = ProgressLocations.UnityLegacyProgressPath(project);

                // (a) 旧保存先しか無い場合は旧保存先を読む
                Touch(legacy);
                File.WriteAllText(legacy,
                    UnityProgressJson("UN-00-01", "CLEARED", 2, false));
                var storeA = new ProgressStore(index);
                storeA.LoadFileWithFallback("unity", primary, legacy);
                Check(storeA.StatusOf("UN-00-01") == "CLEARED",
                    "unity fallback: legacy-only progress is loaded");
                var recordA = storeA.LoadedFiles[0];
                Check(recordA.Found && recordA.Path == legacy
                        && recordA.Error == null && recordA.Note != null,
                    "unity fallback: legacy record carries path and note");

                // (b) 両方ある場合は新保存先を優先し、旧保存先は読まない
                Touch(primary);
                File.WriteAllText(primary,
                    UnityProgressJson("UN-00-02", "CLEARED", 1, true));
                var storeB = new ProgressStore(index);
                storeB.LoadFileWithFallback("unity", primary, legacy);
                Check(storeB.StatusOf("UN-00-02") == "CLEARED",
                    "unity fallback: primary progress is loaded");
                Check(storeB.StatusOf("UN-00-01") == "NOT_STARTED",
                    "unity fallback: legacy is not merged when primary exists");
                var recordB = storeB.LoadedFiles[0];
                Check(recordB.Found && recordB.Path == primary
                        && recordB.Error == null && recordB.Note == null,
                    "unity fallback: primary record has no fallback note");

                // (c) 新保存先が壊れている場合は旧保存先で表示を続ける
                File.WriteAllText(primary, "{\"lessons\": {\"UN-00\": ");
                var storeC = new ProgressStore(index);
                storeC.LoadFileWithFallback("unity", primary, legacy);
                Check(storeC.StatusOf("UN-00-01") == "CLEARED",
                    "unity fallback: corrupt primary falls back to legacy");
                var recordC = storeC.LoadedFiles[0];
                Check(recordC.Found && recordC.Path == legacy
                        && recordC.Error == null && recordC.Note != null,
                    "unity fallback: corrupt primary record points at legacy");

                // (d) どちらも無い場合は新保存先を未発見として記録する
                File.Delete(primary);
                File.Delete(legacy);
                var storeD = new ProgressStore(index);
                storeD.LoadFileWithFallback("unity", primary, legacy);
                var recordD = storeD.LoadedFiles[0];
                Check(!recordD.Found && recordD.Path == primary
                        && recordD.Error == null,
                    "unity fallback: missing files record primary as not found");

                // (e) schema_version の有無によらず進捗形式として読める
                var storeE = new ProgressStore(index);
                storeE.MergeJson(UnityProgressJson("UN-00-03", "IN_PROGRESS", 1, true));
                storeE.MergeJson(UnityProgressJson("UN-00-04", "CLEARED", 1, false));
                Check(storeE.StatusOf("UN-00-03") == "IN_PROGRESS"
                        && storeE.StatusOf("UN-00-04") == "CLEARED",
                    "unity fallback: progress parses with and without schema_version");
            }
            finally
            {
                Directory.Delete(root, true);
            }
        }

        // ---------------- ホスト検出 ----------------

        private static void TestDetection()
        {
            string root = NewTempDir();
            try
            {
                string pf = Path.Combine(root, "ProgramFiles");
                // Blender: 4.5 と 5.3 があれば名前の降順で 5.3 が選ばれる
                Touch(Path.Combine(pf, "Blender Foundation", "Blender 4.5", "blender.exe"));
                string blender53 = Path.Combine(pf, "Blender Foundation", "Blender 5.3", "blender.exe");
                Touch(blender53);
                Check(HostDetection.FindBlender(pf) == blender53,
                    "blender detection picks newest version folder");

                // AE: 2024 と 2025 があれば辞書順で最後の 2025
                Directory.CreateDirectory(Path.Combine(
                    pf, "Adobe", "Adobe After Effects 2024", "Support Files", "Scripts"));
                Directory.CreateDirectory(Path.Combine(
                    pf, "Adobe", "Adobe After Effects 2025", "Support Files", "Scripts"));
                string panels = HostDetection.FindAePanelsDir(pf);
                Check(panels != null && panels.Contains("2025") &&
                      panels.EndsWith(Path.Combine("ScriptUI Panels")),
                    "ae detection picks latest panels dir");

                // 何も無い場所では null（graceful）
                string empty = Path.Combine(root, "Empty");
                Directory.CreateDirectory(empty);
                Check(HostDetection.FindAePanelsDir(empty) == null, "ae detection null when absent");
            }
            finally
            {
                Directory.Delete(root, true);
            }
        }

        // ---------------- アドオン ZIP の自動生成 ----------------

        private static void TestAddonZipBuild()
        {
            string root = NewTempDir();
            try
            {
                string source = Path.Combine(root, "blender_practical_lab");
                Touch(Path.Combine(source, "__init__.py"));
                Touch(Path.Combine(source, "core", "progress.py"));
                Touch(Path.Combine(source, "__pycache__", "junk.pyc"));

                string zipPath = PayloadResolver.BuildAddonZip(source);
                Check(File.Exists(zipPath), "addon zip built");
                using (var archive = ZipFile.OpenRead(zipPath))
                {
                    bool hasInit = false;
                    bool hasCore = false;
                    bool hasPycache = false;
                    foreach (var entry in archive.Entries)
                    {
                        string name = entry.FullName.Replace('\\', '/');
                        if (name == "blender_practical_lab/__init__.py") { hasInit = true; }
                        if (name == "blender_practical_lab/core/progress.py") { hasCore = true; }
                        if (name.Contains("__pycache__")) { hasPycache = true; }
                    }
                    Check(hasInit, "zip has blender_practical_lab/__init__.py at top level");
                    Check(hasCore, "zip has nested files");
                    Check(!hasPycache, "zip excludes __pycache__");
                }
            }
            finally
            {
                Directory.Delete(root, true);
            }
        }

        // ---------------- コピー処理 ----------------

        private static void TestFileOps()
        {
            string root = NewTempDir();
            try
            {
                string payload = Path.Combine(root, "03_AfterEffects");
                Touch(Path.Combine(payload, "CG_Practical_Lab.jsx"));
                Touch(Path.Combine(payload, "Lessons", "AE-00.json"));
                string panels = Path.Combine(root, "Panels");
                FileOps.CopyAePanel(payload, panels);
                Check(File.Exists(Path.Combine(panels, "CG_Practical_Lab.jsx")), "ae jsx copied");
                Check(File.Exists(Path.Combine(panels, "Lessons", "AE-00.json")), "ae lessons copied");

                // Lessons の入れ替え: 古いファイルが残らない
                Touch(Path.Combine(panels, "Lessons", "STALE.json"));
                FileOps.CopyAePanel(payload, panels);
                Check(!File.Exists(Path.Combine(panels, "Lessons", "STALE.json")),
                    "ae lessons replaced on re-copy");

                string package = Path.Combine(root, "com.cg-practical-lab.unity");
                Touch(Path.Combine(package, "package.json"));
                string project = Path.Combine(root, "MyProject");
                FileOps.CopyUnityPackage(package, project);
                Check(File.Exists(Path.Combine(
                        project, "Packages", "com.cg-practical-lab.unity", "package.json")),
                    "unity package copied into Packages/");
            }
            finally
            {
                Directory.Delete(root, true);
            }
        }

        // ---------------- ステージング入れ替え（セットアップ堅牢化） ----------------

        private static void TestStagingSwap()
        {
            string root = NewTempDir();
            try
            {
                string package = Path.Combine(root, "com.cg-practical-lab.unity");
                Touch(Path.Combine(package, "package.json"));
                Touch(Path.Combine(package, "Editor", "Window.cs"));
                string project = Path.Combine(root, "MyProject");
                string dest = Path.Combine(project, "Packages", "com.cg-practical-lab.unity");

                FileOps.CopyUnityPackage(package, project);
                Check(File.Exists(Path.Combine(dest, "Editor", "Window.cs")),
                    "staging: unity package installed");

                // 再実行: 古いファイルと読み取り専用ファイルがあっても入れ替わる
                Touch(Path.Combine(dest, "STALE.txt"));
                string readOnlyFile = Path.Combine(dest, "Editor", "Window.cs");
                File.SetAttributes(readOnlyFile,
                    File.GetAttributes(readOnlyFile) | FileAttributes.ReadOnly);
                FileOps.CopyUnityPackage(package, project);
                Check(!File.Exists(Path.Combine(dest, "STALE.txt")),
                    "staging: stale file removed on re-copy");
                Check(File.Exists(Path.Combine(dest, "package.json")),
                    "staging: package still present after re-copy over read-only files");

                // ステージング／退避フォルダが Packages に残っていない
                string packagesDir = Path.Combine(project, "Packages");
                bool leftovers = false;
                foreach (var dir in Directory.GetDirectories(packagesDir))
                {
                    string name = Path.GetFileName(dir);
                    if (name.StartsWith(".cgpl-")) { leftovers = true; }
                }
                Check(!leftovers, "staging: no .cgpl-* leftovers in Packages/");

                // コピー元が無い場合は失敗し、旧パッケージは無傷で残る
                // （旧方式の「削除→コピー」では半端に消えた状態が残っていた）
                bool threw = false;
                try
                {
                    FileOps.CopyUnityPackage(Path.Combine(root, "missing-package"), project);
                }
                catch (Exception)
                {
                    threw = true;
                }
                Check(threw, "staging: missing source throws");
                Check(File.Exists(Path.Combine(dest, "package.json")) &&
                      File.Exists(Path.Combine(dest, "Editor", "Window.cs")),
                    "staging: old package intact after failed copy");

                // AE Lessons も読み取り専用があっても入れ替わる
                string payload = Path.Combine(root, "03_AfterEffects");
                Touch(Path.Combine(payload, "CG_Practical_Lab.jsx"));
                Touch(Path.Combine(payload, "Lessons", "AE-00.json"));
                string panels = Path.Combine(root, "Panels");
                FileOps.CopyAePanel(payload, panels);
                string aeReadOnly = Path.Combine(panels, "Lessons", "AE-00.json");
                File.SetAttributes(aeReadOnly,
                    File.GetAttributes(aeReadOnly) | FileAttributes.ReadOnly);
                Touch(Path.Combine(panels, "Lessons", "STALE.json"));
                FileOps.CopyAePanel(payload, panels);
                Check(!File.Exists(Path.Combine(panels, "Lessons", "STALE.json")),
                    "staging: ae lessons replaced over read-only files");
                bool aeLeftovers = false;
                foreach (var dir in Directory.GetDirectories(panels))
                {
                    if (Path.GetFileName(dir).StartsWith(".cgpl-")) { aeLeftovers = true; }
                }
                Check(!aeLeftovers, "staging: no .cgpl-* leftovers in Panels/");
            }
            finally
            {
                FileOps.TryDeleteDirectory(root);
            }
        }

        // ---------------- リトライと属性解除 ----------------

        private static void TestRetryAndAttributes()
        {
            // 一時的な IOException は再試行で通る
            int calls = 0;
            FileOps.Retry(() =>
            {
                calls += 1;
                if (calls < 3)
                {
                    throw new IOException("transient");
                }
            }, attempts: 3, retryDelayMs: 0);
            Check(calls == 3, "retry: succeeds on 3rd attempt (calls=" + calls + ")");

            // 回数を使い切ったら例外を投げる
            int failCalls = 0;
            bool threwIo = false;
            try
            {
                FileOps.Retry(() =>
                {
                    failCalls += 1;
                    throw new UnauthorizedAccessException("denied");
                }, attempts: 3, retryDelayMs: 0);
            }
            catch (UnauthorizedAccessException)
            {
                threwIo = true;
            }
            Check(threwIo && failCalls == 3,
                "retry: gives up after 3 attempts (calls=" + failCalls + ")");

            // 対象外の例外はリトライしない
            int otherCalls = 0;
            bool threwOther = false;
            try
            {
                FileOps.Retry(() =>
                {
                    otherCalls += 1;
                    throw new ArgumentException("bad");
                }, attempts: 3, retryDelayMs: 0);
            }
            catch (ArgumentException)
            {
                threwOther = true;
            }
            Check(threwOther && otherCalls == 1,
                "retry: non-IO exceptions are not retried (calls=" + otherCalls + ")");

            // 読み取り専用属性の再帰解除
            string root = NewTempDir();
            try
            {
                string file = Path.Combine(root, "sub", "a.txt");
                Touch(file);
                File.SetAttributes(file, File.GetAttributes(file) | FileAttributes.ReadOnly);
                FileOps.ClearReadOnlyRecursive(root);
                Check((File.GetAttributes(file) & FileAttributes.ReadOnly) == 0,
                    "attributes: read-only cleared recursively");

                // 存在しないパスでも例外にならない
                FileOps.ClearReadOnlyRecursive(Path.Combine(root, "nope"));
                Check(FileOps.TryDeleteDirectory(Path.Combine(root, "nope")),
                    "attributes: TryDeleteDirectory tolerates missing dir");
            }
            finally
            {
                FileOps.TryDeleteDirectory(root);
            }
        }

        // ---------------- セットアップ事前チェック ----------------

        private static void TestSetupChecks()
        {
            Check(UnityProjectChecks.IsUnderOneDrive(
                    @"C:\Users\zhang_et30uk\OneDrive\Desktop\My project"),
                "onedrive: desktop-sync path detected");
            Check(UnityProjectChecks.IsUnderOneDrive(@"C:\Users\a\OneDrive - Contoso\Proj"),
                "onedrive: business folder detected");
            Check(UnityProjectChecks.IsUnderOneDrive("C:/Users/a/OneDrive/Proj"),
                "onedrive: forward-slash path detected");
            Check(!UnityProjectChecks.IsUnderOneDrive(@"C:\UnityProjects\My project"),
                "onedrive: plain path not flagged");
            Check(!UnityProjectChecks.IsUnderOneDrive(@"C:\Users\a\OneDrive2\Proj"),
                "onedrive: OneDrive2 is not flagged");
            Check(!UnityProjectChecks.IsUnderOneDrive(@"C:\Users\a\MyOneDrive\Proj"),
                "onedrive: MyOneDrive is not flagged");
            Check(!UnityProjectChecks.IsUnderOneDrive(""), "onedrive: empty path not flagged");
            Check(!UnityProjectChecks.IsUnderOneDrive(null), "onedrive: null path not flagged");

            string root = NewTempDir();
            try
            {
                string project = Path.Combine(root, "Proj");
                Directory.CreateDirectory(Path.Combine(project, "Assets"));
                Directory.CreateDirectory(Path.Combine(project, "ProjectSettings"));
                Check(UnityProjectChecks.LooksLikeUnityProject(project),
                    "unity project shape detected");
                Check(!UnityProjectChecks.LooksLikeUnityProject(root),
                    "non-project folder not flagged as unity project");
                Check(!UnityProjectChecks.IsUnityEditorRunning(project),
                    "lockfile: absent means not running");
                Touch(Path.Combine(project, "Temp", "UnityLockfile"));
                Check(UnityProjectChecks.IsUnityEditorRunning(project),
                    "lockfile: Temp/UnityLockfile means running");
                Check(!UnityProjectChecks.IsUnityEditorRunning(""),
                    "lockfile: empty project means not running");
            }
            finally
            {
                FileOps.TryDeleteDirectory(root);
            }
        }

        // ---------------- 学習者向けエラー文 ----------------

        private static void TestFriendlyErrors()
        {
            string denied = FriendlyErrors.Describe(
                new UnauthorizedAccessException("Access to the path 'x' is denied."),
                "Unity の教材コピー");
            Check(denied.Contains("Unity の教材コピー") && denied.Contains("OneDrive"),
                "friendly: access denied gives japanese guidance with OneDrive hint");
            Check(!denied.Contains("Access to the path"),
                "friendly: raw english exception not in main message");

            string missing = FriendlyErrors.Describe(new DirectoryNotFoundException("nope"));
            Check(missing.Contains("リリース ZIP"),
                "friendly: not-found points to release zip");

            string generic = FriendlyErrors.Describe(new InvalidOperationException("boom"));
            Check(generic.Contains("手動で入れる場合"),
                "friendly: generic error points to manual steps");

            string detail = FriendlyErrors.Detail(new IOException("disk"));
            Check(detail.Contains("IOException") && detail.Contains("disk"),
                "friendly: detail keeps exception type and message for log");
        }

        // ---------------- ペイロード解決・不在検出（v0.1.2） ----------------

        private static void TestPayloadResolution()
        {
            string root = NewTempDir();
            try
            {
                // 正常なリリース配置: <release>/05_DesktopApp/CGPracticalLab.exe
                string release = Path.Combine(root, "CG_PRACTICAL_LAB_v0.1");
                string exeDir = Path.Combine(release, "05_DesktopApp");
                Touch(Path.Combine(release, "01_Blender", "blender_practical_lab.zip"));
                Touch(Path.Combine(release, "03_AfterEffects", "CG_Practical_Lab.jsx"));
                Touch(Path.Combine(release, "02_Unity", "com.cg-practical-lab.unity", "package.json"));
                Directory.CreateDirectory(exeDir);

                var ok = new PayloadResolver(exeDir);
                Check(ok.ReleaseRoot == release,
                    "payload: release root found from 05_DesktopApp (actual " + ok.ReleaseRoot + ")");
                Check(!ok.IsPayloadMissing && ok.HasAnyPayload,
                    "payload: full release is not missing");
                Check(ok.HasBlenderPayload && ok.HasAePayload && ok.HasUnityPayload,
                    "payload: all three payloads detected");
                Check(ok.MissingPayloadDescriptions().Length == 0,
                    "payload: no missing descriptions for full release");

                // exe をリリース直下に置いた配置
                var atRoot = new PayloadResolver(release);
                Check(atRoot.ReleaseRoot == release && !atRoot.IsPayloadMissing,
                    "payload: exe at release root resolves");

                // exe 単体コピー（兄弟フォルダ無し）→ 不在検出
                string lone = Path.Combine(root, "Desktop");
                Directory.CreateDirectory(lone);
                var missing = new PayloadResolver(lone);
                Check(missing.IsPayloadMissing,
                    "payload: lone exe copy is detected as missing");
                Check(missing.MissingPayloadDescriptions().Length == 3,
                    "payload: lone exe reports all 3 payloads missing (actual " +
                    missing.MissingPayloadDescriptions().Length + ")");

                // フォルダ選択による救済: ルート自体を選ぶ
                Check(missing.TrySetReleaseRoot(release) && !missing.IsPayloadMissing,
                    "payload: picking the release root resolves the payload");
                Check(missing.ReleaseRoot == release,
                    "payload: release root updated after pick");

                // 救済: 05_DesktopApp を選んでも親へ正規化される
                var viaSub = new PayloadResolver(lone);
                Check(viaSub.TrySetReleaseRoot(exeDir) && viaSub.ReleaseRoot == release,
                    "payload: picking 05_DesktopApp normalizes to its parent root");

                // 救済: 展開先の親フォルダを選んでも子のルートへ正規化される
                var viaParent = new PayloadResolver(lone);
                Check(viaParent.TrySetReleaseRoot(root) && viaParent.ReleaseRoot == release,
                    "payload: picking the parent folder finds the child release root");

                // 無関係なフォルダは受け付けず、解決は変わらない
                string unrelated = Path.Combine(root, "unrelated");
                Directory.CreateDirectory(unrelated);
                var rejected = new PayloadResolver(lone);
                Check(!rejected.TrySetReleaseRoot(unrelated) && rejected.IsPayloadMissing,
                    "payload: unrelated folder is rejected and stays missing");
                Check(!rejected.TrySetReleaseRoot(null) && !rejected.TrySetReleaseRoot(""),
                    "payload: null/empty folder is rejected");

                // 明示ルート（前回選択の復元）: 有効なら優先、無効なら自動探索へ戻る
                var restored = new PayloadResolver(lone, release);
                Check(restored.ReleaseRoot == release && !restored.IsPayloadMissing,
                    "payload: explicit release root (saved pick) is honored");
                var staleOverride = new PayloadResolver(exeDir, unrelated);
                Check(staleOverride.ReleaseRoot == release && !staleOverride.IsPayloadMissing,
                    "payload: stale explicit root falls back to auto-detection");

                // 自己修復ルート: 配布 ZIP が無くてもソースフォルダがあれば
                // Blender ペイロードは「見つかっている」扱い（不在案内を出さない）
                string srcRelease = Path.Combine(root, "src-release");
                Touch(Path.Combine(srcRelease, "01_Blender", "blender_practical_lab", "__init__.py"));
                string srcExe = Path.Combine(srcRelease, "05_DesktopApp");
                Directory.CreateDirectory(srcExe);
                var selfHeal = new PayloadResolver(srcExe);
                Check(selfHeal.HasBlenderPayload,
                    "payload: source folder counts as blender payload (self-heal)");
                Check(!selfHeal.IsPayloadMissing,
                    "payload: self-heal route suppresses the missing dialog");
                Check(selfHeal.MissingPayloadDescriptions().Length == 2,
                    "payload: self-heal release still reports AE/Unity missing (actual " +
                    selfHeal.MissingPayloadDescriptions().Length + ")");

                // フォルダだけあって中身が空の壊れた展開 → 不在として検出
                string emptyRelease = Path.Combine(root, "empty-release");
                Directory.CreateDirectory(Path.Combine(emptyRelease, "01_Blender"));
                Directory.CreateDirectory(Path.Combine(emptyRelease, "03_AfterEffects"));
                string emptyExe = Path.Combine(emptyRelease, "05_DesktopApp");
                Directory.CreateDirectory(emptyExe);
                var empty = new PayloadResolver(emptyExe);
                Check(empty.ReleaseRoot == emptyRelease && empty.IsPayloadMissing,
                    "payload: empty payload folders count as missing (broken extract)");

                // IsReleaseRoot / TryNormalizeReleaseRoot の直接検証
                Check(PayloadResolver.IsReleaseRoot(release), "payload: IsReleaseRoot true for release");
                Check(!PayloadResolver.IsReleaseRoot(lone), "payload: IsReleaseRoot false for lone dir");
                Check(!PayloadResolver.IsReleaseRoot(null), "payload: IsReleaseRoot false for null");
                string normalized;
                Check(PayloadResolver.TryNormalizeReleaseRoot(exeDir, out normalized) &&
                      normalized == release,
                    "payload: TryNormalizeReleaseRoot maps 05_DesktopApp to root");
                Check(!PayloadResolver.TryNormalizeReleaseRoot(unrelated, out normalized) &&
                      normalized == null,
                    "payload: TryNormalizeReleaseRoot rejects unrelated folder");
            }
            finally
            {
                FileOps.TryDeleteDirectory(root);
            }
        }

        // ---------------- 設定の往復 ----------------

        private static void TestSettingsRoundtrip()
        {
            string root = NewTempDir();
            try
            {
                var settings = AppSettings.Load(root);
                settings.UnityProjectPath = Path.Combine(root, "MyProject");
                settings.ReleaseRootOverride = Path.Combine(root, "CG_PRACTICAL_LAB_v0.1");
                settings.Save();
                var loaded = AppSettings.Load(root);
                Check(loaded.UnityProjectPath == settings.UnityProjectPath,
                    "settings roundtrip (unityProjectPath)");
                Check(loaded.ReleaseRootOverride == settings.ReleaseRootOverride,
                    "settings roundtrip (releaseRootOverride)");
                Check(File.Exists(Path.Combine(
                        root, "CGPracticalLab", "settings.json")),
                    "settings file at %APPDATA%/CGPracticalLab/settings.json");
            }
            finally
            {
                Directory.Delete(root, true);
            }
        }

        // ---------------- 小物 ----------------

        private static string NewTempDir()
        {
            string dir = Path.Combine(
                Path.GetTempPath(), "cgpl_tests_" + Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(dir);
            return dir;
        }

        private static void Touch(string path)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            File.WriteAllText(path, "x");
        }
    }
}
