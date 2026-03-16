import subprocess
import sys,os,platform
import yt_dlp
import wx

def get_exe_path(exe_name):
    """
    获取打包后/开发环境下的 exe 文件路径
    :param exe_name: 要找的 exe 名称（如 ffmpeg.exe、yt-dlp.exe）
    :return: 完整的 exe 路径
    """
    # 1. 判断是否是打包后的 EXE 环境
    if getattr(sys, 'frozen', False):
        # 打包后，exe 会被解压到 sys._MEIPASS 临时目录的 bin 文件夹下
        base_path = sys._MEIPASS
        exe_path = os.path.join(base_path, 'bin', exe_name)
    else:
        # 开发环境，直接取脚本同目录下的 bin 文件夹
        base_path = os.path.dirname(os.path.abspath(__file__))
        exe_path = os.path.join(base_path, 'bin', exe_name)
    
    # 校验文件是否存在
    if not os.path.exists(exe_path):
        raise FileNotFoundError(f"未找到 {exe_name}，路径：{exe_path}")
    return exe_path

def run_yt_dlp_command(url, video_format="bestvideo[height<=1080]+bestaudio/best", output_format="mp4"):
    """
    执行 yt-dlp 命令下载 YouTube 视频
    :param url: YouTube 视频链接（必填）
    :param video_format: 视频/音频格式，默认 "bestvideo+bestaudio/best"
    :param output_format: 合并后的输出格式，默认 mp4
    :return: 执行结果（成功/失败信息）
    """
    # 1. 基础参数校验
    # if not url or not url.startswith(("https://www.youtube.com/", "https://youtu.be/")):
    #     return "错误：请输入有效的 YouTube 视频链接！"
    """
    调用打包后的 yt-dlp.exe + ffmpeg.exe 下载视频
    """
    # 获取两个 exe 的路径
    yt_dlp_exe = get_exe_path("yt-dlp.exe")
    ffmpeg_exe = get_exe_path("ffmpeg.exe")

    # 2. 构造 yt-dlp 命令（使用列表形式避免命令注入风险）
    cmd = [
        # "yt-dlp",
        yt_dlp_exe,
        "-f", video_format,          # 指定格式
        "--merge-output-format", output_format,  # 合并格式
        "--ffmpeg-location", ffmpeg_exe,
        url                          # 视频链接
    ]
    
    try:
        # 3. 执行命令并实时输出日志（兼容 Windows/Linux/Mac）
        print(f"开始执行命令：{' '.join(cmd)}")
        print("----------------------------------------")
        # stdout/stderr 实时输出，便于查看下载进度
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,  # 将 stderr 合并到 stdout
            text=True,                # 输出为字符串而非字节
            encoding="utf-8",
            errors="ignore"           # 忽略编码异常（避免特殊字符报错）
        )
        
        # 4. 执行结果判断
        if result.returncode == 0:
            print("----------------------------------------")
            return "命令执行成功！视频已下载完成。"
        else:
            print("----------------------------------------")
            return f"命令执行失败！错误信息：\n{result.stdout}"
    
    except FileNotFoundError:
        return "错误：未找到 yt-dlp 程序！请先安装 yt-dlp（命令：pip install yt-dlp）。"
    except KeyboardInterrupt:
        return "用户手动中断了命令执行。"
    except Exception as e:
        return f"执行过程中发生未知错误：{str(e)}"


import threading
from yt_dlp import YoutubeDL

# 自定义事件：用于子线程向主线程发送下载状态
EVT_DOWNLOAD_UPDATE = wx.NewEventType()
EVT_DOWNLOAD_COMPLETE = wx.NewEventType()
EVT_DOWNLOAD_ERROR = wx.NewEventType()

# 绑定事件处理器
EVT_DOWNLOAD_UPDATE_BINDER = wx.PyEventBinder(EVT_DOWNLOAD_UPDATE, 1)
EVT_DOWNLOAD_COMPLETE_BINDER = wx.PyEventBinder(EVT_DOWNLOAD_COMPLETE, 1)
EVT_DOWNLOAD_ERROR_BINDER = wx.PyEventBinder(EVT_DOWNLOAD_ERROR, 1)

