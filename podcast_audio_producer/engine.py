import os
import torch
import numpy as np
from typing import Dict, Any, Optional, Union, Tuple

try:
    from indextts.infer_v2 import IndexTTS2
except ImportError:
    print("❌ 错误: 'indextts' 模块未找到。请检查 PYTHONPATH。")
    raise


class IndexTTSEngine:
    """
    IndexTTS2 引擎 (原子能力层)。
    """

    def __init__(self, model_dir: str = "checkpoints", config_name: str = "config.yaml", device: str = "auto"):
        print("[IndexTTSEngine]: 正在初始化...")
        config_path = os.path.join(model_dir, config_name)

        if not os.path.exists(config_path):
            raise FileNotFoundError(f"未找到 IndexTTS 配置文件: {config_path}")

        try:
            # 1. 决定设备
            device_to_use = None
            if device != "auto" and torch.cuda.is_available():
                device_to_use = torch.device(device)
                print(f"[IndexTTSEngine]: 准备在 {device} 上加载...")

            # 2. 加载参数
            tts_params = {
                "cfg_path": config_path,
                "model_dir": model_dir,
                "use_fp16": True,
                # TODO: 50系显卡不支持use_cuda_kernel
                "use_cuda_kernel": True,
                "use_deepspeed": False
            }

            # 3. 在上下文管理器中加载
            if device_to_use:
                with torch.device(device_to_use):
                    self.tts = IndexTTS2(**tts_params)
            else:
                self.tts = IndexTTS2(**tts_params)

            print("[IndexTTSEngine]: 模型加载完毕。")

        except Exception as e:
            print(f"❌ [IndexTTSEngine]: 加载失败: {e}")
            raise

    def infer_segment(self,
                      text: str,
                      timbre_ref_path: str,
                      emotion_ref_path: Optional[str] = None,
                      emotion_vector: Optional[list] = None,
                      output_path: str = None) -> Tuple[int, np.ndarray]:
        """
        合成单个片段。

        参数:
            text: 待合成文本
            timbre_ref_path: 基准音色文件路径 (spk_audio_prompt)，决定说话人的声音特征。
            emotion_ref_path: 情感参考文件路径 (emo_audio_prompt)，决定说话的语气/韵律。
            emotion_vector: (可选) 情感向量，仅在无 emotion_ref_path 时使用。
            output_path: 输出 wav 路径。
        """
        # 准备参数
        kwargs = {
            "text": text,
            "spk_audio_prompt": timbre_ref_path, # 必须有，决定是谁在说话
            "output_path": output_path,
            "verbose": False,
            "emo_alpha": 1.0  # 默认强情绪
        }

        # 处理情感控制优先级
        # 1. 优先使用情感参考音频 (Style/Prosody)
        if emotion_ref_path and os.path.exists(emotion_ref_path):
            kwargs["emo_audio_prompt"] = emotion_ref_path
        # 2. 其次使用向量
        elif emotion_vector:
            kwargs["emo_vector"] = emotion_vector
        # 3. 如果都没有，模型通常会根据文本或 timbre_ref_path 进行推断 (Implicit Style)

        # 执行推理
        self.tts.infer(**kwargs)

        # 读取生成的文件返回，以符合接口约定
        import scipy.io.wavfile as wavfile
        if output_path and os.path.exists(output_path):
            sr, data = wavfile.read(output_path)
            return sr, data
        else:
            raise RuntimeError("推理完成但未找到输出文件。")