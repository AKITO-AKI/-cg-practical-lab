using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace CgPracticalLab
{
    /// <summary>セットアップ手順の状態（色＋記号で示す）。</summary>
    public enum StepState
    {
        NotRun,
        Running,
        Done,
        Skipped,
        Failed,
    }

    /// <summary>状態ごとの表示（記号・文言・色）の一元管理。</summary>
    public static class StepStateVisual
    {
        public static string Symbol(StepState state)
        {
            switch (state)
            {
                case StepState.Running: return "▶";
                case StepState.Done: return "✓";
                case StepState.Skipped: return "―";
                case StepState.Failed: return "✕";
                default: return "○";
            }
        }

        public static string Text(StepState state)
        {
            switch (state)
            {
                case StepState.Running: return "実行中";
                case StepState.Done: return "完了";
                case StepState.Skipped: return "スキップ";
                case StepState.Failed: return "失敗";
                default: return "未実行";
            }
        }

        public static Color ColorOf(StepState state)
        {
            switch (state)
            {
                case StepState.Running: return Theme.Accent;
                case StepState.Done: return Theme.Ok;
                case StepState.Skipped: return Theme.Warn;
                case StepState.Failed: return Theme.Error;
                default: return Theme.TextMuted;
            }
        }
    }

    /// <summary>
    /// 角丸のカード。Paint で面と境界を描く（WinForms の範囲のカスタム描画）。
    /// 背景は親の背景色で塗り、角の外側が透けて見えるようにする。
    /// </summary>
    public class CardPanel : Panel
    {
        public int Radius { get; set; }
        public Color FillColor { get; set; }
        public Color BorderColor { get; set; }

        public CardPanel()
        {
            Radius = 12;
            FillColor = Theme.Surface;
            BorderColor = Theme.Border;
            BackColor = Theme.Background;
            Padding = new Padding(14);
            SetStyle(ControlStyles.OptimizedDoubleBuffer |
                     ControlStyles.ResizeRedraw |
                     ControlStyles.AllPaintingInWmPaint, true);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            if (Width <= 2 || Height <= 2)
            {
                return;
            }
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            var rect = new Rectangle(0, 0, Width - 1, Height - 1);
            using (var path = RoundedRect(rect, Radius))
            using (var brush = new SolidBrush(FillColor))
            using (var pen = new Pen(BorderColor))
            {
                e.Graphics.FillPath(brush, path);
                e.Graphics.DrawPath(pen, path);
            }
        }

        public static GraphicsPath RoundedRect(Rectangle rect, int radius)
        {
            int d = radius * 2;
            var path = new GraphicsPath();
            path.AddArc(rect.X, rect.Y, d, d, 180, 90);
            path.AddArc(rect.Right - d, rect.Y, d, d, 270, 90);
            path.AddArc(rect.Right - d, rect.Bottom - d, d, d, 0, 90);
            path.AddArc(rect.X, rect.Bottom - d, d, d, 90, 90);
            path.CloseFigure();
            return path;
        }
    }

    /// <summary>進捗バー（標準 ProgressBar は色を変えられないため自前描画）。</summary>
    public sealed class MeterBar : Control
    {
        private int _value;

        public int Value
        {
            get { return _value; }
            set
            {
                _value = Math.Max(0, Math.Min(100, value));
                Invalidate();
            }
        }

        public MeterBar()
        {
            Height = 14;
            BackColor = Theme.Surface;
            SetStyle(ControlStyles.OptimizedDoubleBuffer |
                     ControlStyles.ResizeRedraw |
                     ControlStyles.AllPaintingInWmPaint, true);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            if (Width <= 2 || Height <= 2)
            {
                return;
            }
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            var track = new Rectangle(0, 0, Width - 1, Height - 1);
            using (var path = CardPanel.RoundedRect(track, Height / 2))
            using (var brush = new SolidBrush(Theme.SurfaceAlt))
            {
                e.Graphics.FillPath(brush, path);
            }
            int fillWidth = (int)Math.Round((Width - 1) * (_value / 100.0));
            if (fillWidth > Height)
            {
                var fill = new Rectangle(0, 0, fillWidth, Height - 1);
                using (var path = CardPanel.RoundedRect(fill, Height / 2))
                using (var brush = new LinearGradientBrush(
                    fill, Theme.Accent, Theme.AccentHover, LinearGradientMode.Horizontal))
                {
                    e.Graphics.FillPath(brush, path);
                }
            }
            else if (fillWidth > 0)
            {
                using (var brush = new SolidBrush(Theme.Accent))
                {
                    e.Graphics.FillEllipse(brush, 0, 0, Height - 1, Height - 1);
                }
            }
        }
    }

    /// <summary>ヘッダーのナビボタン。選択中は下線アクセント＋太字で示す。</summary>
    public sealed class NavButton : Button
    {
        private bool _selected;

        public bool Selected
        {
            get { return _selected; }
            set
            {
                _selected = value;
                Font = value ? Theme.SubHeadingFont : Theme.BaseFont;
                ForeColor = value ? Theme.Text : Theme.TextMuted;
                Invalidate();
            }
        }

        public NavButton()
        {
            FlatStyle = FlatStyle.Flat;
            FlatAppearance.BorderSize = 0;
            FlatAppearance.MouseOverBackColor = Theme.SurfaceAlt;
            FlatAppearance.MouseDownBackColor = Theme.Surface;
            BackColor = Theme.Header;
            ForeColor = Theme.TextMuted;
            Font = Theme.BaseFont;
            MinimumSize = new Size(0, 40);
            Padding = new Padding(14, 9, 14, 9);
            Cursor = Cursors.Hand;
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            if (_selected)
            {
                using (var brush = new SolidBrush(Theme.Accent))
                {
                    e.Graphics.FillRectangle(brush, 10, Height - 3, Width - 20, 3);
                }
            }
        }
    }

    /// <summary>
    /// セットアップの1ステップを表示するカード。
    /// 「STEP n」＋状態チップ＋ソフト名＋補足（検出結果／実行結果）。
    /// </summary>
    public sealed class StepCard : CardPanel
    {
        private readonly Label _chip;
        private readonly Label _detail;
        private StepState _state = StepState.NotRun;
        private string _detectionDetail = "";
        private string _resultDetail = "";

        public StepState State
        {
            get { return _state; }
        }

        public StepCard(string stepLabel, string title)
        {
            Padding = new Padding(14, 12, 14, 12);
            Margin = new Padding(0, 0, 8, 0);
            MinimumSize = new Size(180, 128);

            var table = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 2,
                RowCount = 3,
                BackColor = Theme.Surface,
            };
            table.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            table.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
            table.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            table.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            table.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
            Controls.Add(table);

            var step = new Label
            {
                Text = stepLabel,
                Font = Theme.SmallBoldFont,
                ForeColor = Theme.Accent,
                AutoSize = true,
                Margin = new Padding(0, 2, 0, 0),
            };
            table.Controls.Add(step, 0, 0);

            _chip = new Label
            {
                Font = Theme.SmallBoldFont,
                AutoSize = true,
                Padding = new Padding(8, 3, 8, 3),
                Margin = new Padding(6, 0, 0, 0),
            };
            table.Controls.Add(_chip, 1, 0);

            var titleLabel = new Label
            {
                Text = title,
                Font = Theme.SubHeadingFont,
                ForeColor = Theme.Text,
                AutoSize = true,
                Margin = new Padding(0, 4, 0, 4),
            };
            table.Controls.Add(titleLabel, 0, 1);
            table.SetColumnSpan(titleLabel, 2);

            _detail = new Label
            {
                Font = Theme.SmallFont,
                ForeColor = Theme.TextMuted,
                AutoSize = true,
                Margin = new Padding(0),
            };
            table.Controls.Add(_detail, 0, 2);
            table.SetColumnSpan(_detail, 2);

            ApplyState();
        }

        /// <summary>検出結果の補足（未実行のときに表示する）。</summary>
        public void SetDetectionDetail(string detail)
        {
            _detectionDetail = detail ?? "";
            RefreshDetail();
        }

        /// <summary>状態と実行結果の補足を設定する。</summary>
        public void SetState(StepState state, string resultDetail = null)
        {
            _state = state;
            if (resultDetail != null)
            {
                _resultDetail = resultDetail;
            }
            ApplyState();
        }

        private void ApplyState()
        {
            _chip.Text = StepStateVisual.Symbol(_state) + " " + StepStateVisual.Text(_state);
            _chip.ForeColor = StepStateVisual.ColorOf(_state);
            _chip.BackColor = Theme.SurfaceAlt;
            switch (_state)
            {
                case StepState.Running:
                    BorderColor = Theme.Accent;
                    break;
                case StepState.Done:
                    BorderColor = Theme.Ok;
                    break;
                case StepState.Failed:
                    BorderColor = Theme.Error;
                    break;
                case StepState.Skipped:
                    BorderColor = Theme.Warn;
                    break;
                default:
                    BorderColor = Theme.Border;
                    break;
            }
            RefreshDetail();
            Invalidate();
        }

        private void RefreshDetail()
        {
            string text = _state == StepState.NotRun ? _detectionDetail : _resultDetail;
            if (string.IsNullOrEmpty(text))
            {
                text = _detectionDetail;
            }
            _detail.Text = text;
        }

        protected override void OnResize(EventArgs e)
        {
            base.OnResize(e);
            // 補足テキストをカード幅で折り返す
            int width = Math.Max(60, Width - Padding.Left - Padding.Right);
            _detail.MaximumSize = new Size(width, 0);
        }
    }

    /// <summary>共通部品の生成（ラベル・ボタン・入力欄の見た目を揃える）。</summary>
    public static class UiFactory
    {
        public static Label Title(string text)
        {
            return new Label
            {
                Text = text,
                Font = Theme.TitleFont,
                ForeColor = Theme.Text,
                AutoSize = true,
            };
        }

        public static Label Heading(string text)
        {
            return new Label
            {
                Text = text,
                Font = Theme.HeadingFont,
                ForeColor = Theme.Text,
                AutoSize = true,
            };
        }

        public static Label SubHeading(string text)
        {
            return new Label
            {
                Text = text,
                Font = Theme.SubHeadingFont,
                ForeColor = Theme.Text,
                AutoSize = true,
            };
        }

        public static Label Body(string text)
        {
            return new Label
            {
                Text = text,
                Font = Theme.BaseFont,
                ForeColor = Theme.Text,
                AutoSize = true,
            };
        }

        public static Label Muted(string text)
        {
            return new Label
            {
                Text = text,
                Font = Theme.BaseFont,
                ForeColor = Theme.TextMuted,
                AutoSize = true,
            };
        }

        public static Label SmallMuted(string text)
        {
            return new Label
            {
                Text = text,
                Font = Theme.SmallFont,
                ForeColor = Theme.TextMuted,
                AutoSize = true,
            };
        }

        /// <summary>カード内の見出し（小さなアクセント文字＋見出し）。</summary>
        public static Label CardHeading(string text)
        {
            return new Label
            {
                Text = text,
                Font = Theme.SubHeadingFont,
                ForeColor = Theme.Text,
                AutoSize = true,
                Margin = new Padding(0, 0, 0, 8),
            };
        }

        public static Button PrimaryButton(string text)
        {
            var button = new Button
            {
                Text = text,
                BackColor = Theme.Accent,
                ForeColor = Theme.OnAccent,
                FlatStyle = FlatStyle.Flat,
                Font = new Font("Yu Gothic UI", 11F, FontStyle.Bold),
                Cursor = Cursors.Hand,
            };
            button.FlatAppearance.BorderSize = 0;
            button.FlatAppearance.MouseOverBackColor = Theme.AccentHover;
            button.FlatAppearance.MouseDownBackColor = Theme.AccentPressed;
            return button;
        }

        public static Button SecondaryButton(string text)
        {
            var button = new Button
            {
                Text = text,
                BackColor = Theme.SurfaceAlt,
                ForeColor = Theme.Text,
                FlatStyle = FlatStyle.Flat,
                Font = Theme.BaseFont,
                Cursor = Cursors.Hand,
                AutoSize = true,
                Padding = new Padding(10, 5, 10, 5),
            };
            button.FlatAppearance.BorderColor = Theme.Border;
            button.FlatAppearance.MouseOverBackColor = Theme.Border;
            button.FlatAppearance.MouseDownBackColor = Theme.Surface;
            return button;
        }

        public static TextBox DarkTextBox()
        {
            return new TextBox
            {
                BackColor = Theme.SurfaceAlt,
                ForeColor = Theme.Text,
                BorderStyle = BorderStyle.FixedSingle,
                Font = Theme.BaseFont,
            };
        }

        /// <summary>
        /// 折り返し表示用に、ラベルの最大幅を親の幅へ追随させる。
        /// 親の Resize で呼ぶ想定の補助（AutoSize ラベルの折り返し対策）。
        /// </summary>
        public static void WrapTo(Label label, Control parent, int horizontalPadding)
        {
            label.MaximumSize = new Size(
                Math.Max(60, parent.ClientSize.Width - horizontalPadding), 0);
        }
    }
}
