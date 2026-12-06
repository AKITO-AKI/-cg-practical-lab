using System.Drawing;

namespace CgPracticalLab
{
    /// <summary>
    /// 見た目の共通設定（ダーク基調＋シアン〜ミント系アクセント）。
    /// CG 教材らしい落ち着いた配色で、3ホストのガイドで使う
    /// 「いまやること」「達成条件」「確認する」と同じ視覚言語
    /// （状態は色＋記号で示す）に揃える。
    /// </summary>
    public static class Theme
    {
        // ---- 配色 ----
        /// <summary>画面全体の背景（深いチャコール）。</summary>
        public static readonly Color Background = Color.FromArgb(23, 28, 34);
        /// <summary>カードの面。</summary>
        public static readonly Color Surface = Color.FromArgb(33, 41, 50);
        /// <summary>カード内の一段明るい面（チップ・入力欄など）。</summary>
        public static readonly Color SurfaceAlt = Color.FromArgb(42, 52, 64);
        /// <summary>カードや区切りの境界。</summary>
        public static readonly Color Border = Color.FromArgb(56, 68, 82);
        /// <summary>ヘッダーの面。</summary>
        public static readonly Color Header = Color.FromArgb(18, 22, 27);

        public static readonly Color Text = Color.FromArgb(233, 239, 245);
        public static readonly Color TextMuted = Color.FromArgb(163, 178, 192);

        /// <summary>アクセント（シアン〜ミント）。主ボタン・進行中の状態に使う。</summary>
        public static readonly Color Accent = Color.FromArgb(53, 191, 169);
        public static readonly Color AccentHover = Color.FromArgb(71, 205, 184);
        public static readonly Color AccentPressed = Color.FromArgb(42, 163, 144);
        /// <summary>アクセント面の上に置く文字色。</summary>
        public static readonly Color OnAccent = Color.FromArgb(6, 35, 31);

        public static readonly Color Ok = Color.FromArgb(82, 199, 141);
        public static readonly Color Warn = Color.FromArgb(224, 168, 62);
        public static readonly Color Error = Color.FromArgb(224, 108, 91);
        public static readonly Color Skip = Color.FromArgb(138, 153, 168);

        // ---- フォント（Yu Gothic UI で階層を作る） ----
        public static readonly Font TitleFont = new Font("Yu Gothic UI", 16F, FontStyle.Bold);
        public static readonly Font HeadingFont = new Font("Yu Gothic UI", 12F, FontStyle.Bold);
        public static readonly Font SubHeadingFont = new Font("Yu Gothic UI", 10.5F, FontStyle.Bold);
        public static readonly Font BaseFont = new Font("Yu Gothic UI", 9.5F);
        public static readonly Font SmallFont = new Font("Yu Gothic UI", 8.5F);
        public static readonly Font SmallBoldFont = new Font("Yu Gothic UI", 8.5F, FontStyle.Bold);
        public static readonly Font PercentFont = new Font("Yu Gothic UI", 20F, FontStyle.Bold);
        public static readonly Font LogFont = new Font("Yu Gothic UI", 9F);
    }
}