############## UI ################
# 自定义事件类
class DownloadUpdateEvent(wx.PyCommandEvent):
    def __init__(self, event_type, data):
        super().__init__(event_type)
        self.data = data  # 存储进度/日志等数据

class DownloadThread(threading.Thread):
    """下载子线程：执行耗时的 yt-dlp 下载任务"""
    def __init__(self, parent, url, save_path, format_key):
        super().__init__(daemon=True)  # 守护线程：主程序退出时自动终止
        self.parent = parent  # 主线程窗口对象，用于发送事件
        self.url = url
        self.save_path = save_path
        self.format_key = format_key
        self.is_canceled = False  # 取消下载标记

    def cancel(self):
        """取消下载"""
        self.is_canceled = True

    def yt_dlp_hook(self, d):
        """yt-dlp 回调函数：获取下载进度"""
        if self.is_canceled:
            raise Exception("用户取消下载")
        # 发送进度更新事件到主线程
        if d['status'] == 'downloading':
            # 提取下载进度（百分比、速度、剩余时间）
            progress = d.get('_percent_str', '0%').replace('%', '').strip()
            speed = d.get('_speed_str', '0 B/s')
            eta = d.get('_eta_str', '未知')
            data = {
                'type': 'progress',
                'progress': progress,
                'speed': speed,
                'eta': eta
            }
            wx.CallAfter(self.send_update, data)  # 安全更新 UI
        elif d['status'] == 'finished':
            data = {'type': 'finished', 'msg': '下载完成，正在合并格式...'}
            wx.CallAfter(self.send_update, data)

    def send_update(self, data):
        """发送更新事件"""
        evt = DownloadUpdateEvent(EVT_DOWNLOAD_UPDATE, data)
        wx.PostEvent(self.parent, evt)

    def run(self):
        """线程执行入口：执行下载"""
        try:
            # 分辨率对应格式
            format_map = {
                "best": "bestvideo+bestaudio/best",
                "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
                "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]",
                "480p": "bestvideo[height<=480]+bestaudio/best[height<=480]",
                "360p": "bestvideo[height<=360]+bestaudio/best[height<=360]",
                "audio": "bestaudio"
            }
            selected_format = format_map[self.format_key]

            # yt-dlp 配置
            ydl_opts = {
                'format': selected_format,
                'merge_output_format': 'mp4',
                'outtmpl': os.path.join(self.save_path, '%(title)s.%(ext)s'),
                'progress_hooks': [self.yt_dlp_hook],  # 进度回调
                'quiet': False,
                'no_warnings': False,
                'ffmpeg_location': get_exe_path("ffmpeg.exe"),
            }
            # 执行下载
            with YoutubeDL(ydl_opts) as ydl:
                ydl.download([self.url])
            
            # 下载完成：发送完成事件
            if not self.is_canceled:
                evt = DownloadUpdateEvent(EVT_DOWNLOAD_COMPLETE, {'msg': '视频下载成功！'})
                wx.PostEvent(self.parent, evt)
        except Exception as e:
            # 下载失败：发送错误事件
            evt = DownloadUpdateEvent(EVT_DOWNLOAD_ERROR, {'error': str(e)})
            wx.PostEvent(self.parent, evt)

