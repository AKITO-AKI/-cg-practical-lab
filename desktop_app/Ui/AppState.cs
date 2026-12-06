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
            state.Payload = new PayloadResolver(AppContext.BaseDirectory);
            return state;
        }

        /// <summary>3ホストの進捗ファイルを読み込んだ ProgressStore を作る。</summary>
        public ProgressStore LoadProgress()
        {
            var store = new ProgressStore(Curriculum);
            foreach (var path in ProgressLocations.BlenderProgressCandidates(RoamingAppData))
            {
                store.LoadFile("blender", path);
            }
            string unityPath = ProgressLocations.UnityProgressPath(Settings.UnityProjectPath);
            if (unityPath != null)
            {
                store.LoadFile("unity", unityPath);
            }
            string aePath = ProgressLocations.AeProgressPath(MyDocuments);
            if (aePath != null)
            {
                store.LoadFile("aftereffects", aePath);
            }
            return store;
        }
    }
}
