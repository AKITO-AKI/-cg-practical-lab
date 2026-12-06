using System;
using System.IO;
using System.Reflection;
using CgPracticalLab.Core;

namespace CgPracticalLab
{
    /// <summary>画面全体で共有する状態（カリキュラム・設定・ペイロード解決）。</summary>
    public sealed class AppState
    {
        public CurriculumIndex Curriculum { get; private set; }
        public AppSettings Settings { get; private set; }
        public PayloadResolver Payload { get; private set; }

        public string RoamingAppData
        {
            get { return Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData); }
        }

        public string MyDocuments
        {
            get { return Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments); }
        }

        public string ProgramFiles
        {
            get { return HostDetection.DefaultProgramFiles; }
        }

        public static AppState Load()
        {
            var state = new AppState();
            // カリキュラムは埋め込み資源から読む（アプリ単体で閲覧できるように）
            var assembly = Assembly.GetExecutingAssembly();
            using (var stream = assembly.GetManifestResourceStream("CgPracticalLab.curriculum.json"))
            {
                if (stream == null)
                {
                    throw new InvalidOperationException("カリキュラムデータ（埋め込み）が見つかりません。");
                }
                using (var reader = new StreamReader(stream))
                {
                    state.Curriculum = CurriculumIndex.FromJson(reader.ReadToEnd());
                }
            }
            string appData = Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData);
            state.Settings = AppSettings.Load(appData);
            // 前回ユーザーが選んだ展開済みフォルダがあれば優先する
            // （無効になっていれば exe の場所からの自動探索へ戻る）
            state.Payload = new PayloadResolver(
                AppContext.BaseDirectory, state.Settings.ReleaseRootOverride);
            return state;
        }

        /// <summary>
        /// ペイロード不在案内で選ばれたフォルダをリリースルートとして
        /// 受け付け、設定に保存する。受け付けられなければ false。
        /// </summary>
        public bool ApplyReleaseRootPick(string candidate)
        {
            if (!Payload.TrySetReleaseRoot(candidate))
            {
                return false;
            }
            Settings.ReleaseRootOverride = Payload.ReleaseRoot;
            Settings.Save();
            return true;
        }

        /// <summary>3ホストの進捗ファイルを読み込んだ ProgressStore を作る。</summary>
        public ProgressStore LoadProgress()
        {
            var store = new ProgressStore(Curriculum);
            // Blender: 新保存先（ドキュメント内 progress_blender.json）を読み、
            // 旧保存先（Blender設定フォルダ配下）も互換のためマージする
            string blenderNewPath = ProgressLocations.BlenderProgressPath(MyDocuments);
            if (blenderNewPath != null)
            {
                store.LoadFile("blender", blenderNewPath);
            }
            foreach (var path in ProgressLocations.BlenderProgressCandidates(RoamingAppData))
            {
                store.LoadFile("blender", path);
            }
            // Unity: 新保存先（ドキュメント内 progress_unity.json）を優先し、
            // 無い場合は旧保存先（プロジェクト内 Library 配下）を読む
            store.LoadFileWithFallback(
                "unity",
                ProgressLocations.UnityProgressPath(MyDocuments),
                ProgressLocations.UnityLegacyProgressPath(Settings.UnityProjectPath));
            string aePath = ProgressLocations.AeProgressPath(MyDocuments);
            if (aePath != null)
            {
                store.LoadFile("aftereffects", aePath);
            }
            return store;
        }
    }
}