class DownloadFrame(wx.Frame):
    """主窗口：包含 UI 控件和事件处理"""
    def __init__(self, parent, title):
        super().__init__(parent, title=title, size=(650, 450))
        self.download_thread = None  # 保存下载线程对象
        self.init_ui()
        self.BindEvents()
        self.Centre()

    def init_ui(self):
        """初始化 UI"""
        panel = wx.Panel(self)
        vbox = wx.BoxSizer(wx.VERTICAL)

        # 1. URL 输入框
        hbox1 = wx.BoxSizer(wx.HORIZONTAL)
        lbl_url = wx.StaticText(panel, label="视频链接：")
        self.txt_url = wx.TextCtrl(panel, value="https://www.bilibili.com/video/BV1F2BTBUEph?t=0&p=8", size=(400, -1))
        hbox1.Add(lbl_url, flag=wx.ALIGN_CENTER | wx.RIGHT, border=10)
        hbox1.Add(self.txt_url, flag=wx.EXPAND)
        vbox.Add(hbox1, flag=wx.EXPAND | wx.ALL, border=10)

        # 2. 保存路径选择
        hbox2 = wx.BoxSizer(wx.HORIZONTAL)
        lbl_path = wx.StaticText(panel, label="保存路径：")
        self.txt_path = wx.TextCtrl(panel, value=os.getcwd(), size=(350, -1))
        btn_path = wx.Button(panel, label="选择", size=(60, -1))
        btn_path.Bind(wx.EVT_BUTTON, self.on_choose_path)
        hbox2.Add(lbl_path, flag=wx.ALIGN_CENTER | wx.RIGHT, border=10)
        hbox2.Add(self.txt_path, flag=wx.EXPAND)
        hbox2.Add(btn_path, flag=wx.LEFT, border=10)
        vbox.Add(hbox2, flag=wx.EXPAND | wx.ALL, border=10)

        # 分辨率选择
        vbox.Add(wx.StaticText(panel, label="选择分辨率"), 0, wx.ALL, 5)
        self.choice_res = wx.Choice(panel, choices=["自动最高", "1080P", "720P", "480P", "360P", "仅音频"])
        self.choice_res.SetSelection(0)
        vbox.Add(self.choice_res, 0, wx.EXPAND | wx.ALL, 5)

        # 3. 控制按钮
        hbox3 = wx.BoxSizer(wx.HORIZONTAL)
        self.btn_start = wx.Button(panel, label="开始下载", size=(100, -1))
        self.btn_cancel = wx.Button(panel, label="取消下载", size=(100, -1))
        self.btn_cancel.Disable()  # 初始禁用取消按钮
        hbox3.Add(self.btn_start, flag=wx.RIGHT, border=10)
        hbox3.Add(self.btn_cancel)
        vbox.Add(hbox3, flag=wx.ALIGN_CENTER | wx.ALL, border=10)

        # 4. 进度显示
        # hbox4 = wx.BoxSizer(wx.HORIZONTAL)
        # lbl_progress = wx.StaticText(panel, label="下载进度：")
        # self.gauge = wx.Gauge(panel, range=100, size=(400, -1))
        # hbox4.Add(lbl_progress, flag=wx.ALIGN_CENTER | wx.RIGHT, border=10)
        # hbox4.Add(self.gauge, flag=wx.EXPAND)
        # vbox.Add(hbox4, flag=wx.EXPAND | wx.ALL, border=10)

        # 5. 状态日志
        hbox5 = wx.BoxSizer(wx.HORIZONTAL)
        lbl_log = wx.StaticText(panel, label="状态：")
        self.txt_log = wx.TextCtrl(panel, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(650, 120))
        hbox5.Add(lbl_log, flag=wx.ALIGN_TOP | wx.RIGHT, border=10)
        hbox5.Add(self.txt_log, flag=wx.EXPAND)
        vbox.Add(hbox5, flag=wx.EXPAND | wx.ALL, border=10)

        panel.SetSizer(vbox)

    def BindEvents(self):
        """绑定事件"""
        # 按钮事件
        self.btn_start.Bind(wx.EVT_BUTTON, self.on_start_download)
        self.btn_cancel.Bind(wx.EVT_BUTTON, self.on_cancel_download)
        # 自定义下载事件
        self.Bind(EVT_DOWNLOAD_UPDATE_BINDER, self.on_download_update)
        self.Bind(EVT_DOWNLOAD_COMPLETE_BINDER, self.on_download_complete)
        self.Bind(EVT_DOWNLOAD_ERROR_BINDER, self.on_download_error)

    def on_choose_path(self, evt):
        """选择保存路径"""
        with wx.DirDialog(self, "选择保存目录", style=wx.DD_DEFAULT_STYLE) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.txt_path.SetValue(dlg.GetPath())

    def on_start_download(self, evt):
        """开始下载：启动子线程"""
        url = self.txt_url.GetValue().strip()
        save_path = self.txt_path.GetValue().strip()
        sel = self.choice_res.GetSelection()
        keys = ["best", "1080p", "720p", "480p", "360p", "audio"]
        key = keys[sel]

        # 校验参数
        if not url or not save_path:
            wx.MessageBox("链接或保存路径不能为空！", "错误", wx.OK | wx.ICON_ERROR)
            return

        # 禁用开始按钮，启用取消按钮
        self.btn_start.Disable()
        self.btn_cancel.Enable()
        # self.gauge.SetValue(0)
        self.txt_log.Clear()
        self.txt_log.AppendText("开始下载，分辨率：" + self.choice_res.GetString(sel) + "\n")

        # 启动下载线程
        self.download_thread = DownloadThread(self, url, save_path, key)
        self.download_thread.start()

    def on_cancel_download(self, evt):
        """取消下载"""
        if self.download_thread and self.download_thread.is_alive():
            self.download_thread.cancel()
            self.txt_log.AppendText("正在取消下载...\n")
            self.btn_cancel.Disable()

    def on_download_update(self, evt):
        """更新下载进度（主线程安全更新 UI）"""
        data = evt.data
        if data['type'] == 'progress':
            # print(f"data progress is {data['progress']}")
            # 更新进度条和日志
            progress = float(data['progress']) if data['progress'].replace('.', '').isdigit() else 0
            # self.gauge.SetValue(int(progress))
            self.txt_log.AppendText(f"进度：{data['progress']}% | 速度：{data['speed']} | 剩余：{data['eta']}\n")
        elif data['type'] == 'finished':
            self.txt_log.AppendText(f"{data['msg']}\n")

    def on_download_complete(self, evt):
        """下载完成"""
        self.txt_log.AppendText(f"{evt.data['msg']}\n")
        self.reset_ui()

    def on_download_error(self, evt):
        """下载失败"""
        error_msg = evt.data['error']
        self.txt_log.AppendText(f"下载失败：{error_msg}\n")
        wx.MessageBox(f"下载失败：{error_msg}", "错误", wx.OK | wx.ICON_ERROR)
        self.reset_ui()

    def reset_ui(self):
        """重置 UI 状态"""
        self.btn_start.Enable()
        self.btn_cancel.Disable()
        self.download_thread = None

