using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("Windows MCP")]
[assembly: AssemblyProduct("Windows MCP")]
[assembly: AssemblyDescription("Start the Windows MCP desktop application")]

internal static class DesktopLauncher
{
    [STAThread]
    private static int Main()
    {
        string folder = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(folder, "runtime", "pythonw.exe");
        string app = Path.Combine(folder, "desktop_app.py");

        if (!File.Exists(python) || !File.Exists(app))
        {
            ShowError("Extract the full Windows MCP Desktop ZIP to a folder, then open this file again.");
            return 1;
        }

        try
        {
            var start = new ProcessStartInfo(python, "-E -s \"" + app + "\"")
            {
                WorkingDirectory = folder,
                UseShellExecute = false,
                CreateNoWindow = true
            };
            using (Process.Start(start)) { }
            return 0;
        }
        catch (Win32Exception)
        {
            ShowError("Windows could not open the bundled Python. See README.md for supported systems.");
            return 1;
        }
    }

    private static void ShowError(string message)
    {
        MessageBox.Show(message, "Windows MCP", MessageBoxButtons.OK, MessageBoxIcon.Error);
    }
}
