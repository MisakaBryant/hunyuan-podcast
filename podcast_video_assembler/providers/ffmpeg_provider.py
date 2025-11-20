import os
import tempfile

# 导入模块三的接口、模型和引擎
from podcast_video_assembler.providers.base import BaseVideoProvider
from podcast_video_assembler.models import VideoAssemblyConfig
from podcast_video_assembler.engine import FfmpegEngine

# 导入模块一的模型
from podcast_script_generator.models import PodcastScript


class FfmpegProvider(BaseVideoProvider):
    """
    Ffmpeg 的“适配器”。
    它实现了 BaseVideoProvider 接口，负责:
    1. 从 PodcastScript 生成临时的 SRT 字幕文件。
    2. 调用 FfmpegEngine 来拼接视频。
    """

    def __init__(self):
        """
        初始化时，创建 FfmpegEngine 的实例。
        """
        print("✅ [FfmpegProvider]: 正在初始化...")
        try:
            self.engine = FfmpegEngine()
            print("✅ [FfmpegProvider]: 初始化完毕 (内含 FfmpegEngine)。")
        except Exception as e:
            print(f"❌ [FfmpegProvider]: 初始化 FfmpegEngine 失败: {e}")
            raise

    def _format_time_for_srt(self, sec: float) -> str:
        """
        (辅助) 将秒数转换为 SRT 时间戳格式 (00:00:01,234)
        """
        h, rem = divmod(sec, 3600)
        m, s = divmod(rem, 60)
        ms = int((s - int(s)) * 1000)
        return f"{int(h):02}:{int(m):02}:{int(s):02},{ms:03}"

    def _generate_srt_file(self, script: PodcastScript) -> str:
        """
        (辅助) 根据 PodcastScript 动态生成一个临时的 SRT 文件。

        返回:
            str: 临时的 SRT 文件的路径。
        """
        srt_content = ""
        start_time = 0.0

        if not script.segments:
            print("[Warning] _generate_srt_file: 稿件中没有分段 (segments)，将生成空字幕。")

        for i, line in enumerate(script.segments):
            # (这是我们之前在 webui.py 中使用的相同逻辑)
            duration = max(3.0, min(len(line.text) / 10.0, 8.0))
            end_time = start_time + duration

            srt_content += f"{i + 1}\n"
            srt_content += f"{self._format_time_for_srt(start_time)} --> {self._format_time_for_srt(end_time)}\n"
            # (在 SRT 中包含角色和情绪)
            srt_content += f"({line.speaker} | {line.emotion})\n"
            srt_content += f"{line.text}\n\n"

            start_time = end_time + 0.5  # 句子间的停顿

        # 将 SRT 内容写入一个临时文件
        # (使用 'delete=False' 确保 ffmpeg 可以读取它)
        try:
            with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.srt', encoding='utf-8') as f:
                f.write(srt_content)
                print(f"[FfmpegProvider]: SRT 字幕已生成于: {f.name}")
                return f.name
        except Exception as e:
            print(f"❌ [FfmpegProvider]: 创建临时 SRT 文件失败: {e}")
            raise

    def assemble_video(self, config: VideoAssemblyConfig) -> str:
        """
        实现 BaseVideoProvider 接口。
        """
        print(f"🚀 [FfmpegProvider]: 开始组装视频 (标题: {config.script.title})...")
        srt_path = ""
        try:
            # 1. 生成 SRT 文件
            srt_path = self._generate_srt_file(config.script)

            # 2. 调用引擎执行拼接
            output_path = self.engine.assemble_video(
                audio_path=config.audio_path,
                image_path=config.cover_image_path,
                srt_path=srt_path,
                output_path=config.output_path,
                font_path=config.font_path
            )
            return output_path

        except Exception as e:
            print(f"❌ [FfmpegProvider]: 视频组装在 assemble_video 期间出错: {e}")
            raise
        finally:
            # 3. (关键) 清理临时的 SRT 文件
            if srt_path and os.path.exists(srt_path):
                try:
                    os.remove(srt_path)
                    print(f"[FfmpegProvider]: 已清理临时 SRT 文件: {srt_path}")
                except Exception as e:
                    print(f"[Warning] 清理 SRT 文件 {srt_path} 失败: {e}")
