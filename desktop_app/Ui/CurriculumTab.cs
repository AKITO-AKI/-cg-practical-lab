using System;
using System.Drawing;
using System.Windows.Forms;
using CgPracticalLab.Core;

namespace CgPracticalLab
{
    /// <summary>
    /// カリキュラムタブ。
    /// 埋め込みのカリキュラムデータ（全99レッスン）を
    /// 領域 → レッスン → Module のツリーで表示し、検索できる。
    /// Module を選ぶと目標・判定方式・手順数・目安時間を表示する。
    /// 進捗も読み込んで、Module 名の横に状態を表示する
    /// （✓ Clear 済み／▶ 進行中。ガイドと同じ記号）。
    /// </summary>
    public sealed class CurriculumTab : UserControl
    {
        private readonly AppState _state;
        private TextBox _searchBox;
        private TreeView _tree;
        private Label _detailTitle;
        private Label _detailMeta;
        private Label _detailStatus;
        private TextBox _detailObjective;
        private ProgressStore _progress;

        public CurriculumTab(AppState state)
        {
            _state = state;
            Dock = DockStyle.Fill;
            BackColor = Theme.Background;

            var root = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 1,
                RowCount = 3,
                Padding = new Padding(18, 14, 18, 14),
                BackColor = Theme.Background,
            };
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
            Controls.Add(root);

            var title = UiFactory.Title("カリキュラム（全99レッスン）");
            title.Margin = new Padding(0, 0, 0, 10);
            root.Controls.Add(title, 0, 0);

