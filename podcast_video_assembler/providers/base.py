from abc import ABC, abstractmethod

# 导入模块三的数据模型
from podcast_video_assembler.models import VideoAssemblyConfig


class BaseVideoProvider(ABC):
    """
    所有视频组装 Provider 必须继承的抽象基类。
    """

    @abstractmethod
    def assemble_video(self, config: VideoAssemblyConfig) -> str:
        """
        根据传入的 VideoAssemblyConfig，生成一个完整的视频文件。

        参数:
            config (VideoAssemblyConfig): 包含稿件、音频、封面和输出路径的配置。

        返回:
            str: 最终生成的视频文件的绝对路径。
        """
        pass
