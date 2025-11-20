import os
import math
import multiprocessing
from typing import List, Optional, Tuple, Dict, Any
from concurrent.futures import ProcessPoolExecutor

try:
    from pydub import AudioSegment
    from pydub.effects import normalize
except ImportError:
    raise ImportError("需要 pydub。请运行 pip install pydub")

from podcast_audio_producer.providers.base import BaseTTSProvider
from podcast_audio_producer.models import TTSConfig
from podcast_audio_producer.engine import IndexTTSEngine
from personas.models import PersonaCard


# ===============================================================
#  独立的工作函数 (必须定义在类外部，以便多进程序列化)
# ===============================================================
def _gpu_worker_task(
        gpu_id: str,
        model_dir: str,
        tasks: List[Dict[str, Any]],
        output_dir: str
) -> List[Tuple[int, str]]:
    """
    子进程运行的函数：
    1. 在指定 GPU 初始化引擎
    2. 批量处理分配给它的任务
    3. 返回 (index, file_path) 列表
    """
    print(f"⚙️ [Worker {gpu_id}]: 正在初始化引擎 (PID: {os.getpid()})...")

    try:
        # 在子进程内部初始化引擎，独占该 GPU
        engine = IndexTTSEngine(model_dir=model_dir, device=gpu_id)
        results = []

        total = len(tasks)
        print(f"⚙️ [Worker {gpu_id}]: 引擎就绪，准备处理 {total} 个片段。")

        for idx, task in enumerate(tasks):
            segment_index = task["index"]
            text = task["text"]
            timbre_path = task["timbre_path"]
            emotion_path = task["emotion_path"]

            # 生成文件名
            filename = f"seg_{segment_index:03d}.wav"
            filepath = os.path.join(output_dir, filename)

            # 打印进度 (可选)
            if idx % 5 == 0:
                print(f"   [Worker {gpu_id}]: 正在生成 {idx + 1}/{total} -> {text[:10]}...")

            try:
                engine.infer_segment(
                    text=text,
                    timbre_ref_path=timbre_path,
                    emotion_ref_path=emotion_path,
                    output_path=filepath
                )

                # 如果生成成功，记录结果
                if os.path.exists(filepath):
                    results.append((segment_index, filepath))
                else:
                    print(f"   ❌ [Worker {gpu_id}]: 文件未生成 {filepath}")

            except Exception as e:
                print(f"   ❌ [Worker {gpu_id}]: 片段 {segment_index} 失败: {e}")

        print(f"✅ [Worker {gpu_id}]: 任务完成。")
        return results

    except Exception as e:
        print(f"❌ [Worker {gpu_id}]: 进程崩溃: {e}")
        import traceback
        traceback.print_exc()
        return []


