import platform
from typing import Optional


class FfmpegEngine:
    """
    播客视频组装“引擎”。
    此类负责实际的 ffmpeg 命令执行。
    (目前为结构性占位，但已包含完整逻辑)
    """

    def __init__(self, ffmpeg_path: str = "ffmpeg"):
        """
        初始化 Ffmpeg 引擎。

        参数:
            ffmpeg_path (str): ffmpeg 可执行文件的路径 (默认为 "ffmpeg", 假设在系统 PATH 中)
        """
        self.ffmpeg_path = ffmpeg_path
        print(f"[FfmpegEngine]: FFMPEG 引擎已初始化 (使用: {self.ffmpeg_path})。")

    def _escape_path_for_ffmpeg_filter(self, path: str) -> str:
        """
        (辅助) 为 FFmpeg 的 -vf filtergraph 转义 Windows 路径。
        例如： C:\... 变为 C\:\\...
        """
        if platform.system() == "Windows":
            print(f"    [Debug] Escaping Windows path: {path}")
            # 1. 将所有 \ 替换为 / (ffmpeg 更喜欢 unix 风格的路径)
            path = path.replace("\\", "/")
            # 2. 在 filtergraph 中，: 需要被转义
            path = path.replace(":", "\\:")
            print(f"    [Debug] Escaped path: {path}")
            return path
        return path

    def assemble_video(self, audio_path: str, image_path: str, srt_path: str, output_path: str,
                       font_path: Optional[str] = None) -> str:
        """
        执行 FFMPEG 拼接和字幕烧录。

        返回:
            str: 最终生成的视频文件的路径。
        """
        print("[FfmpegEngine]: 正在执行 FFMPEG 命令...")

        # 1. 为 -vf (video filter) 中的字幕路径转义
        escaped_srt_path = self._escape_path_for_ffmpeg_filter(srt_path)

        # 2. 构建 subtitles filter 字符串
        subtitle_filter = f"subtitles='{escaped_srt_path}'"

        # 3. (新增) 如果提供了字体文件，将其添加到 filter 中
        if font_path:
            escaped_font_path = self._escape_path_for_ffmpeg_filter(font_path)
            # FFMPEG filter 语法来指定字体文件
            subtitle_filter += f":fontfile='{escaped_font_path}'"
            print(f"    [Info] 正在使用自定义字体: {font_path}")

        # 4. 构建命令
        # -loop 1: 循环封面
        # -i image: 输入1 (视频)
        # -i audio: 输入2 (音频)
        # -vf ...: 视频滤镜，烧录字幕 (已包含字体)
        # -c:v libx264: 视频 H.264 编码
        # -c:a aac: 音频 AAC 编码
        # -pix_fmt yuv420p: 保证最大兼容性
        # -shortest: 当最短的输入流（即音频）结束时，停止编码
        cmd = [
            self.ffmpeg_path,
            '-y',  # (覆盖输出文件)
            '-loop', '1',
            '-i', image_path,
            '-i', audio_path,
            '-vf', subtitle_filter,  # (使用我们构建的 filter)
            '-c:v', 'libx264',
            '-c:a', 'aac',
            '-b:a', '192k',
            '-pix_fmt', 'yuv420p',
            '-shortest',
            output_path
        ]

        print(f"    [Info] 运行命令: {' '.join(cmd)}")

        # ---
        # (注意: 如下方所述，此部分现在是占位的)
        # ---

        # (
        #   *** 占位符 ***
        #   当您准备好时，请取消注释下面的 try/except 块
        #   来真正执行 ffmpeg 命令。
        #   (请确保您已在系统 PATH 中安装了 ffmpeg)
        # )

        print("[FfmpegEngine]: (占位符) 模拟视频组装... (等待 3 秒)")
        import time
        time.sleep(3)
        # (我们需要创建一个假的视频文件，否则 UI 会失败)
        try:
            with open(output_path, "w") as f:
                f.write("dummy video file")
        except Exception:
            pass  # 即使失败也继续

        print(f"[FfmpegEngine]: (占位符) 视频组装完毕！已保存至: {output_path}")
        return output_path

        # --- (这是真实的代码，请在准备好后启用) ---
        # try:
        #     # 执行命令
        #     subprocess.run(cmd, check=True, capture_output=True, text=True)
        #     print(f"[FfmpegEngine]: 视频组装完毕！已保存至: {output_path}")
        #     return output_path
        # except subprocess.CalledProcessError as e:
        #     print(f"❌ [FfmpegEngine]: FFMPEG 失败！")
        #     print(f"    返回码: {e.returncode}")
        #     print(f"    stdout: {e.stdout}")
        #     print(f"    stderr: {e.stderr}")
        #     raise RuntimeError(f"FFMPEG 执行失败: {e.stderr}")
        # except FileNotFoundError:
        #     print("="*50)
        #     print("❌ 错误: 'ffmpeg' 命令未找到。")
        #     print("请确保 ffmpeg 已安装并添加到了您系统的 PATH 环境变量中。")
        #     print("="*50)
        #     raise
        # --- (真实代码结束) ---
