using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net.Sockets;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

namespace CharacterPipelineStudio
{
    static class Program
    {
        private const string AppName = "Avatar-Anything - 3D Character Pipeline Studio";
        private static readonly string PipelineRoot = Environment.GetEnvironmentVariable("AVATAR_ANYTHING_ROOT") ?? Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "..", ".."));
        private const string StudioUrl = "http://127.0.0.1:8765/";
        private const string McpUrl = "http://127.0.0.1:8765/mcp";
        private const string StudioHost = "127.0.0.1";
        private const int StudioPort = 8765;
        private const int ComfyGpu0Port = 8189;
        private const int ComfyGpu1Port = 8190;
        private const string MutexName = @"Local\CharacterPipelineStudio_Launcher_v1";
        private const string OpenWindowEventName = @"Local\CharacterPipelineStudio_OpenWindow_v1";

        [STAThread]
        static void Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            bool createdNew;
            using (var mutex = new Mutex(true, MutexName, out createdNew))
            {
                if (!createdNew)
                {
                    // Already running in system tray — signal it to open/focus the Studio window!
                    try
                    {
                        using (var ev = EventWaitHandle.OpenExisting(OpenWindowEventName))
                        {
                            ev.Set();
                        }
                    }
                    catch
                    {
                        LaunchAppWindow();
                    }
                    return;
                }

                bool startupMode = false;
                foreach (var a in args)
                {
                    if (string.Equals(a, "--startup", StringComparison.OrdinalIgnoreCase))
                        startupMode = true;
                }

                Application.Run(new TrayAppContext(startupMode));
            }
        }

        internal static bool IsPortOpen(string host, int port, int timeoutMs = 400)
        {
            try
            {
                using (var client = new TcpClient())
                {
                    var ar = client.BeginConnect(host, port, null, null);
                    bool ok = ar.AsyncWaitHandle.WaitOne(timeoutMs);
                    if (!ok) return false;
                    client.EndConnect(ar);
                    return true;
                }
            }
            catch
            {
                return false;
            }
        }

        internal static void EnsureAllServersStarted()
        {
            string logDir = Path.Combine(PipelineRoot, "logs");
            Directory.CreateDirectory(logDir);

            // 1. Pipeline Studio web server (:8765)
            if (!IsPortOpen(StudioHost, StudioPort))
            {
                string logFile = Path.Combine(logDir, "studio_server.log");
                StartHiddenCmd(
                    string.Format(
                        "set HF_HUB_DISABLE_XET=1 && \"{0}\\.venv\\Scripts\\python.exe\" \"{0}\\runner\\server.py\" --host 127.0.0.1 --port {1} >> \"{2}\" 2>&1",
                        PipelineRoot, StudioPort, logFile
                    ),
                    PipelineRoot
                );
            }

            // 2. ComfyUI GPU 0 (:8189)
            if (!IsPortOpen(StudioHost, ComfyGpu0Port))
            {
                string logFile = Path.Combine(PipelineRoot, "comfyui_api_gpu0.log");
                StartHiddenCmd(
                    string.Format("call \"{0}\\start_comfyui_api.bat\" {1} 0 >> \"{2}\" 2>&1", PipelineRoot, ComfyGpu0Port, logFile),
                    PipelineRoot
                );
            }

            // 3. ComfyUI GPU 1 (:8190)
            if (!IsPortOpen(StudioHost, ComfyGpu1Port))
            {
                string logFile = Path.Combine(PipelineRoot, "comfyui_api_gpu1.log");
                StartHiddenCmd(
                    string.Format("call \"{0}\\start_comfyui_gpu1.bat\" >> \"{1}\" 2>&1", PipelineRoot, logFile),
                    PipelineRoot
                );
            }
        }

        private static void StartHiddenCmd(string cmdLine, string workDir)
        {
            try
            {
                var psi = new ProcessStartInfo
                {
                    FileName = "cmd.exe",
                    Arguments = "/c " + cmdLine,
                    WorkingDirectory = workDir,
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    WindowStyle = ProcessWindowStyle.Hidden,
                };
                Process.Start(psi);
            }
            catch { }
        }

        internal static bool WaitForStudio(int maxWaitSeconds = 25)
        {
            var deadline = DateTime.UtcNow.AddSeconds(maxWaitSeconds);
            while (DateTime.UtcNow < deadline)
            {
                if (IsPortOpen(StudioHost, StudioPort, 500))
                    return true;
                Thread.Sleep(350);
            }
            return IsPortOpen(StudioHost, StudioPort, 500);
        }

        internal static void LaunchAppWindow()
        {
            string profileDir = Path.Combine(PipelineRoot, "desktop_app", "window_profile");
            Directory.CreateDirectory(profileDir);

            string[] browserCandidates = new[]
            {
                @"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                @"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                @"C:\Program Files\Google\Chrome\Application\chrome.exe",
                @"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            };

            foreach (var browser in browserCandidates)
            {
                if (File.Exists(browser))
                {
                    try
                    {
                        var psi = new ProcessStartInfo
                        {
                            FileName = browser,
                            Arguments = string.Format(
                                "--app={0} --user-data-dir=\"{1}\" --window-size=1520,960 --new-window",
                                StudioUrl, profileDir
                            ),
                            UseShellExecute = false,
                        };
                        Process.Start(psi);
                        return;
                    }
                    catch { }
                }
            }

            // Fallback: default browser
            try
            {
                Process.Start(new ProcessStartInfo { FileName = StudioUrl, UseShellExecute = true });
            }
            catch { }
        }

        internal static void StopManagedPorts()
        {
            try
            {
                string ps =
                    "foreach ($p in 8765,8189,8190) { " +
                    "$conns = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue; " +
                    "foreach ($pidVal in ($conns | Select-Object -ExpandProperty OwningProcess -Unique)) { " +
                    "if ($pidVal -gt 4) { Stop-Process -Id $pidVal -Force -ErrorAction SilentlyContinue } } }";
                var psi = new ProcessStartInfo
                {
                    FileName = "powershell.exe",
                    Arguments = "-NoProfile -WindowStyle Hidden -Command \"" + ps + "\"",
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    WindowStyle = ProcessWindowStyle.Hidden,
                };
                var proc = Process.Start(psi);
                if (proc != null) proc.WaitForExit(6000);
            }
            catch { }
        }

        private class TrayAppContext : ApplicationContext
        {
            private readonly NotifyIcon _tray;
            private readonly EventWaitHandle _openSignal;
            private readonly CancellationTokenSource _cts = new CancellationTokenSource();

            public TrayAppContext(bool startupMode)
            {
                Icon appIcon = Icon.ExtractAssociatedIcon(Application.ExecutablePath) ?? SystemIcons.Application;

                var menu = new ContextMenuStrip();
                var itemOpen = new ToolStripMenuItem("Otworz 3D Character Pipeline Studio");
                itemOpen.Font = new Font(itemOpen.Font, FontStyle.Bold);
                itemOpen.Click += (s, e) => OpenOrBootStudio();

                var itemRestartServers = new ToolStripMenuItem("Uruchom serwery (Studio + GPU0 + GPU1)");
                itemRestartServers.Click += (s, e) => Task.Run(() => EnsureAllServersStarted());

                var itemCopyMcp = new ToolStripMenuItem("Kopiuj adres MCP (http://127.0.0.1:8765/mcp)");
                itemCopyMcp.Click += (s, e) =>
                {
                    try
                    {
                        Clipboard.SetText(McpUrl);
                        _tray.ShowBalloonTip(2500, AppName, "Skopiowano adres MCP: " + McpUrl, ToolTipIcon.Info);
                    }
                    catch { }
                };

                var itemMcpGuide = new ToolStripMenuItem("Instrukcja MCP (dla dowolnego AI)");
                itemMcpGuide.Click += (s, e) =>
                {
                    string guide = Path.Combine(PipelineRoot, "mcp", "CONNECT_ANY_AI.md");
                    if (File.Exists(guide))
                        Process.Start(new ProcessStartInfo { FileName = guide, UseShellExecute = true });
                };

                var itemRuns = new ToolStripMenuItem("Otworz folder projektow (runs)");
                itemRuns.Click += (s, e) =>
                {
                    string runsDir = Path.Combine(PipelineRoot, "runs");
                    Directory.CreateDirectory(runsDir);
                    Process.Start(new ProcessStartInfo { FileName = runsDir, UseShellExecute = true });
                };

                var itemExit = new ToolStripMenuItem("Zakoncz serwery i zamknij");
                itemExit.Click += (s, e) => ShutdownAll();

                menu.Items.Add(itemOpen);
                menu.Items.Add(new ToolStripSeparator());
                menu.Items.Add(itemRestartServers);
                menu.Items.Add(itemCopyMcp);
                menu.Items.Add(itemMcpGuide);
                menu.Items.Add(itemRuns);
                menu.Items.Add(new ToolStripSeparator());
                menu.Items.Add(itemExit);

                _tray = new NotifyIcon
                {
                    Icon = appIcon,
                    Text = AppName + " (Dual-GPU + MCP)",
                    ContextMenuStrip = menu,
                    Visible = true,
                };
                _tray.DoubleClick += (s, e) => OpenOrBootStudio();

                _openSignal = new EventWaitHandle(false, EventResetMode.AutoReset, OpenWindowEventName);
                Task.Run(() => ListenForReopenSignals(_cts.Token));

                // Boot servers & open desktop window immediately (both manual launch and Windows startup!)
                Task.Run(() =>
                {
                    if (startupMode) Thread.Sleep(2000);
                    EnsureAllServersStarted();
                    if (WaitForStudio(30))
                    {
                        LaunchAppWindow();
                    }
                    else
                    {
                        _tray.ShowBalloonTip(
                            4000,
                            AppName,
                            "Serwer Studio uruchamia sie w tle. Kliknij ikone dwukrotnie za chwile.",
                            ToolTipIcon.Info
                        );
                    }
                });
            }

            private void OpenOrBootStudio()
            {
                Task.Run(() =>
                {
                    EnsureAllServersStarted();
                    if (WaitForStudio(20))
                        LaunchAppWindow();
                });
            }

            private void ListenForReopenSignals(CancellationToken token)
            {
                while (!token.IsCancellationRequested)
                {
                    if (_openSignal.WaitOne(500))
                    {
                        OpenOrBootStudio();
                    }
                }
            }

            private void ShutdownAll()
            {
                _cts.Cancel();
                _tray.Visible = false;
                _tray.Dispose();
                StopManagedPorts();
                ExitThread();
            }
        }
    }
}
