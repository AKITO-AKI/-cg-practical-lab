using System;
using System.Windows.Forms;

namespace CgPracticalLab
{
    internal static class Program
    {
        /// <summary>
        /// アプリの入口。
        /// `--ae-copy` 引数がある場合は、管理者に昇格した子プロセスとしての
        /// AE パネルコピー専用モード（画面は出さない）。
        /// それ以外は通常の GUI を起動する。
        /// </summary>
        [STAThread]
        private static int Main(string[] args)
        {
            foreach (var arg in args)
            {
                if (arg == "--ae-copy")
                {
                    return AeCopyMode.Run(args);
                }
            }

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new MainForm());
            return 0;
        }
    }
}
