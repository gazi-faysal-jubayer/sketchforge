// Thin SolidWorks add-in for sketchforge: a "SketchForge" menu and a task pane that tails the MCP
// server log. The MCP server itself runs out of process (Python) and needs none of this; the add-in only
// makes the connection visible inside SolidWorks. C# 5 so the stock .NET Framework csc.exe can build it.
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Windows.Forms;
using Microsoft.Win32;
using SolidWorks.Interop.sldworks;
using SolidWorks.Interop.swconst;
using SolidWorks.Interop.swpublished;

namespace SketchForge
{
    [ComVisible(true)]
    [Guid("6A1E3B52-8C1D-4E1B-9C7A-3F5D2E8B4A61")]
    [ProgId("SketchForge.Addin")]
    public class ClaudeMcpAddin : ISwAddin
    {
        const int GroupId = 4711;
        const string Title = "SketchForge";
        SldWorks sw;
        int cookie;
        ICommandManager cmdMgr;
        TaskpaneView pane;
        LogPane logPane;

        static string LogPath
        {
            get
            {
                return Path.Combine(System.Environment.GetFolderPath(System.Environment.SpecialFolder.LocalApplicationData),
                                    "sketchforge", "server.log");
            }
        }

        public bool ConnectToSW(object thisSW, int cookieIn)
        {
            sw = (SldWorks)thisSW;
            cookie = cookieIn;
            sw.SetAddinCallbackInfo2(0, this, cookie);
            // Menu and task pane are optional extras: if one can't be created (e.g. an invisible SolidWorks
            // has no UI to host it), log why and still load, instead of SolidWorks silently dropping us.
            try
            {
                cmdMgr = sw.GetCommandManager(cookie);
                int err = 0;
                ICommandGroup g = cmdMgr.CreateCommandGroup2(GroupId, Title, "SketchForge server", "", -1, true, ref err);
                g.AddCommandItem2("Status", -1, "MCP server status", "Status", 0, "OnStatus", "", 0,
                                  (int)(swCommandItemType_e.swMenuItem));
                g.AddCommandItem2("Open log", -1, "Open the MCP server log", "Open log", 0, "OnOpenLog", "", 1,
                                  (int)(swCommandItemType_e.swMenuItem));
                g.AddCommandItem2("Copy Claude config", -1, "Copy the MCP client config to the clipboard",
                                  "Copy config", 0, "OnCopyConfig", "", 2, (int)(swCommandItemType_e.swMenuItem));
                g.HasMenu = true;
                g.HasToolbar = false;
                g.Activate();
            }
            catch (Exception e) { Note("menu: " + e.Message); }
            try
            {
                pane = sw.CreateTaskpaneView2("", Title);
                logPane = new LogPane(LogPath);
                if (pane != null) pane.DisplayWindowFromHandlex64(logPane.Handle.ToInt64());
            }
            catch (Exception e) { Note("task pane: " + e.Message); }
            Note("connected");
            return true;
        }

        static void Note(string msg)
        {
            try
            {
                string dir = Path.GetDirectoryName(LogPath);
                Directory.CreateDirectory(dir);
                File.AppendAllText(Path.Combine(dir, "addin.log"), DateTime.Now.ToString("s") + " " + msg + System.Environment.NewLine);
            }
            catch (IOException) { }
        }

        public bool DisconnectFromSW()
        {
            if (logPane != null) logPane.Dispose();
            if (pane != null) pane.DeleteView();
            if (cmdMgr != null) cmdMgr.RemoveCommandGroup(GroupId);
            Marshal.ReleaseComObject(sw);
            sw = null;
            GC.Collect();
            return true;
        }

