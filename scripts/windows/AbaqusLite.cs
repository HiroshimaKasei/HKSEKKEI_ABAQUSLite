using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Windows.Forms;

[assembly: AssemblyTitle("Abaqus-Lite")]
[assembly: AssemblyDescription("Windows launcher for the local Abaqus QOL workbench")]
[assembly: AssemblyProduct("Abaqus-Lite")]

internal static class AbaqusLite
{
    [DllImport("shell32.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
    private static extern void SHChangeNotify(int change, uint flags, string path, IntPtr unused);

    [STAThread]
    private static int Main(string[] args)
    {
        string executable = Application.ExecutablePath;
        string root = Path.GetDirectoryName(executable);
        try
        {
            if (args.Length == 1 && args[0] == "--create-shortcut")
            {
                string desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
                dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell", true));
                string shortcut = Path.Combine(desktop, "Abaqus-Lite.lnk");
                dynamic link = shell.CreateShortcut(shortcut);
                link.TargetPath = executable;
                link.WorkingDirectory = root;
                link.IconLocation = executable + ",0";
                link.Description = "Open the local Abaqus-Lite workbench";
                link.Save();
                // Refresh the cached icon when an existing desktop shortcut is rebuilt.
                SHChangeNotify(0x2000, 0x0005, executable, IntPtr.Zero);
                SHChangeNotify(0x2000, 0x0005, shortcut, IntPtr.Zero);
                return 0;
            }

            // Only fixed switches are forwarded.
            bool update = true;
            bool window = true;
            bool openBrowser = true;
            foreach (string arg in args)
            {
                if (arg == "--no-update") update = false;
                else if (arg == "--browser") window = false;
                else if (arg == "--no-browser") window = openBrowser = false;
                else throw new ArgumentException("Unknown launcher option: " + arg);
            }
            if (window)
            {
                string python = Path.Combine(root, @".venv\Scripts\pythonw.exe");
                string desktop = Path.Combine(root, @"scripts\desktop.py");
                string install = Path.Combine(root, "install-abaqus-lite.cmd");
                if (!File.Exists(desktop))
                    throw new FileNotFoundException("Keep Abaqus-Lite.exe in the workbench folder.", desktop);
                if (!File.Exists(python))
                {
                    bool japanese = System.Globalization.CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "ja";
                    string question = japanese
                        ? "Abaqus-Lite \u306f\u307e\u3060\u30a4\u30f3\u30b9\u30c8\u30fc\u30eb\u3055\u308c\u3066\u3044\u307e\u305b\u3093\u3002\u4eca\u3059\u3050\u30a4\u30f3\u30b9\u30c8\u30fc\u30eb\u3057\u307e\u3059\u304b\uff1f"
                        : "Abaqus-Lite is not installed yet. Install it now?";
                    if (MessageBox.Show(question, "Abaqus-Lite", MessageBoxButtons.YesNo, MessageBoxIcon.Question) == DialogResult.Yes)
                        Process.Start(new ProcessStartInfo { FileName = install, WorkingDirectory = root, UseShellExecute = true });
                    return 0;
                }
                Process.Start(new ProcessStartInfo
                {
                    FileName = python,
                    Arguments = "\"" + desktop + "\"" + (update ? " --update" : ""),
                    WorkingDirectory = root,
                    UseShellExecute = false
                });
                return 0;
            }
            string command = Path.Combine(root, "start-abaqus-qol.cmd");
            if (!File.Exists(command))
                throw new FileNotFoundException("Keep Abaqus-Lite.exe in the workbench folder.", command);
            Process.Start(new ProcessStartInfo
            {
                FileName = command,
                Arguments = (update ? "--update " : "") + (openBrowser ? "" : "--no-browser"),
                WorkingDirectory = root,
                UseShellExecute = true,
                WindowStyle = ProcessWindowStyle.Minimized
            });
            return 0;
        }
        catch (Exception error)
        {
            MessageBox.Show(error.Message, "Abaqus-Lite", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
