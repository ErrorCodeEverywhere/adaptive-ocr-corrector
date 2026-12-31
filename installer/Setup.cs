// Adaptive OCR Corrector. Original launcher code is licensed under MITNC-1.0.
using System;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;

[assembly: AssemblyTitle("Adaptive OCR Corrector Setup")]
[assembly: AssemblyProduct("Adaptive OCR Corrector")]
[assembly: AssemblyCompany("ErrorCodeEverywhere")]
[assembly: AssemblyCopyright("Copyright (c) 2026 ErrorCodeEverywhere")]
[assembly: AssemblyVersion("1.1.0.0")]
[assembly: AssemblyInformationalVersion("1.1.0")]

namespace AdaptiveOCR {
    public static class Package {
        public const string Folder = "Adaptive-OCR-1.1.0";
        public static Stream Resource(string id) {
            var stream = typeof(Package).Assembly.GetManifestResourceStream(id);
            if (stream == null) throw new InvalidDataException("Missing setup component: " + id);
            return stream;
        }
        public static string Text(string id) {
            using (var r = new StreamReader(Resource(id), Encoding.UTF8)) return r.ReadToEnd();
        }
        public static string Unpack(string destination, int mode, string wheelFolder, Action<string> progress) {
            if (mode < 0 || mode > 2) throw new ArgumentException("Invalid image setup choice.");
            if (mode == 2 && !Directory.Exists(wheelFolder)) throw new DirectoryNotFoundException("Select the folder containing the three wheels.");
            string parent = Path.GetFullPath(destination);
            if (!Directory.Exists(parent)) throw new DirectoryNotFoundException("Choose an existing destination folder.");
            string target = Path.Combine(parent, Folder);
            if (target.Length > 110) throw new IOException("Please choose a shorter destination path.");
            if (Directory.Exists(target) || File.Exists(target)) throw new IOException("The application folder already exists. Choose a different destination. Your existing files have not been changed.");
            string temp = Path.Combine(parent, "AdaptiveOCR-stage-" + Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(temp);
            try {
                progress("Checking the embedded package...");
                using (var stream = Resource("application.zip"))
                using (var hash = SHA256.Create()) {
                    string actual = BitConverter.ToString(hash.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
                    if (actual != Text("application.sha256").Trim()) throw new InvalidDataException("Package verification failed.");
                    stream.Position = 0;
                    progress("Extracting the app and Python runtime...");
                    using (var zip = new ZipArchive(stream, ZipArchiveMode.Read)) {
                        foreach (var entry in zip.Entries) {
                            if (!entry.FullName.StartsWith(Folder+"/",StringComparison.Ordinal) || entry.FullName.Contains(":") || entry.FullName.Contains("\\"))
                                throw new InvalidDataException("Unexpected archive path.");
                            var dest = Path.GetFullPath(Path.Combine(temp, entry.FullName));
                            if (!dest.StartsWith(Path.Combine(temp, Folder)+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))
                                throw new InvalidDataException("Unexpected member.");
                            Directory.CreateDirectory(Path.GetDirectoryName(dest));
                            using (var from = entry.Open())
                            using (var to = new FileStream(dest, FileMode.CreateNew, FileAccess.Write)) from.CopyTo(to);
                        }
                    }
                }
                var app = Path.Combine(temp, Folder);
                if (mode != 0) {
                    progress(mode == 1 ? "Downloading and verifying image tools (65.44 MB)..." : "Checking local image files...");
                    var info = new ProcessStartInfo(Path.Combine(app, @"runtime\python.exe"));
                    info.WorkingDirectory = app;
                    info.CreateNoWindow = true;
                    info.UseShellExecute = false;
                    info.RedirectStandardError = true;
                    info.StandardErrorEncoding = Encoding.UTF8;
                    info.Arguments = "-I -B -X utf8 installer/image_components.py ";
                    if (mode == 1) info.Arguments += "--download";
                    else {
                        string location = Path.GetFullPath(wheelFolder);
                        if (location.Contains("\"")) throw new ArgumentException("Invalid local folder.");
                        info.Arguments += "--import-dir \"" + Path.Combine(location, ".") + "\"";
                    }
                    using (var child = Process.Start(info)) {
                        string msg = child.StandardError.ReadToEnd();
                        child.WaitForExit();
                        if (child.ExitCode != 0) throw new IOException(msg.Trim() + "\nInstall text only to get started offline.");
                    }
                }
                Directory.Move(app, target);
                return target;
            } finally {
                // This disposable staging directory was created by this invocation.
                if (Path.GetDirectoryName(temp) == Path.GetDirectoryName(target) && Path.GetFileName(temp).StartsWith("AdaptiveOCR-stage-",StringComparison.Ordinal)) {
                    try { Directory.Delete(temp, true); } catch (IOException) {} catch (UnauthorizedAccessException) {}
                }
            }
        }
    }

    public sealed class Setup : Form {
        readonly Color ink = Color.FromArgb(22,48,57), green=Color.FromArgb(0,103,95), muted=Color.FromArgb(65,87,98);
        private readonly bool zh;
        private readonly TextBox target = new TextBox();
        private readonly ComboBox mode = new ComboBox();
        private readonly CheckBox consent = new CheckBox();
        private readonly Button action = new Button(), cancel = new Button(), browse = new Button();
        private readonly Label status = new Label();
        private string installed;
        private bool busy;
        string L(string en, string cn) { return zh ? cn : en; }
        T Add<T>(T control, int x, int y, int w, int h, string text) where T : Control {
            control.SetBounds(x,y,w,h); control.Text=text; Controls.Add(control); return control;
        }
        Label Caption(int y, string label) {
            var l=Add(new Label(),28,y,622,24,label);
            l.Font = new Font(Font,FontStyle.Bold);return l;
        }
        void ShowTerms() {
            using(var dlg=new Form()) {
                dlg.Text=L("Licenses and distribution terms","许可与分发条款");
                dlg.StartPosition=FormStartPosition.CenterParent; dlg.ClientSize=new Size(740,525);
                var text=new TextBox {Multiline=true,ReadOnly=true,WordWrap=true,Dock=DockStyle.Fill,
                    ScrollBars=ScrollBars.Vertical,Font=new Font("Segoe UI",10f),BackColor=Color.White};
                text.Text=Package.Text("terms").Replace("\r\n","\n").Replace("\n","\r\n");
                text.Select(0,0);dlg.Controls.Add(text);dlg.ShowDialog(this);
            }
        }
        string Pick(string message,string path) {
            using (var picker=new FolderBrowserDialog()) {
                picker.Description=message;picker.SelectedPath=path;
                return picker.ShowDialog(this)==DialogResult.OK ? picker.SelectedPath : null;
            }
        }
        public Setup(bool chinese) {
            zh=chinese;
            Font=new Font(zh?"Microsoft YaHei UI":"Segoe UI",10f);
            AutoScaleMode=AutoScaleMode.None; Text=L("Adaptive OCR Corrector Setup","Adaptive OCR Corrector 安装");
            BackColor=Color.White;ForeColor=ink;FormBorderStyle=FormBorderStyle.FixedDialog;
            MaximizeBox=false;StartPosition=FormStartPosition.CenterScreen;ClientSize=new Size(680,532);
            var heading=Add(new Label(),28,21,620,43,"Adaptive OCR Corrector");
            heading.Font=new Font("Segoe UI",21f,FontStyle.Bold);
            var sub=Add(new Label(),30,69,630,25,L("1.1.0   /   Windows x64   /   Portable installation","1.1.0   /   Windows x64   /   便携安装"));
            sub.ForeColor=green;
            Add(new Panel(),28,108,624,1,"").BackColor=Color.FromArgb(211,224,226);
            Caption(126,L("Install in","安装位置"));
            Add(target,30,154,503,29,AppDomain.CurrentDomain.BaseDirectory);
            Add(browse,543,151,108,32,L("Browse...","浏览…")).Click+=(s,e)=>{
                var path=Pick(L("Choose a writable folder","选择可以写入的文件夹"),target.Text);
                if(path!=null)target.Text=path;};
            Add(new Label(),30,188,620,24,L("Creates a new folder named ","新建子目录 ")+Package.Folder).ForeColor=muted;
            Caption(223,L("Image support","图像功能"));
            mode.DropDownStyle=ComboBoxStyle.DropDownList; Add(mode,30,251,620,31,"");
            mode.Items.AddRange(new object[]{
                L("Text review only   ·   Offline, no downloads","仅文字校对   ·   离线，无需下载"),
                L("Text + image tools   ·   Download 65.44 MB from PyPI","文字和图像工具   ·   从 PyPI 下载 65.44 MB"),
                L("Text + image tools   ·   Import three local wheel files","文字和图像工具   ·   导入三个本地 wheel 文件")});
            mode.SelectedIndex=0;
            Add(new Label(),30,287,620,44,L("Includes Python. Image tools use NumPy, Pillow and OpenCV. Choose an OCR engine separately in the app. You can add image tools later.","已含 Python。图像工具使用 NumPy、Pillow 和 OpenCV，可稍后安装。请在应用内选择识别引擎。")).ForeColor=muted;
            var link=Add(new LinkLabel(),30,342,620,25,L("Read the licenses and Windows runtime conditions","阅读许可和 Windows 运行时分发条件"));
            link.LinkColor=green;link.LinkClicked+=(s,e)=>ShowTerms();
            Add(consent,30,370,624,38,L("I agree to the applicable terms, including the Microsoft Distributable Code conditions.","我同意适用的许可条款，包括 Microsoft 可分发代码的相关条件。"));
            Add(status,30,414,620,47,L("No administrator access or system Python installation required.","无需管理员权限，也不要求预装 Python。")).ForeColor=muted;
            Add(cancel,389,473,108,37,L("Cancel","取消")).Click+=(s,e)=>Close();CancelButton=cancel;
            Add(action,509,473,142,37,L("Install","安装"));action.BackColor=green;action.ForeColor=Color.White;
            action.FlatStyle=FlatStyle.Flat;action.FlatAppearance.BorderSize=0;action.EnabledChanged+=(s,e)=>action.BackColor=action.Enabled?green:Color.FromArgb(218,229,229);action.Enabled=false;
            consent.CheckedChanged+=(s,e)=>action.Enabled=consent.Checked&&!busy;
            action.Click+=Install;FormClosing+=(s,e)=>{if(busy)e.Cancel=true;};
        }
        async void Install(object sender,EventArgs e) {
            if (busy || !consent.Checked) return;
            if (installed!=null) { Process.Start(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows),"explorer.exe"),"\""+installed+"\"");Close();return; }
            string parent=target.Text.Trim();
            if (String.IsNullOrWhiteSpace(parent) || !Path.IsPathRooted(parent) || !Directory.Exists(parent)) {
                MessageBox.Show(this,L("Choose an existing folder.","请选择一个现有文件夹。"));return;
            }
            int which=mode.SelectedIndex;
            string input=which==2?Pick(L("Folder with NumPy, Pillow and OpenCV wheels","选择包含三个图像组件的目录"),parent):null;
            if(which==2&&input==null)return;
            busy=true;
            target.Enabled=browse.Enabled=consent.Enabled=mode.Enabled=action.Enabled=cancel.Enabled=false;
            try {
                Action<string> progress=(m)=>BeginInvoke(new Action(()=>status.Text=zh?(m.StartsWith("Checking the")?"正在校验安装包…":m.StartsWith("Extracting")?"正在解压程序和 Python 运行环境…":m.StartsWith("Downloading")?"正在下载并校验图像工具（65.44 MB）…":"正在校验离线文件…"):m));
                installed=await Task.Run(()=>Package.Unpack(parent,which,input,progress));
                status.Text=L("Installed. Open the folder and double-click Install.cmd to launch Adaptive OCR.","安装完成。打开文件夹后双击 Install.cmd 启动 Adaptive OCR。");
                action.Text=L("Open folder","打开文件夹");cancel.Text=L("Close","关闭");
            } catch(Exception error) {
                status.Text=L("Setup did not complete. You can retry or install text only.","安装未完成。可以重试，或选择仅文字校对。");
                MessageBox.Show(this,error.Message,Text,MessageBoxButtons.OK,MessageBoxIcon.Warning);
            } finally {
                busy=false;action.Enabled=cancel.Enabled=true;
                target.Enabled=browse.Enabled=consent.Enabled=mode.Enabled=installed==null;
            }
        }
        [STAThread] static void Main() {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new Setup(System.Globalization.CultureInfo.CurrentUICulture.TwoLetterISOLanguageName=="zh"));
        }
    }
}