            var searchPanel = new TableLayoutPanel
            {
                Dock = DockStyle.Top,
                ColumnCount = 2,
                RowCount = 1,
                AutoSize = true,
                BackColor = Theme.Background,
                Margin = new Padding(0, 0, 0, 12),
            };
            searchPanel.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 52));
            searchPanel.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            var searchLabel = UiFactory.Body("検索");
            searchLabel.Margin = new Padding(0, 6, 0, 0);
            searchPanel.Controls.Add(searchLabel, 0, 0);
            _searchBox = UiFactory.DarkTextBox();
            _searchBox.Dock = DockStyle.Fill;
            _searchBox.TextChanged += (sender, e) => RebuildTree();
            searchPanel.Controls.Add(_searchBox, 1, 0);
            root.Controls.Add(searchPanel, 0, 1);

            var split = new SplitContainer
            {
                Dock = DockStyle.Fill,
                Orientation = Orientation.Vertical,
                SplitterDistance = 440,
                BackColor = Theme.Background,
            };
            split.Panel1.BackColor = Theme.Background;
            split.Panel2.BackColor = Theme.Background;
            split.Panel1.Padding = new Padding(0, 0, 6, 0);
            split.Panel2.Padding = new Padding(6, 0, 0, 0);
            root.Controls.Add(split, 0, 2);

            // 左: ツリーカード
            var treeCard = new CardPanel
            {
                Dock = DockStyle.Fill,
                Padding = new Padding(12),
            };
            _tree = new TreeView
            {
                Dock = DockStyle.Fill,
                HideSelection = false,
                Font = Theme.BaseFont,
                BackColor = Theme.Surface,
                ForeColor = Theme.Text,
                BorderStyle = BorderStyle.None,
                LineColor = Theme.Border,
            };
            _tree.AfterSelect += OnNodeSelected;
            treeCard.Controls.Add(_tree);
            split.Panel1.Controls.Add(treeCard);

            // 右: 詳細カード
            var detailCard = new CardPanel
            {
                Dock = DockStyle.Fill,
                Padding = new Padding(16, 14, 16, 14),
            };
            var detailPanel = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 1,
                RowCount = 5,
                BackColor = Theme.Surface,
            };
            detailPanel.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            detailPanel.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            detailPanel.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            detailPanel.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            detailPanel.RowStyles.Add(new RowStyle(SizeType.Percent, 100));

            _detailTitle = new Label
            {
                AutoSize = true,
                Font = Theme.SubHeadingFont,
                ForeColor = Theme.Text,
                Margin = new Padding(0, 0, 0, 6),
            };
            detailPanel.Controls.Add(_detailTitle, 0, 0);

            _detailStatus = new Label
            {
                AutoSize = true,
                Font = Theme.SmallBoldFont,
                Padding = new Padding(8, 3, 8, 3),
                BackColor = Theme.SurfaceAlt,
                Margin = new Padding(0, 0, 0, 8),
            };
            detailPanel.Controls.Add(_detailStatus, 0, 1);

            _detailMeta = UiFactory.Muted("");
            _detailMeta.Margin = new Padding(0, 0, 0, 12);
            detailPanel.Controls.Add(_detailMeta, 0, 2);

            var objectiveHeading = UiFactory.CardHeading("この Module の目標");
            detailPanel.Controls.Add(objectiveHeading, 0, 3);

            _detailObjective = new TextBox
            {
                Dock = DockStyle.Fill,
                Multiline = true,
                ReadOnly = true,
                BorderStyle = BorderStyle.None,
                BackColor = Theme.Surface,
                ForeColor = Theme.Text,
                Font = Theme.BaseFont,
            };
            detailPanel.Controls.Add(_detailObjective, 0, 4);
            detailCard.Controls.Add(detailPanel);
            split.Panel2.Controls.Add(detailCard);

            detailCard.Resize += (sender, e) =>
            {
                _detailTitle.MaximumSize = new Size(Math.Max(60, detailCard.Width - 32), 0);
                _detailMeta.MaximumSize = new Size(Math.Max(60, detailCard.Width - 32), 0);
            };

            try
            {
                _progress = _state.LoadProgress();
            }
            catch (Exception)
            {
                _progress = new ProgressStore(_state.Curriculum);
            }
            RebuildTree();
            _detailTitle.Text = "左の一覧から Module を選んでください";
            _detailStatus.Text = "○ 未選択";
            _detailStatus.ForeColor = Theme.TextMuted;
            _detailMeta.Text = "検索でレッスン名や Module ID を絞り込めます。" + Environment.NewLine +
                               "✓ は Clear 済み、▶ は進行中の Module です。";
        }

        private void RebuildTree()
        {
            string query = (_searchBox.Text ?? "").Trim();
            _tree.BeginUpdate();
            _tree.Nodes.Clear();
            foreach (var domain in _state.Curriculum.Data.Domains)
            {
                var domainNode = new TreeNode(domain.Name + " 編（" + domain.Lessons.Count + " レッスン）");
                foreach (var lesson in domain.Lessons)
                {
                    var lessonNode = new TreeNode(lesson.Id + "　" + lesson.Title);
                    bool lessonMatches = query.Length == 0 || Contains(lesson.Title, query) ||
                                         Contains(lesson.Id, query);
                    foreach (var module in lesson.Modules)
                    {
                        bool moduleMatches = lessonMatches || query.Length == 0 ||
                                             Contains(module.Id, query) || Contains(module.Title, query) ||
                                             Contains(module.Objective, query);
                        if (!moduleMatches)
                        {
                            continue;
                        }
                        string status = _progress != null ? _progress.StatusOf(module.Id) : "NOT_STARTED";
                        string mark = status == "CLEARED" ? "✓ " : status == "IN_PROGRESS" ? "▶ " : "";
                        var moduleNode = new TreeNode(mark + module.Id + "　" + module.Title)
                        {
                            Tag = module,
                        };
                        if (status == "CLEARED")
                        {
                            moduleNode.ForeColor = Theme.Ok;
                        }
                        else if (status == "IN_PROGRESS")
                        {
                            moduleNode.ForeColor = Theme.Accent;
                        }
                        lessonNode.Nodes.Add(moduleNode);
                    }
                    if (lessonNode.Nodes.Count > 0)
                    {
                        domainNode.Nodes.Add(lessonNode);
                    }
                }
                if (domainNode.Nodes.Count > 0)
                {
                    _tree.Nodes.Add(domainNode);
                }
            }
            if (query.Length > 0)
            {
                _tree.ExpandAll();
            }
            else
            {
                foreach (TreeNode node in _tree.Nodes)
                {
                    node.Expand();
                }
            }
            _tree.EndUpdate();
        }

        private void OnNodeSelected(object sender, TreeViewEventArgs e)
        {
            var module = e.Node.Tag as ModuleData;
            if (module == null)
            {
                return;
            }
            _detailTitle.Text = module.Id + "　" + module.Title;
            string kindLabel = module.Kind == "ex" ? "補足演習"
                : module.Kind == "summary" ? "まとめ（Summary）" : "通常 Module";
            string status = _progress != null ? _progress.StatusOf(module.Id) : "NOT_STARTED";
            string statusLabel = status == "CLEARED" ? "✓ Clear 済み"
                : status == "IN_PROGRESS" ? "▶ 進行中" : "○ 未着手";
            _detailStatus.Text = statusLabel;
            _detailStatus.ForeColor = status == "CLEARED" ? Theme.Ok
                : status == "IN_PROGRESS" ? Theme.Accent : Theme.TextMuted;
            _detailMeta.Text =
                "種別: " + kindLabel + Environment.NewLine +
                "判定方式: " + string.Join(" / ", module.Judgment.ToArray()) + Environment.NewLine +
                "手順数: " + module.Steps + "　目安時間: " +
                (module.EstimatedMinutes.HasValue ? "約" + module.EstimatedMinutes.Value + "分" : "-");
            _detailObjective.Text = module.Objective ?? "";
        }

        private static bool Contains(string text, string query)
        {
            return !string.IsNullOrEmpty(text) &&
                   text.IndexOf(query, StringComparison.OrdinalIgnoreCase) >= 0;
        }
    }
}
