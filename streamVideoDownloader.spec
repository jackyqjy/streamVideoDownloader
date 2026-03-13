# -*- mode: python ; coding: utf-8 -*-
import os

# 获取项目根目录和 bin 文件夹路径
if '__file__' in locals():
    project_path = os.path.dirname(os.path.abspath(__file__))
else:
    # 交互式环境：取当前工作目录（或手动指定路径）
    project_path = os.getcwd()  # 当前命令行的工作目录  
    print(f"项目路径：{project_path}")  
bin_path = os.path.join(project_path, 'bin')

# 校验 bin 文件夹和 exe 文件是否存在
required_exes = ['ffmpeg.exe', 'yt-dlp.exe']
for exe in required_exes:
    exe_full_path = os.path.join(bin_path, exe)
    if not os.path.exists(exe_full_path):
        raise Exception(f"缺少必要文件：{exe_full_path}，请检查 bin 文件夹")

# 1. 定义打包的基础配置
block_cipher = None

# a = Analysis：分析阶段，指定脚本、依赖、附加文件等核心配置
a = Analysis(
    # 必选：要打包的主脚本路径（相对/绝对路径）
    ['streamVideoDownloader.py'],
    # 可选：需要包含的额外 Python 模块（默认自动检测，无需手动加）
    pathex=[project_path],
    # 可选：需要排除的模块（避免打包冗余依赖）
    excludes=[],
    # 关键：需要打包的附加数据（解决 yt-dlp 依赖文件丢失问题）
    datas=[],
    # 可选：需要打包的二进制文件（比如 FFmpeg，可选）
    binaries=[
        # 核心：打包 bin 文件夹下的 exe 文件，目标路径为 bin（和代码中路径对应）
        (os.path.join(bin_path, 'ffmpeg.exe'), 'bin'),
        (os.path.join(bin_path, 'yt-dlp.exe'), 'bin'),
        #(r'./bin/ffmpeg.exe','.'),
        #(r'./bin/yt-dlp.exe','.')
    ],
    hiddenimports=[],
    # 可选：运行时钩子（无需修改）
    hookspath=[],
    # 可选：自定义钩子目录（无需修改）
    hooksconfig={},
    # 可选：运行时导入的模块（无需修改）
    runtime_hooks=[],
    # 可选：加密密钥（无需修改）
    cipher=block_cipher,
    # 可选：是否压缩 Python 字节码（默认 True）
    noarchive=False,
)

# pyz = PYZ：将所有 Python 模块打包为 PYZ 归档文件（无需修改）
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# exe = EXE：生成 EXE 文件的配置（核心）
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    # 必选：是否打包为单个 EXE 文件（True=单文件，False=目录模式）
    # 单文件启动稍慢，但分发方便；目录模式启动快，适合调试
    [],
    name='stream_video_downloader',  # EXE 文件名称
    debug=False,  # 是否开启调试模式（打包后建议 False）
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,  # 是否用 UPX 压缩 EXE（减小体积，需安装 UPX）
    upx_exclude=[],
    # 关键：是否显示控制台窗口（True=显示，False=无控制台）
    # 你的脚本需要输出下载日志，建议设为 True
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

# coll = COLLECT：如果不是单文件模式，收集所有文件到输出目录（无需修改）
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='stream_video_downloader',
)