# ===============================================================
#  主 Provider 类
# ===============================================================
class IndexTTSProvider(BaseTTSProvider):
    """
    支持多 GPU 并行的 IndexTTS 适配器
    """

    def __init__(self, model_dir: str = "checkpoints", device: str = "auto"):
        """
        device 参数现在可以接受:
        1. "auto" / "cuda" / "cpu": 单卡模式
        2. "cuda:0,cuda:1": 双卡并行模式 (逗号分隔字符串)
        """
        print("✅ [IndexTTSProvider]: 正在初始化...")

        self.model_dir = model_dir
        self.assets_dir = "assets/music"
        self.intro_path = os.path.join(self.assets_dir, "intro.mp3")
        self.outro_path = os.path.join(self.assets_dir, "outro.mp3")

        # 解析设备列表
        if "," in device:
            self.devices = [d.strip() for d in device.split(",")]
            self.multi_gpu_mode = True
            print(f"🚀 [IndexTTSProvider]: 检测到多 GPU 配置: {self.devices}")
            # 注意：多 GPU 模式下，主进程不再初始化 self.engine，节省显存
            self.engine = None
        else:
            self.devices = [device]
            self.multi_gpu_mode = False
            # 单卡模式：保持原有逻辑，在主进程初始化，避免每次生成都重新加载
            print(f"🔵 [IndexTTSProvider]: 单设备模式 ({device})")
            self.engine = IndexTTSEngine(model_dir=model_dir, device=device)

        print("✅ [IndexTTSProvider]: 初始化完毕。")

    def _get_audio_paths_for_persona(self, persona: PersonaCard, emotion: str) -> Tuple[Optional[str], Optional[str]]:
        """(保持不变) 获取音色和情感路径"""
        timbre_path = persona.voice_base
        if emotion in persona.emotion_presets:
            emotion_path = persona.emotion_presets[emotion]
        else:
            emotion_path = timbre_path
        return timbre_path, emotion_path

    def _match_target_amplitude(self, sound: AudioSegment, target_dBFS: float = -20.0) -> AudioSegment:
        """(保持不变) 响度匹配"""
        change_in_dBFS = target_dBFS - sound.dBFS
        return sound.apply_gain(change_in_dBFS)

    def generate_audio(self, config: TTSConfig) -> str:
        print(f"🚀 [IndexTTSProvider]: 开始合成播客: {config.script.title}")

        # 准备输出目录
        temp_dir = os.path.join(os.path.dirname(config.output_path), "segments")
        os.makedirs(temp_dir, exist_ok=True)

        # ---------------------------------------------------------
        # 1. 预处理任务清单 (Pre-calculation)
        # ---------------------------------------------------------
        # 我们需要在主线程把所有的路径解析好，打包成纯数据传给子进程
        persona_map = {p.name: p for p in config.script.personas}
        all_tasks = []

        for i, segment in enumerate(config.script.segments):
            # 解析路径逻辑与原来一致
            timbre_path = None
            emotion_path = None

            # 第一轮寻找，直接匹配
            if segment.speaker in persona_map:
                persona = persona_map[segment.speaker]
                timbre_path, emotion_path = self._get_audio_paths_for_persona(persona, segment.emotion)

            # 第二轮寻找，可能出现角色真名，昵称等
            if not timbre_path:
                for persona in config.script.personas:
                    if segment.speaker == persona.real_name or segment.speaker in persona.nicknames:
                        timbre_path, emotion_path = self._get_audio_paths_for_persona(persona, segment.emotion)
                        break

            # 兜底
            if not timbre_path and config.timbre_prompt_path:
                timbre_path = config.timbre_prompt_path
                emotion_path = config.timbre_prompt_path

            if timbre_path:
                task = {
                    "index": i,
                    "text": segment.text,
                    "timbre_path": os.path.abspath(timbre_path),
                    "emotion_path": os.path.abspath(emotion_path) if emotion_path else os.path.abspath(timbre_path)
                }
                all_tasks.append(task)
            else:
                print(f"⚠️ 跳过无法找到音色的片段 {i}: {segment.text[:10]}...")

        # ---------------------------------------------------------
        # 2. 执行推理 (单卡 vs 多卡)
        # ---------------------------------------------------------
        generated_files = {}  # 格式: {index: filepath}

        if self.multi_gpu_mode and len(all_tasks) > 0:
            num_gpus = len(self.devices)
            print(f"🔥 [Parallel]: 正在将 {len(all_tasks)} 个任务分配给 {num_gpus} 个 GPU...")

            # 将任务均分
            chunk_size = math.ceil(len(all_tasks) / num_gpus)
            task_chunks = [all_tasks[i:i + chunk_size] for i in range(0, len(all_tasks), chunk_size)]

            # 启动进程池
            with ProcessPoolExecutor(max_workers=num_gpus) as executor:
                futures = []
                for i, gpu_id in enumerate(self.devices):
                    if i < len(task_chunks):  # 防止 GPU 多于任务块的情况
                        future = executor.submit(
                            _gpu_worker_task,
                            gpu_id,
                            self.model_dir,
                            task_chunks[i],
                            temp_dir
                        )
                        futures.append(future)

                # 收集结果
                for future in futures:
                    try:
                        results = future.result()  # 阻塞直到完成
                        for idx, path in results:
                            generated_files[idx] = path
                    except Exception as e:
                        print(f"❌ 子进程执行异常: {e}")

        else:
            # 单卡模式 (或者任务列表为空)
            # 如果已经初始化了 self.engine，直接在当前进程跑
            print("🔵 [IndexTTSProvider]: 使用单进程模式运行...")
            engine_to_use = self.engine

            # 如果某种原因 self.engine 没初始化 (比如初始化报错了但没挂)，尝试通过 worker 跑
            if engine_to_use is None:
                # 这种情况很少见，除非 init 里强制 None 了
                pass

            for task in all_tasks:
                try:
                    idx = task["index"]
                    out_path = os.path.join(temp_dir, f"seg_{idx:03d}.wav")
                    # 调用现有 engine
                    engine_to_use.infer_segment(
                        text=task["text"],
                        timbre_ref_path=task["timbre_path"],
                        emotion_ref_path=task["emotion_path"],
                        output_path=out_path
                    )
                    if os.path.exists(out_path):
                        generated_files[idx] = out_path
                except Exception as e:
                    print(f"❌ 单进程生成失败: {e}")

        # ---------------------------------------------------------
        # 3. 拼接音频 (Pydub, CPU处理)
        # ---------------------------------------------------------
        print("[IndexTTSProvider]: 所有推理完成，开始混音拼接...")
        full_speech_track = AudioSegment.empty()
        silence = AudioSegment.silent(duration=500)

        # 必须按原始索引顺序拼接
        sorted_indices = sorted(generated_files.keys())

        # 检查是否有丢失的片段 (可选: 补静音)
        if not sorted_indices:
            raise RuntimeError("没有生成任何有效音频！")

        for idx in sorted_indices:
            path = generated_files[idx]
            try:
                segment_audio = AudioSegment.from_wav(path)
                # 响度匹配
                segment_audio = self._match_target_amplitude(segment_audio, target_dBFS=-20.0)
                full_speech_track += segment_audio + silence
            except Exception as e:
                print(f"⚠️ 拼接时读取文件失败 {path}: {e}")

        # ---------------------------------------------------------
        # 4. 加片头片尾 (保持原样)
        # ---------------------------------------------------------
        # ... (你的原代码逻辑: intro/outro 处理) ...
        # 为了简洁，我把这部分代码复制过来：

        intro_track = AudioSegment.empty()
        if os.path.exists(self.intro_path):
            try:
                intro_raw = AudioSegment.from_file(self.intro_path)
                intro_track = self._match_target_amplitude(intro_raw, target_dBFS=-22.0)
                intro_track = intro_track.fade_in(2000).fade_out(2000)
            except Exception as e:
                pass

        outro_track = AudioSegment.empty()
        if os.path.exists(self.outro_path):
            try:
                outro_raw = AudioSegment.from_file(self.outro_path)
                outro_track = self._match_target_amplitude(outro_raw, target_dBFS=-22.0)
                outro_track = outro_track.fade_in(2000).fade_out(3000)
            except Exception as e:
                pass

        final_mix = intro_track
        if len(intro_track) > 0:
            final_mix += AudioSegment.silent(duration=500) + full_speech_track
        else:
            final_mix = full_speech_track

        if len(outro_track) > 0:
            final_mix += AudioSegment.silent(duration=500) + outro_track

        print(f"[IndexTTSProvider]: 正在导出最终音频...")
        final_mix.export(config.output_path, format="wav")
        print(f"✅ [IndexTTSProvider]: 完成！文件保存至: {config.output_path}")

        return config.output_path
