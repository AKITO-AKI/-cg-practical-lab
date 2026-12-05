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
/// 進捗も読み込んで、Module 名の横に状態を表示する。
/// </summary>
public sealed class CurriculumTab: UserControl
{
private readonly AppState _state;
private TextBox _searchBox;
private TreeView _tree;
private Label _detailTitle;
private Label _detailMeta;
private TextBox _detailObjective;
private ProgressStore _progress;

public CurriculumTab(AppState state)
{
_state = state;
Dock = DockStyle.Fill;

var root = new TableLayoutPanel
{
Dock = DockStyle.Fill,
ColumnCount = 1,
RowCount = 3,
Padding = new Padding(16),
};
root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
root.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
Controls.Add(root);

var title = new Label
{
Text = "カリキュラム（全99レッスン）",
Font = Theme.HeadingFont,
AutoSize = true,
Margin = new Padding(0, 0, 0, 6),
};
root.Controls.Add(title);

var searchPanel = new TableLayoutPanel
{
Dock = DockStyle.Top,
ColumnCount = 2,
RowCount = 1,
AutoSize = true,
Margin = new Padding(0, 0, 0, 8),
};
searchPanel.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 60));
searchPanel.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
searchPanel.Controls.Add(new Label
{
Text = "検索",
AutoSize = true,
Margin = new Padding(0, 6, 0, 0),
}, 0, 0);
_searchBox = new TextBox { Dock = DockStyle.Fill};
_searchBox.TextChanged += (sender, e) => RebuildTree();
searchPanel.Controls.Add(_searchBox, 1, 0);
root.Controls.Add(searchPanel);

var split = new SplitContainer
{
Dock = DockStyle.Fill,
Orientation = Orientation.Vertical,
SplitterDistance = 430,
};
root.Controls.Add(split);

_tree = new TreeView
{
Dock = DockStyle.Fill,
HideSelection = false,
Font = Theme.BaseFont,
};
_tree.AfterSelect += OnNodeSelected;
split.Panel1.Controls.Add(_tree);

var detailPanel = new TableLayoutPanel
{
Dock = DockStyle.Fill,
ColumnCount = 1,
RowCount = 3,
Padding = new Padding(10, 0, 0, 0),
};
detailPanel.RowStyles.Add(new RowStyle(SizeType.AutoSize));
detailPanel.RowStyles.Add(new RowStyle(SizeType.AutoSize));
detailPanel.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
_detailTitle = new Label
{
AutoSize = true,
Font = new Font("Yu Gothic UI", 10.5F, FontStyle.Bold),
};
detailPanel.Controls.Add(_detailTitle);
_detailMeta = new Label
{
AutoSize = true,
ForeColor = Theme.TextMuted,
Margin = new Padding(0, 4, 0, 8),
};
detailPanel.Controls.Add(_detailMeta);
_detailObjective = new TextBox
{
Dock = DockStyle.Fill,
Multiline = true,
ReadOnly = true,
BorderStyle = BorderStyle.None,
BackColor = SystemColors.Control,
Font = Theme.BaseFont,
};
detailPanel.Controls.Add(_detailObjective);
split.Panel2.Controls.Add(detailPanel);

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
}

private void RebuildTree()
{
string query = (_searchBox.Text?? "").Trim();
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
string status = _progress!= null? _progress.StatusOf(module.Id): "NOT_STARTED";
string mark = status == "CLEARED"? "✓ ": status == "IN_PROGRESS"? "▶ ": "";
var moduleNode = new TreeNode(mark + module.Id + "　" + module.Title)
{
Tag = module,
};
if (status == "CLEARED")
{
moduleNode.ForeColor = Theme.OkGreen;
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
string kindLabel = module.Kind == "ex"? "補足演習"
: module.Kind == "summary"? "まとめ（Summary）": "通常 Module";
string status = _progress!= null? _progress.StatusOf(module.Id): "NOT_STARTED";
string statusLabel = status == "CLEARED"? "Clear 済み"
: status == "IN_PROGRESS"? "進行中": "未着手";
_detailMeta.Text =
"種別: " + kindLabel + "　状態: " + statusLabel + Environment.NewLine +
"判定方式: " + string.Join(" / ", module.Judgment.ToArray()) + Environment.NewLine +
"手順数: " + module.Steps + "　目安時間: " + (module.EstimatedMinutes.HasValue ? "約" + module.EstimatedMinutes.Value + "分" : "-");
_detailObjective.Text = "" + Environment.NewLine + (module.Objective?? "");
}

private static bool Contains(string text, string query)
{
return!string.IsNullOrEmpty(text) &&
text.IndexOf(query, StringComparison.OrdinalIgnoreCase) >= 0;
}
}
}