        // Command callbacks: SolidWorks calls these by name.
        public void OnStatus()
        {
            string msg;
            if (File.Exists(LogPath))
            {
                FileInfo fi = new FileInfo(LogPath);
                msg = "MCP log: " + LogPath + "\nLast activity: " + fi.LastWriteTime + "\n\n" + Tail(LogPath, 8);
            }
            else
            {
                msg = "No MCP server activity yet.\nStart Claude with the solidworks MCP server configured; it attaches to this SolidWorks.";
            }
            sw.SendMsgToUser2(msg, (int)swMessageBoxIcon_e.swMbInformation, (int)swMessageBoxBtn_e.swMbOk);
        }

        public void OnOpenLog()
        {
            if (File.Exists(LogPath)) Process.Start("notepad.exe", "\"" + LogPath + "\"");
        }

        public void OnCopyConfig()
        {
            string exe = (string)Registry.GetValue(@"HKEY_CURRENT_USER\Software\SketchForge", "ServerExe", "") ?? "";
            if (exe == "") exe = @"C:\path\to\sketchforge\.venv\Scripts\sketchforge.exe";
            string json = "{ \"mcpServers\": { \"sketchforge\": { \"command\": \"" + exe.Replace("\\", "\\\\") +
                          "\", \"env\": { \"SKETCHFORGE_MODE\": \"attach\" } } } }";
            Clipboard.SetText(json);
            sw.SendMsgToUser2("Copied. Paste into claude_desktop_config.json (or use `claude mcp add`).",
                              (int)swMessageBoxIcon_e.swMbInformation, (int)swMessageBoxBtn_e.swMbOk);
        }

        internal static string Tail(string path, int lines)
        {
            try
            {
                using (FileStream fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
                {
                    long start = Math.Max(0, fs.Length - 8192);  // the end is all we show
                    fs.Seek(start, SeekOrigin.Begin);
                    string[] all = new StreamReader(fs, Encoding.UTF8).ReadToEnd().Split('\n');
                    int from = Math.Max(0, all.Length - lines - 1);
                    return string.Join("\n", all, from, all.Length - from).Trim();
                }
            }
            catch (IOException e) { return e.Message; }
        }

        [ComRegisterFunction]
        public static void Register(Type t)
        {
            string key = @"SOFTWARE\SolidWorks\AddIns\{" + t.GUID.ToString() + "}";
            using (RegistryKey k = Registry.LocalMachine.CreateSubKey(key))
            {
                k.SetValue(null, 1);
                k.SetValue("Title", Title);
                k.SetValue("Description", "Status and log of the SketchForge server (sketchforge)");
            }
            using (RegistryKey k = Registry.CurrentUser.CreateSubKey(@"Software\SolidWorks\AddInsStartup\{" + t.GUID + "}"))
                k.SetValue(null, 1);
        }

        [ComUnregisterFunction]
        public static void Unregister(Type t)
        {
            Registry.LocalMachine.DeleteSubKey(@"SOFTWARE\SolidWorks\AddIns\{" + t.GUID + "}", false);
            Registry.CurrentUser.DeleteSubKey(@"Software\SolidWorks\AddInsStartup\{" + t.GUID + "}", false);
        }
    }

    // Read-only log view in the SolidWorks task pane, refreshed every 2 s.
    public class LogPane : UserControl
    {
        readonly TextBox box = new TextBox();
        readonly Timer timer = new Timer();
        readonly string path;

        public LogPane(string logPath)
        {
            path = logPath;
            box.Multiline = true;
            box.ReadOnly = true;
            box.ScrollBars = ScrollBars.Vertical;
            box.Dock = DockStyle.Fill;
            box.Font = new Font(FontFamily.GenericMonospace, 8f);
            box.AccessibleName = "SketchForge server log";
            Controls.Add(box);
            timer.Interval = 2000;
            timer.Tick += delegate { Refresh2(); };
            timer.Start();
            Refresh2();
        }

        void Refresh2()
        {
            box.Text = File.Exists(path) ? ClaudeMcpAddin.Tail(path, 60) : "Waiting for the MCP server (no log yet).";
            box.SelectionStart = box.TextLength;
            box.ScrollToCaret();
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing) timer.Dispose();
            base.Dispose(disposing);
        }
    }
}
