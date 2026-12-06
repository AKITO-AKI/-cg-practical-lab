using System;
using System.Drawing;
using System.Windows.Forms;

namespace CgPracticalLab
{
    /// <summary>
    /// はじめにタブ。使い方の要点をカードで表示する。
    /// 学習の進め方は3ホストのガイドと同じ言葉
    /// （「いまやること」→「確認する」→合格したら次へ）で説明する。
    /// </summary>
    public sealed class IntroTab : UserControl
    {
        private readonly FlowLayoutPanel _flow;

        public IntroTab()
        {
            Dock = DockStyle.Fill;
            BackColor = Theme.Background;

            _flow = new FlowLayoutPanel
            {
                Dock = DockStyle.Fill,
                FlowDirection = FlowDirection.TopDown,
                WrapContents = false,
                AutoScroll = true,
                BackColor = Theme.Background,
                Padding = new Padding(18, 14, 18, 14),
            };
            Controls.Add(_flow);

            var title = UiFactory.Title("CG PRACTICAL LAB へようこそ");
            title.Margin = new Padding(0, 0, 0, 2);
            _flow.Controls.Add(title);

            var version = UiFactory.SmallMuted("バージョン " + AppVersion.Display);
            version.Margin = new Padding(0, 0, 0, 12);
            _flow.Controls.Add(version);

            _flow.Controls.Add(BuildCard(
                "これは何？",
                "CG PRACTICAL LAB は、Blender / Unity / After Effects を、実際のソフトを触りながら学ぶ" +
                "初心者向けの教材です。全99レッスン（Blender 33 + Unity 37 + After Effects 29）で、" +
                "各レッスンは「手順どおりに操作する → ソフト側ができているか判定する」という流れで進みます。" +
                "ネット接続もアカウントも要りません。進み具合（進捗）は自分の PC の中にだけ保存されます。"));

            _flow.Controls.Add(BuildCard(
                "いまやること（3ステップ）",
                "1. 「セットアップ」タブで「セットアップを実行」を押してください。" +
                "入っているソフトを自動で見つけて、教材を使える状態にします。" + Environment.NewLine +
                "　- Blender: アドオンを自動でインストールして有効化します" + Environment.NewLine +
                "　- After Effects: パネル用ファイルを所定のフォルダへコピーします" +
                "（管理者権限の確認画面が出たら「はい」を押してください）" + Environment.NewLine +
                "　- Unity: 先に「プロジェクトを選ぶ」で教材を使いたいプロジェクトを選んでください。" +
                "そのプロジェクトの Packages フォルダへパッケージをコピーします" + Environment.NewLine +
                Environment.NewLine +
                "2. 学習はそれぞれのソフトの中で進めます。" + Environment.NewLine +
                "　- Blender: 3D Viewport で N キー → サイドバーの「PRACTICAL LAB」タブ" + Environment.NewLine +
                "　- Unity: メニュー「Window > PRACTICAL LAB」" + Environment.NewLine +
                "　- After Effects: 「ウィンドウ」メニュー →「CG_Practical_Lab.jsx」" + Environment.NewLine +
                "　最初は Blender の BL-00 から始めるのがおすすめです。" + Environment.NewLine +
                Environment.NewLine +
                "3. 「ダッシュボード」タブで、3つのソフトの進捗をまとめて確認できます。" +
                "「カリキュラム」タブでは、全レッスンの内容を検索・閲覧できます。"));

            _flow.Controls.Add(BuildCard(
                "学習の進め方（3つのソフトで共通）",
                "どのソフトでも進め方は同じです。" + Environment.NewLine +
                "「いまやること」に書かれた手順をやって、「達成条件」を見ながら、" +
                "できたら「確認する」を押してください。合格したら次の手順へ進みます。" +
                "分からないときはヒントを見ながら進めて大丈夫です。"));

            _flow.Controls.Add(BuildCard(
                "進捗ファイルの場所",
                "- Blender: ドキュメントフォルダ内 CG_Practical_Lab\\progress_blender.json"
                + "（旧バージョンの進捗が Blender のユーザーフォルダ内にある場合は、Blender を開いたときに自動で移行されます）" + Environment.NewLine +
                "- Unity: ドキュメントフォルダ内 CG_Practical_Lab\\progress_unity.json"
                + "（旧バージョンの進捗がプロジェクト内 Library にある場合は、Unity を開いたときに自動で移行されます）" + Environment.NewLine +
                "- After Effects: ドキュメントフォルダ内 CG_Practical_Lab\\progress.json"));

            _flow.Controls.Add(BuildCard(
                "困ったときは",
                "- 「教材ファイルが見つかりません」と出たら、zipファイルを展開してから、そのフォルダ内の" +
                "アプリを起動してください（exeだけをコピーしても動きません）。" +
                "展開済みの場合は、案内ダイアログやセットアップタブの「展開済みフォルダを選ぶ」から" +
                "展開したフォルダを指定できます。" + Environment.NewLine +
                "- セットアップが失敗したら、まず対象のソフト（Unity / After Effects / Blender）を閉じて、" +
                "もう一度実行してください。Unity のプロジェクトが OneDrive の中にある場合は、" +
                "OneDrive の同期を一時停止するか、プロジェクトを OneDrive の外へ移すと安定します。" + Environment.NewLine +
                "- このアプリでうまくいかない場合は、リリースフォルダの installers にある" +
                "従来のセットアップ（windows_setup.bat）も同じことができます。" + Environment.NewLine +
                "- 手動で入れる手順は、リリースフォルダの 00_はじめに.md と、製品本体の setup\\SETUP.md にあります。"));

            Resize += (sender, e) => LayoutCards();
            LayoutCards();
        }

        private CardPanel BuildCard(string heading, string body)
        {
            var card = new CardPanel
            {
                AutoSize = true,
                Margin = new Padding(0, 0, 0, 12),
                Padding = new Padding(16, 14, 16, 14),
            };
            var table = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 1,
                RowCount = 2,
                AutoSize = true,
                BackColor = Theme.Surface,
            };
            table.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            table.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            table.Controls.Add(UiFactory.CardHeading(heading), 0, 0);
            var bodyLabel = UiFactory.Body(body);
            bodyLabel.Tag = "body";
            table.Controls.Add(bodyLabel, 0, 1);
            card.Controls.Add(table);
            return card;
        }

        /// <summary>カード幅を画面幅へ追随させ、本文を折り返す。</summary>
        private void LayoutCards()
        {
            int width = Math.Max(200, _flow.ClientSize.Width - 36 - 18);
            foreach (Control control in _flow.Controls)
            {
                var card = control as CardPanel;
                if (card == null)
                {
                    continue;
                }
                card.Width = width;
                foreach (Control inner in card.Controls)
                {
                    var table = inner as TableLayoutPanel;
                    if (table == null)
                    {
                        continue;
                    }
                    foreach (Control cell in table.Controls)
                    {
                        var label = cell as Label;
                        if (label != null && (label.Tag as string) == "body")
                        {
                            label.MaximumSize = new Size(Math.Max(60, width - 32), 0);
                        }
                    }
                }
            }
        }
    }
}
