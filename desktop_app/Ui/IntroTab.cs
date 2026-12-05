using System.Drawing;
using System.Windows.Forms;

namespace CgPracticalLab
{
    /// <summary>はじめにタブ。使い方の要点だけを静的に表示する。</summary>
    public sealed class IntroTab : UserControl
    {
        public IntroTab()
        {
            Dock = DockStyle.Fill;

            var text = new RichTextBox
            {
                Dock = DockStyle.Fill,
                ReadOnly = true,
                BorderStyle = BorderStyle.None,
                BackColor = SystemColors.Control,
                Font = Theme.BaseFont,
                Text =
@"CG PRACTICAL LAB へようこそ

CG PRACTICAL LAB は、Blender / Unity / After Effects を、実際のソフトを
触りながら学ぶ初心者向けの教材です。全99レッスン（Blender 33 +
Unity 37 + After Effects 29）で、各レッスンは「手順どおりに操作する →
ソフト側ができているか判定する」という流れで進みます。
ネット接続もアカウントも要りません。進み具合（進捗）は自分の PC の
中にだけ保存されます。

このアプリの使い方

1. まず「セットアップ」タブで「セットアップを実行」を押してください。
   入っているソフトを自動で見つけて、教材を使える状態にします。
   - Blender: アドオンを自動でインストールして有効化します
   - After Effects: パネル用ファイルを所定のフォルダへコピーします
     （管理者権限の確認画面が出たら「はい」を押してください）
   - Unity: 先に「プロジェクトを選ぶ」で教材を使いたいプロジェクトを
     選んでください。そのプロジェクトの Packages フォルダへ
     パッケージをコピーします

2. 学習はそれぞれのソフトの中で進めます。
   - Blender: 3D Viewport で N キー → サイドバーの「PRACTICAL LAB」タブ
   - Unity: メニュー「Window > PRACTICAL LAB」
   - After Effects: 「ウィンドウ」メニュー →「CG_Practical_Lab.jsx」
   最初は Blender の BL-00 から始めるのがおすすめです。

3. 「ダッシュボード」タブで、3つのソフトの進捗をまとめて確認できます。
   「カリキュラム」タブでは、全レッスンの内容を検索・閲覧できます。

進捗ファイルの場所

- Blender: Blender のユーザーフォルダ内 config\cg_practical_lab\progress.json
- Unity: プロジェクト内 Library\CgPracticalLab\progress.json
- After Effects: ドキュメントフォルダ内 CG_Practical_Lab\progress.json

困ったときは

- このアプリでうまくいかない場合は、リリースフォルダの installers に
  ある従来のセットアップ（windows_setup.bat）も同じことができます。
- 手動で入れる手順は、リリースフォルダの 00_はじめに.md と、
  製品本体の setup\SETUP.md にあります。
",
            };
            Controls.Add(text);
            Padding = new Padding(16);
        }
    }
}
