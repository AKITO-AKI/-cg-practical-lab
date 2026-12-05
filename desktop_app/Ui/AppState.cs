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

    /// <summary>見た目の共通設定（落ち着いた単色アクセント + 標準コントロール）。</summary>
    public static class Theme
    {
        public static readonly System.Drawing.Color Accent =
            System.Drawing.Color.FromArgb(43, 108, 176);
        public static readonly System.Drawing.Color AccentDark =
            System.Drawing.Color.FromArgb(35, 88, 143);
        public static readonly System.Drawing.Color TextMuted =
            System.Drawing.Color.FromArgb(96, 108, 118);
        public static readonly System.Drawing.Color OkGreen =
            System.Drawing.Color.FromArgb(38, 127, 74);
        public static readonly System.Drawing.Color WarnAmber =
            System.Drawing.Color.FromArgb(176, 116, 20);

        public static System.Drawing.Font BaseFont
        {
            get { return new System.Drawing.Font("Yu Gothic UI", 9F); }
        }

        public static System.Drawing.Font HeadingFont
        {
            get { return new System.Drawing.Font("Yu Gothic UI", 12F, System.Drawing.FontStyle.Bold); }
        }

        public static System.Drawing.Font SmallFont
        {
            get { return new System.Drawing.Font("Yu Gothic UI", 8.5F); }
        }
    }
}
