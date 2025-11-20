from dataclasses import dataclass
from typing import Optional

# --- (导入 模块一 的数据模型) ---
# 我们需要它来读取稿件内容以生成字幕
from podcast_script_generator.models import PodcastScript

@dataclass
class VideoAssemblyConfig:
    """
    这是传递给视频组装模块 (模块三) 的标准配置对象。
    它包含了生成一个完整视频所需的所有信息。
    """

    # 1. 稿件 (来自模块一, 用于提取标题和生成 SRT)
    script: PodcastScript

    # 2. 音频文件路径 (来自模块二)
    audio_path: str

    # 3. 封面图片路径 (来自 UI 上传或自动生成)
    cover_image_path: str

    # 4. 输出路径 (我们将在这里生成视频)
    output_path: str

    # 5. 可选: 字体文件路径 (来自 UI)
    font_path: Optional[str] = None