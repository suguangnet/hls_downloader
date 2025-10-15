import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import requests
import os
import threading
from urllib.parse import urljoin, urlparse
import re
import time
import subprocess
from typing import Optional, List, Tuple

class HLSDownloader:
    def __init__(self, root):
        self.root = root
        self.root.title("HLS（.m3u8）流媒体下载器")
        self.root.geometry("700x500")
        self.root.resizable(True, True)
        self.merged_file_path: Optional[str] = None  # 保存合并文件的路径
        
        # 将窗口居中显示
        self.center_window()
        
        # 创建界面元素
        self.create_widgets()
        
        # 检查是否已存在合并文件
        self.check_existing_merged_file()
        
    def center_window(self):
        """将窗口居中显示"""
        self.root.update_idletasks()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry(f'{width}x{height}+{x}+{y}')
        
    def create_widgets(self):
        # 标题
        title_label = tk.Label(self.root, text="m3u8视频下载器", font=("Arial", 16, "bold"))
        title_label.pack(pady=10)
        
        # URL输入框
        url_frame = tk.Frame(self.root)
        url_frame.pack(fill=tk.X, padx=20, pady=5)
        
        tk.Label(url_frame, text="M3U8 URL:").pack(anchor=tk.W)
        
        self.url_entry = tk.Entry(url_frame, width=50)
        self.url_entry.pack(fill=tk.X, pady=5)
        self.url_entry.insert(0, 'https://url/index.m3u8')
        
        # 按钮框架
        button_frame = tk.Frame(self.root)
        button_frame.pack(fill=tk.X, padx=20, pady=10)
        
        # 下载按钮
        self.download_btn = tk.Button(button_frame, text="下载并合并视频", command=self.start_download)
        self.download_btn.pack(side=tk.LEFT, padx=5)
        
        # 转换为MP4按钮（初始禁用）
        self.convert_btn = tk.Button(button_frame, text="转换为MP4", command=self.convert_to_mp4, state=tk.DISABLED)
        self.convert_btn.pack(side=tk.LEFT, padx=5)
        
        # 选择保存路径按钮
        self.browse_btn = tk.Button(button_frame, text="选择保存位置", command=self.browse_folder)
        self.browse_btn.pack(side=tk.LEFT, padx=5)
        
        # 保存路径显示
        path_frame = tk.Frame(self.root)
        path_frame.pack(fill=tk.X, padx=20, pady=5)
        
        tk.Label(path_frame, text="保存位置:").pack(anchor=tk.W)
        
        self.path_entry = tk.Entry(path_frame, width=50)
        self.path_entry.pack(fill=tk.X, pady=5)
        self.path_entry.insert(0, os.getcwd())  # 默认为当前目录
        
        # 进度条
        self.progress = ttk.Progressbar(self.root, orient=tk.HORIZONTAL, length=500, mode='determinate')
        self.progress.pack(padx=20, pady=10)
        
        # 状态标签
        self.status_label = tk.Label(self.root, text="准备就绪", fg="blue")
        self.status_label.pack(pady=5)
        
        # 日志文本框
        log_frame = tk.Frame(self.root)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        tk.Label(log_frame, text="日志信息:").pack(anchor=tk.W)
        
        self.log_text = tk.Text(log_frame, height=10)
        scrollbar = tk.Scrollbar(log_frame, command=self.log_text.yview)
        self.log_text.config(yscrollcommand=scrollbar.set)
        
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
    def browse_folder(self):
        folder_selected = filedialog.askdirectory()
        if folder_selected:
            self.path_entry.delete(0, tk.END)
            self.path_entry.insert(0, folder_selected)
            # 检查选定目录中是否已存在合并文件
            self.check_existing_merged_file()
            
    def check_existing_merged_file(self):
        """检查选定目录中是否已存在合并文件"""
        save_path = self.path_entry.get().strip()
        if not save_path:
            save_path = os.getcwd()
            
        # 检查常见的合并文件路径
        possible_paths = [
            os.path.join(save_path, "merged_video.ts"),
            os.path.join(save_path, "hls_video", "merged_video.ts"),
            os.path.join(save_path, "index", "merged_video.ts")
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                # 验证文件是否有效
                if self.is_valid_ts_file(path):
                    self.merged_file_path = path
                    self.convert_btn.config(state=tk.NORMAL)
                    self.log_message(f"检测到已存在的有效合并文件: {path}")
                    return
                else:
                    self.log_message(f"检测到合并文件但文件无效: {path}")
                
        # 如果没有找到现有文件，保持按钮禁用状态
        # 但不重置已存在的merged_file_path（如果有的话）
        
    def is_valid_ts_file(self, file_path):
        """检查TS文件是否有效"""
        if not os.path.exists(file_path):
            return False
            
        try:
            # 检查文件大小
            if os.path.getsize(file_path) < 100:  # 至少100字节
                return False
                
            # 检查文件头是否包含TS标识符
            with open(file_path, 'rb') as f:
                header = f.read(1024)  # 读取前1024字节
                # 检查是否包含TS文件的特征
                # TS文件通常以0x47字节开始
                if header[0] == 0x47:
                    return True
                    
                # 如果第一字节不是0x47，检查前100字节内是否有0x47
                for i in range(min(100, len(header))):
                    if header[i] == 0x47:
                        # 检查是否是规律的TS包（每188字节一个包）
                        if i + 188 < len(header) and header[i + 188] == 0x47:
                            return True
                return False
        except Exception as e:
            self.log_message(f"验证文件时出错: {str(e)}")
            return False
        
    def log_message(self, message):
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)
        self.root.update()
        
    def update_progress(self, value):
        self.progress['value'] = value
        self.root.update()
        
    def update_status(self, message, color="black"):
        self.status_label.config(text=message, fg=color)
        self.root.update()
        
    def start_download(self):
        # 在新线程中开始下载，避免阻塞GUI
        download_thread = threading.Thread(target=self.download_and_merge)
        download_thread.daemon = True
        download_thread.start()
        
    def convert_to_mp4(self):
        """将.ts文件转换为.mp4格式"""
        # 如果没有设置merged_file_path，尝试从保存路径中查找
        if not self.merged_file_path or not os.path.exists(self.merged_file_path):
            self.check_existing_merged_file()
            
        if not self.merged_file_path or not os.path.exists(self.merged_file_path):
            messagebox.showerror("错误", "未找到合并的视频文件")
            return
            
        # 验证文件是否有效
        if not self.is_valid_ts_file(self.merged_file_path):
            messagebox.showerror("错误", "合并的视频文件无效，请重新下载")
            return
            
        # 在新线程中开始转换，避免阻塞GUI
        convert_thread = threading.Thread(target=self.convert_ts_to_mp4)
        convert_thread.daemon = True
        convert_thread.start()
        
    def convert_ts_to_mp4(self):
        """执行.ts到.mp4的转换"""
        try:
            self.update_status("正在转换为MP4...", "orange")
            self.log_message("开始转换.ts文件为.mp4格式...")
            
            # 检查FFmpeg是否可用（优先使用本地FFmpeg）
            ffmpeg_path = self.find_ffmpeg()
            if not ffmpeg_path:
                raise Exception("未找到FFmpeg，请确保已安装FFmpeg并将其添加到系统PATH环境变量中\n或者在程序目录下放置FFmpeg")
                
            # 检查合并文件是否存在
            if not self.merged_file_path or not os.path.exists(self.merged_file_path):
                raise Exception("未找到合并的视频文件，请确保已成功下载并合并HLS流")
            
            # 验证文件是否有效
            if not self.is_valid_ts_file(self.merged_file_path):
                # 如果文件无效，尝试重新下载
                self.log_message("检测到合并文件无效，尝试重新下载...")
                self.re_download_hls()
                return
            
            # 获取保存路径根目录（用户选择的目录）
            save_path = self.path_entry.get().strip()
            if not save_path:
                save_path = os.getcwd()
            
            # 生成.mp4文件路径（放在用户选择的根目录下）
            mp4_filename = "merged_video.mp4"
            mp4_file_path = os.path.join(save_path, mp4_filename)
            
            # 如果文件已存在，添加数字后缀
            counter = 1
            original_mp4_file_path = mp4_file_path
            while os.path.exists(mp4_file_path):
                name, ext = os.path.splitext(original_mp4_file_path)
                mp4_file_path = f"{name}_{counter}{ext}"
                counter += 1
            
            # 确保输出文件目录存在
            mp4_dir = os.path.dirname(mp4_file_path)
            if not os.path.exists(mp4_dir):
                os.makedirs(mp4_dir)
            
            # 为避免路径中的中文字符问题，创建临时工作目录
            temp_dir = os.path.join(os.getcwd(), "temp_ffmpeg")
            if not os.path.exists(temp_dir):
                os.makedirs(temp_dir)
            
            # 在临时目录中创建无中文的文件名
            temp_input = os.path.join(temp_dir, "input.ts")
            temp_output = os.path.join(temp_dir, "output.mp4")
            
            # 复制输入文件到临时目录（使用无中文名称）
            import shutil
            shutil.copy2(self.merged_file_path, temp_input)
            
            # 验证复制的文件是否有效
            if not self.is_valid_ts_file(temp_input):
                raise Exception("复制过程中文件损坏，请重新尝试")
            
            # 执行转换命令（保持原始分辨率和质量）
            cmd = [
                ffmpeg_path,
                "-i", temp_input,
                "-c", "copy",  # 直接复制流，不重新编码以保持原始质量
                "-f", "mp4",  # 输出格式
                temp_output
            ]
            
            self.log_message(f"执行转换命令: {' '.join(cmd)}")
            
            # 执行转换
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True,
                encoding='utf-8',
                errors='ignore'
            )
            
            # 等待转换完成
            stdout, stderr = process.communicate()
            
            # 记录FFmpeg输出用于调试
            if stdout:
                self.log_message(f"FFmpeg stdout: {stdout}")
            if stderr:
                self.log_message(f"FFmpeg stderr: {stderr}")
            
            # 检查转换是否成功
            if process.returncode != 0:
                raise Exception(f"FFmpeg转换失败，返回码: {process.returncode}")
            
            # 检查输出文件是否存在且有效
            if not os.path.exists(temp_output):
                raise Exception("转换完成但未找到输出文件")
                
            # 转换完成后，将输出文件移回目标位置
            shutil.move(temp_output, mp4_file_path)
            self.log_message(f"已将转换后的文件移至: {mp4_file_path}")
                
            self.update_status("转换完成!", "green")
            self.log_message(f"转换成功完成! MP4文件: {mp4_file_path}")
            
            # 清理临时文件和目录
            try:
                if os.path.exists(temp_input):
                    os.remove(temp_input)
                if os.path.exists(temp_output):
                    os.remove(temp_output)
                if os.path.exists(temp_dir) and not os.listdir(temp_dir):
                    os.rmdir(temp_dir)
            except Exception as e:
                self.log_message(f"清理临时文件时出错: {str(e)}")
            
            # 转换成功后删除原始.ts文件和整个index目录
            if os.path.exists(self.merged_file_path):
                # 删除.ts文件
                os.remove(self.merged_file_path)
                self.log_message("已删除原始.ts文件")
                
                # 删除index目录（包含所有下载的.ts片段）
                index_dir = os.path.dirname(self.merged_file_path)
                if os.path.exists(index_dir) and os.path.isdir(index_dir):
                    import shutil
                    try:
                        shutil.rmtree(index_dir)
                        self.log_message(f"已删除临时目录: {index_dir}")
                    except Exception as e:
                        self.log_message(f"删除临时目录失败: {str(e)}")
                
            messagebox.showinfo("成功", f"视频已成功转换为MP4格式:\n{mp4_file_path}")
            
            # 更新合并文件路径为MP4文件路径
            self.merged_file_path = mp4_file_path
            
        except Exception as e:
            error_msg = f"转换过程中出现错误: {str(e)}"
            self.log_message(error_msg)
            self.update_status("转换失败", "red")
            messagebox.showerror("转换失败", error_msg)
    
    def re_download_hls(self):
        """重新下载HLS流"""
        try:
            self.log_message("开始重新下载HLS流...")
            
            # 获取原始URL（如果有的话）
            url = self.url_entry.get().strip()
            if not url:
                # 尝试使用原始URL
                url = "https://t27.cdn2020.com/video/m3u8/2024/08/20/5a1f5c0c/index.m3u8"
                
            save_path = self.path_entry.get().strip()
            if not save_path:
                save_path = os.getcwd()
                
            # 重新下载
            self.url_entry.delete(0, tk.END)
            self.url_entry.insert(0, url)
            self.path_entry.delete(0, tk.END)
            self.path_entry.insert(0, save_path)
            
            # 在新线程中开始下载，避免阻塞GUI
            download_thread = threading.Thread(target=self.download_and_merge)
            download_thread.daemon = True
            download_thread.start()
            
        except Exception as e:
            error_msg = f"重新下载时出现错误: {str(e)}"
            self.log_message(error_msg)
            self.update_status("重新下载失败", "red")
            messagebox.showerror("重新下载失败", error_msg)
            
    def get_short_path(self, path):
        """获取Windows短路径名（8.3格式）以避免中文路径问题"""
        try:
            import ctypes
            from ctypes import wintypes
            
            # 定义Windows API函数
            kernel32 = ctypes.windll.kernel32
            kernel32.GetShortPathNameW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
            kernel32.GetShortPathNameW.restype = wintypes.DWORD
            
            # 获取短路径名所需的缓冲区大小
            buffer_size = kernel32.GetShortPathNameW(path, None, 0)
            if buffer_size == 0:
                return None
                
            # 创建缓冲区并获取短路径名
            buffer = ctypes.create_unicode_buffer(buffer_size)
            result = kernel32.GetShortPathNameW(path, buffer, buffer_size)
            if result == 0:
                return None
                
            short_path = buffer.value
            # 验证短路径是否存在
            if os.path.exists(short_path):
                return short_path
            return None
        except Exception:
            return None
        
    def find_ffmpeg(self):
        """尝试查找FFmpeg可执行文件"""
        # 常见的FFmpeg路径（包括本地目录）
        possible_paths = [
            "ffmpeg",
            "ffmpeg.exe",
            os.path.join(os.getcwd(), "ffmpeg.exe"),
            os.path.join(os.getcwd(), "ffmpeg", "bin", "ffmpeg.exe"),
            os.path.join(os.getcwd(), "ffmpeg", "ffmpeg.exe")
        ]
        
        for path in possible_paths:
            try:
                # 检查文件是否存在且可执行
                if os.path.exists(path):
                    # 如果是相对路径，转换为绝对路径
                    if not os.path.isabs(path):
                        path = os.path.abspath(path)
                    subprocess.run([path, "-version"], 
                                  stdout=subprocess.DEVNULL, 
                                  stderr=subprocess.DEVNULL)
                    return path
            except (FileNotFoundError, OSError):
                continue
                
        return None
        
    def download_and_merge(self):
        url = self.url_entry.get().strip()
        save_path = self.path_entry.get().strip()
        
        if not url:
            messagebox.showerror("错误", "请输入有效的M3U8 URL")
            return
            
        if not save_path:
            messagebox.showerror("错误", "请选择保存位置")
            return
            
        try:
            self.update_status("正在解析M3U8文件...", "orange")
            self.log_message(f"开始处理M3U8: {url}")
            
            # 下载并解析M3U8文件，获取片段URL和文件名
            ts_data = self.parse_m3u8_with_filenames(url)
            
            if not ts_data:
                raise Exception("未找到任何.ts片段")
                
            ts_urls, ts_filenames = ts_data
            self.log_message(f"找到 {len(ts_urls)} 个.ts片段")
            
            # 创建保存目录
            video_name = "hls_video"
            parsed_url = urlparse(url)
            if parsed_url.path:
                path_parts = parsed_url.path.split('/')
                if path_parts and path_parts[-1]:
                    video_name = os.path.splitext(path_parts[-1])[0]
                    
            hls_dir = os.path.join(save_path, video_name)
            os.makedirs(hls_dir, exist_ok=True)
            
            self.log_message(f"保存到目录: {hls_dir}")
            
            # 下载所有.ts片段
            self.merged_file_path = os.path.join(hls_dir, "merged_video.ts")
            
            # 如果合并文件已存在，先删除
            if os.path.exists(self.merged_file_path):
                os.remove(self.merged_file_path)
            
            total_segments = len(ts_urls)
            downloaded_segments = 0
            failed_segments = 0
            
            # 设置请求头和超时时间
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                'Accept': '*/*',
                'Accept-Encoding': 'gzip, deflate, br',
                'Connection': 'keep-alive'
            }
            
            # 禁用代理的会话
            session = requests.Session()
            session.trust_env = False  # 禁用环境变量中的代理设置
            
            # 先下载所有片段到单独的文件
            segment_files = []
            for i, (ts_url, ts_filename) in enumerate(zip(ts_urls, ts_filenames)):
                try:
                    # 使用M3U8中指定的文件名
                    segment_path = os.path.join(hls_dir, ts_filename)
                    
                    # 下载片段，带重试机制
                    ts_content = self.download_with_retry(session, ts_url, headers, max_retries=3)
                    
                    if ts_content is None:
                        self.log_message(f"警告: 无法下载片段 {i+1}/{total_segments}: {ts_url}")
                        failed_segments += 1
                        continue
                    
                    # 保存片段文件（使用M3U8中指定的文件名）
                    with open(segment_path, 'wb') as f:
                        f.write(ts_content)
                    
                    # 记录成功下载的片段文件路径
                    segment_files.append(segment_path)
                    
                    downloaded_segments += 1
                    progress = (downloaded_segments / total_segments) * 100
                    self.update_progress(progress)
                    self.update_status(f"已下载: {downloaded_segments}/{total_segments} 片段")
                    self.log_message(f"已下载片段 {i+1}/{total_segments}: {ts_filename}")
                    
                except Exception as e:
                    self.log_message(f"下载片段 {i+1} ({ts_url}) 时出错: {str(e)}")
                    failed_segments += 1
                    # 继续下载其他片段
            
            # 现在按正确的顺序合并所有片段
            self.update_status("正在合并视频片段...", "orange")
            self.log_message("开始合并所有.ts片段...")
            
            valid_segments = 0
            invalid_segments = 0
            
            with open(self.merged_file_path, 'wb') as merged_file:
                for i, segment_file in enumerate(segment_files):
                    try:
                        # 验证片段文件是否有效
                        if self.is_valid_ts_file(segment_file):
                            with open(segment_file, 'rb') as f:
                                # 读取片段内容并写入合并文件
                                while True:
                                    chunk = f.read(8192)  # 8KB chunks
                                    if not chunk:
                                        break
                                    merged_file.write(chunk)
                            valid_segments += 1
                            self.log_message(f"已合并片段 {i+1}/{len(segment_files)}: {os.path.basename(segment_file)}")
                        else:
                            # 如果文件无效，尝试重新下载
                            self.log_message(f"片段文件无效，尝试重新下载: {os.path.basename(segment_file)}")
                            invalid_segments += 1
                    except Exception as e:
                        self.log_message(f"合并片段 {os.path.basename(segment_file)} 时出错: {str(e)}")
                        invalid_segments += 1
            
            # 验证合并后的文件
            if os.path.exists(self.merged_file_path):
                file_size = os.path.getsize(self.merged_file_path)
                self.log_message(f"合并完成，文件大小: {file_size} 字节")
                
                # 检查文件头是否包含TS标识符
                with open(self.merged_file_path, 'rb') as f:
                    header = f.read(1)
                    if header and header[0] == 0x47:  # TS标识符
                        self.log_message("合并文件验证通过，包含TS标识符")
                    else:
                        self.log_message("警告: 合并文件可能不完整或损坏")
            
            self.update_progress(100)
            
            if valid_segments > 0:
                success_msg = f"HLS流下载并合并完成! 成功合并{valid_segments}个片段"
                if invalid_segments > 0:
                    success_msg += f"，{invalid_segments}个片段无效或损坏"
                self.update_status("下载并合并完成!", "green")
                self.log_message(success_msg)
                self.log_message(f"合并后的视频文件: {self.merged_file_path}")
                
                # 启用转换按钮
                self.convert_btn.config(state=tk.NORMAL)
                
                messagebox.showinfo("成功", f"HLS流已成功下载并合并到:\n{self.merged_file_path}")
            else:
                raise Exception("未能成功合并任何有效片段")
            
        except Exception as e:
            error_msg = f"下载过程中出现错误: {str(e)}"
            self.log_message(error_msg)
            self.update_status("下载失败", "red")
            messagebox.showerror("下载失败", error_msg)
            
    def download_with_retry(self, session, url, headers, max_retries=3):
        """带重试机制的下载函数"""
        # 检查是否为本地文件URL
        if url.startswith('file:///'):
            try:
                # 从file:// URL获取本地文件路径
                local_path = url[8:]  # 移除 'file:///' 前缀
                # 将正斜杠转换为反斜杠（Windows路径）
                local_path = local_path.replace('/', '\\')
                with open(local_path, 'rb') as f:
                    return f.read()
            except Exception as e:
                self.log_message(f"读取本地文件时出错: {str(e)}")
                return None
        else:
            # 网络文件下载
            for attempt in range(max_retries):
                try:
                    response = session.get(url, headers=headers, timeout=30)
                    response.raise_for_status()
                    return response.content
                except requests.exceptions.RequestException as e:
                    self.log_message(f"下载尝试 {attempt+1}/{max_retries} 失败: {str(e)}")
                    if attempt < max_retries - 1:
                        time.sleep(2 ** attempt)  # 指数退避
                    else:
                        return None
                except Exception as e:
                    self.log_message(f"下载过程中出现未知错误: {str(e)}")
                    return None
            return None
            
    def parse_m3u8_with_filenames(self, m3u8_url) -> Optional[Tuple[List[str], List[str]]]:
        """解析M3U8文件并返回.ts片段URL列表和对应的文件名"""
        try:
            # 检查是否为本地文件路径
            if os.path.exists(m3u8_url):
                with open(m3u8_url, 'r', encoding='utf-8') as f:
                    m3u8_content = f.read()
                base_url = os.path.dirname(os.path.abspath(m3u8_url)).replace('\\', '/') + '/'
                is_local = True
            else:
                # 设置请求头
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                    'Accept': '*/*',
                    'Accept-Encoding': 'gzip, deflate, br',
                    'Connection': 'keep-alive'
                }
                
                # 禁用代理的会话
                session = requests.Session()
                session.trust_env = False  # 禁用环境变量中的代理设置
                
                response = session.get(m3u8_url, headers=headers, timeout=30)
                response.raise_for_status()
                
                m3u8_content = response.text
                base_url = m3u8_url[:m3u8_url.rfind('/')+1]
                is_local = False
            
            # 解析M3U8文件
            ts_urls = []
            ts_filenames = []
            
            lines = m3u8_content.split('\n')
            for i, line in enumerate(lines):
                line = line.strip()
                # 检查是否为.ts片段行（不以#开头且包含.ts）
                if line and not line.startswith('#') and ('.ts' in line):
                    # 获取文件名
                    filename = os.path.basename(line)
                    
                    # 处理URL或本地路径
                    if is_local:
                        # 对于本地文件，构造文件URL
                        if not line.startswith('http'):
                            absolute_url = os.path.join(os.path.dirname(m3u8_url), line).replace('\\', '/')
                            # 转换为file:// URL
                            absolute_url = 'file:///' + absolute_url
                        else:
                            absolute_url = line
                    else:
                        # 对于网络URL，处理相对路径
                        if line.startswith('http'):
                            absolute_url = line
                        else:
                            # 处理相对路径
                            absolute_url = urljoin(base_url, line)
                    
                    ts_urls.append(absolute_url)
                    ts_filenames.append(filename)
            
            return (ts_urls, ts_filenames) if ts_urls else None
            
        except Exception as e:
            self.log_message(f"解析M3U8文件时出错: {str(e)}")
            return None

def main():
    root = tk.Tk()
    app = HLSDownloader(root)
    root.mainloop()

if __name__ == "__main__":
    main()