class streamVideoDownloaderUI(wx.Frame):
    def __init__(self):
        super().__init__(None, title="网站视频下载", size=(400,400))
        self.vbox = wx.BoxSizer(wx.VERTICAL) 

        self.panel1=wx.Panel(self) 
        # self.panel2=wx.Panel(self)  
        # self.panel3=wx.Panel(self) 

        #创建搜索栏-panel1
        hbox = wx.BoxSizer()
        vbox = wx.BoxSizer(wx.VERTICAL)
        self.tc = wx.TextCtrl(self.panel1, style=wx.CENTER|wx.TE_RICH)
        self.tc.SetValue("请输入视频网址")
        btn = wx.Button(self.panel1, label="下载")
        btn.Bind(wx.EVT_BUTTON, self.on_download_clicked)
        hbox.Add(self.tc, proportion=8, flag=wx.ALIGN_LEFT|wx.ALL|wx.FIXED_MINSIZE, border=10)
        hbox.Add(btn, proportion=2, flag=wx.ALIGN_LEFT|wx.ALL|wx.FIXED_MINSIZE, border=10)
        vbox.Add(hbox)  
        self.panel1.SetSizer(vbox)  

        #添加所有垂直panel
        self.vbox.Add(self.panel1, 1, wx.EXPAND | wx.ALL, 0)
        
        self.SetSizer(self.vbox)
        self.Show()

    def on_download_clicked(self, event):
        target_url = self.tc.GetLineText(0)
        # 示例：下载你指定的 YouTube 视频
        # target_url = "https://www.bilibili.com/video/BV1F2BTBUEph?t=0&p=8"
        # 调用函数执行命令
        result = run_yt_dlp_command(url=target_url)
        # 输出结果
        print(result)

# 主程序入口
if __name__ == "__main__":
    # app = wx.App()
    # frame = streamVideoDownloaderUI()
    # app.MainLoop()   
    app = wx.App(False)
    frame = DownloadFrame(None, title="网络视频下载器")
    frame.Show()
    app.MainLoop()
    

