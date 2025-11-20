import traceback
from typing import List, Optional

import gradio as gr
import time
import os

from logger_utils import LoggerContext, create_session_dir
# --- 加载dotenv环境到环境变量中 ---
# --- 模块一 (稿件) 导入 ---
from podcast_script_generator.generator import ScriptGenerator
from podcast_script_generator.processors.manager import InputProcessor
from podcast_script_generator.providers.hunyuan_online_provider import HunyuanOnlineProvider
from podcast_script_generator.models import PodcastScript
from templates import PROMPT_TEMPLATES, PODCAST_STRUCTURE_TEMPLATES
from podcast_script_generator.mcp.websearch.bocha_provider import BochaProvider
from podcast_script_generator.mcp.webparser.smmry_provider import SmmryProvider

from personas.models import PersonaCard
from personas.presets import PRESET_PERSONAS, ALL_EMOTIONS

from podcast_audio_producer.generator import AudioGenerator
from podcast_audio_producer.providers.index_tts_provider import IndexTTSProvider

from podcast_audio_producer.models import TTSConfig

from podcast_video_assembler.generator import VideoGenerator
from podcast_video_assembler.providers.ffmpeg_provider import FfmpegProvider
from podcast_video_assembler.models import VideoAssemblyConfig

from dotenv import load_dotenv

from utils.utils import parse_script_from_ui_text

load_dotenv()

# 一些全局变量
# TODO: 配置豆包API_KEY
DOUBAO_API_KEY = os.environ.get("DOUBAO_API_KEY", "YOUR_DOUBAO_API_KEY_HERE")
GLOBAL_INPUT_PROCESSOR = InputProcessor()

try:
    from podcast_video_assembler.providers.doubao_provider import DoubaoProvider

    doubao_image_provider = DoubaoProvider(api_key=DOUBAO_API_KEY)
    print("✅ [WebUI]: 豆包封面生成器已加载。")
except ImportError:
    print("⚠️ [WebUI]: 'doubao_provider.py' 未找到, 封面生成将不可用。")
    doubao_image_provider = None
except Exception as e:
    print(f"❌ [WebUI]: 加载豆包封面生成器失败: {e}")
    doubao_image_provider = None

# --- (占位符资源 ... 保持不变) ---
os.makedirs("placeholders", exist_ok=True)
DUMMY_AUDIO = "placeholders/dummy_audio.wav"
DUMMY_VIDEO = "placeholders/dummy_video.mp4"
DUMMY_COVER = "placeholders/dummy_cover.jpg"

# --- 2. 初始化后端 (已重构) ---

# --- (模块一: 稿件) 初始化 ---
llm_provider_map = {}
mcp_tool_map = {}
model_load_error = None

try:
    print("正在加载 HunyuanProvider (LLM)...")
    # TODO: 这个默认模型不可以失败
    MODEL_PATH_1 = r"F:\AI\index-tts\podcast_script_generator\models\Hunyuan-1.8B-Instruct"
    # llm_provider_map["混元大模型1.8B"] = HunyuanProvider(model_name_or_path=MODEL_PATH_1)
    # TODO: 调试在线API
    # --- (新增) 加载在线模型 ---
    try:
        # (请确保您已在 .env 或环境变量中设置了 HUNYUAN_API_KEY/SECRET_KEY)
        llm_provider_map["混元大模型 (在线API)"] = HunyuanOnlineProvider()
    except Exception as e:
        print(f"⚠️ [WebUI]: 加载 HunyuanOnlineProvider 失败 (API Key?): {e}")

    print(f"所有 LLM Provider 加载完毕: {list(llm_provider_map.keys())}")
    # MODEL_PATH_2 = r"F:\AI\index-tts\podcast_script_generator\models\Hunyuan-4B-Instruct"
    # llm_provider_map["混元大模型4B"] = HunyuanProvider(model_name_or_path=MODEL_PATH_2)
    print("所有 LLM Provider 加载完毕。")
    print("正在加载 MCP 工具...")
    mcp_tool_map["web_search"] = BochaProvider()

    SMMRY_API_KEY = os.environ.get("SMMRY_API_KEY", "YOUR_SMMRY_API_KEY_HERE")
    if SMMRY_API_KEY and SMMRY_API_KEY != "YOUR_SMMRY_API_KEY_HERE":
        mcp_tool_map["web_parser"] = SmmryProvider(api_key=SMMRY_API_KEY)
    else:
        print("⚠️ [WebUI]: SMMRY_API_KEY 未设置, 'web_parser' 工具将不可用。")

    print(f"所有 MCP 工具加载完毕: {list(mcp_tool_map.keys())}")

except Exception as e:
    print(f"!!!!!!!!!!!!! 稿件模型或工具加载失败 !!!!!!!!!!!!!")
    model_load_error = e

# default_provider_name = "混元大模型1.8B"
default_provider_name = "混元大模型 (在线API)"
script_generator_instance = None
if not model_load_error:
    try:
        script_generator_instance = ScriptGenerator(
            providers=llm_provider_map,
            default_provider_key=default_provider_name,
            tool_pool=mcp_tool_map
        )
    except Exception as e:
        model_load_error = f"初始化 ScriptGenerator 失败: {e}"

# --- (模块二 (Audio) 初始化 ... 保持不变 ...) ---
audio_provider_map = {}
audio_model_load_error = None
audio_generator_instance = None
try:
    print("正在加载 IndexTTSProvider...")
    TTS_MODEL_PATH = "./index-tts/checkpoints"
    if not os.path.exists(TTS_MODEL_PATH) or not os.path.exists(os.path.join(TTS_MODEL_PATH, "config.yaml")):
        audio_model_load_error = f"IndexTTS 模型路径或 'config.yaml' 未找到: {TTS_MODEL_PATH} (请按 README 下载模型)"
    else:
        audio_provider_map["IndexTTS-2"] = IndexTTSProvider(model_dir=TTS_MODEL_PATH,
                                                            device="cuda:0"
                                                            # "cuda:1"
                                                            )  # (用双卡）
        print("所有音频 Provider 加载完毕。")
        default_audio_provider_name = "IndexTTS-2"
        audio_generator_instance = AudioGenerator(
            providers=audio_provider_map,
            default_provider_key=default_audio_provider_name
        )
except Exception as e:
    print(f"!!!!!!!!!!!!! IndexTTS 加载失败 !!!!!!!!!!!!!")
    audio_model_load_error = e

# --- (模块三 (Video) 初始化 ... 保持不变 ...) ---
# TODO: 暂时不引入ffmpeg模块
video_provider_map = {}
video_model_load_error = None
video_generator_instance = None
try:
    print("正在加载 FfmpegProvider...")
    video_provider_map["FFMPEG (本地)"] = FfmpegProvider()
    print("所有视频 Provider 加载完毕。")
    default_video_provider_name = "FFMPEG (本地)"
    video_generator_instance = VideoGenerator(
        providers=video_provider_map,
        default_provider_key=default_video_provider_name
    )
except Exception as e:
    print(f"!!!!!!!!!!!!! FFMPEG 加载失败 !!!!!!!!!!!!!")
    video_model_load_error = e


# --- 3. 辅助函数 (UI 逻辑与工作流) ---
#
#
# ( ... format_script_for_ui, update_template_gallery, apply_template_to_textbox ... 保持不变)
# ( ... toggle_emotion_inputs ... 保持不变)
#
def format_script_for_ui(script_obj: PodcastScript) -> (str, str):
    ui_display_text = f"### {script_obj.title}\n\n"
    srt_content = ""
    start_time = 0.0
    if not script_obj.segments:
        ui_display_text += "*（模型未生成有效的分段内容）*"
        return ui_display_text, srt_content
    for i, line in enumerate(script_obj.segments):
        # (修改) 显示情绪
        ui_display_text += f"**{line.speaker} ({line.emotion})**: {line.text}\n\n"

        duration = max(3.0, min(len(line.text) / 10.0, 8.0))
        end_time = start_time + duration

        def format_time(sec):
            h, rem = divmod(sec, 3600)
            m, s = divmod(rem, 60)
            ms = int((s - int(s)) * 1000)
            return f"{int(h):02}:{int(m):02}:{int(s):02},{ms:03}"

        # (修改) SRT 也包含情绪
        srt_content += f"{i + 1}\n"
        srt_content += f"{format_time(start_time)} --> {format_time(end_time)}\n"
        srt_content += f"({line.speaker} | {line.emotion})\n"  # (在字幕中也显示角色和情绪)
        srt_content += f"{line.text}\n\n"
        start_time = end_time + 0.5
    return ui_display_text, srt_content


def update_template_gallery(category_name):
    templates = PROMPT_TEMPLATES.get(category_name, {})
    template_samples = [[name] for name in templates.keys()]
    return gr.Dataset(samples=template_samples)


def apply_template_to_textbox(evt: gr.SelectData, category_name: str):
    template_name = evt.value[0]
    return PROMPT_TEMPLATES.get(category_name, {}).get(template_name, "")


def toggle_emotion_inputs(choice):
    if choice == "参考音频 (Audio)":
        return gr.update(visible=True), gr.update(visible=False)
    elif choice == "情感向量 (Vector)":
        return gr.update(visible=False), gr.update(visible=True)
    else:
        return gr.update(visible=False), gr.update(visible=False)


# --- (模块一 角色卡 UI 的辅助函数 ... 已删除) ---
# (我们不再需要 convert_persona_list_to_dataframe 等函数)


# --- 4. 各模块的“运行”逻辑 (重构) ---

def run_script_generation(
        topic, custom_prompt, llm_provider_name, mcp_tools,
        persona_names, emotion_names,
        ref_files, ref_url,
        podcast_type,
        skip_intro,  # <--- [新增参数]
        skip_outro,  # <--- [新增参数]
        progress=gr.Progress(track_tqdm=True)
):
    session_dir = create_session_dir(base_dir="output", topic=topic)
    with LoggerContext(session_dir) as log_file:
        print(f"=== 新的播客生成任务 ===")
        print(f"时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"主题: {topic}")
        print(f"保存目录: {session_dir}")
        print("========================\n")
        progress(0, desc="[1/4] 正在初始化...")

        if model_load_error or not script_generator_instance:
            error_msg = f"**启动失败：**\n\n无法加载模型: {model_load_error}"
            return error_msg, "", None

            # 1. 准备角色卡
        personas_list: List[PersonaCard] = []
        if not persona_names:
            gr.Warning("未选择任何角色卡。将使用默认的单播音员模式。")
        else:
            for name in persona_names:
                if name in PRESET_PERSONAS:
                    personas_list.append(PRESET_PERSONAS[name])

        # 2. (新增) 处理参考资料 (文件 + URL)
        reference_text = ""

        # 处理文件
        if ref_files:
            progress(0.1, desc="[1/4] 正在读取上传的文件...")
            # Gradio 的 File 组件返回的是 temp 文件对象列表，我们取 .name (路径)
            file_paths = [f for f in ref_files]
            reference_text += GLOBAL_INPUT_PROCESSOR.process_files(file_paths)

        # 处理 URL
        if ref_url:
            progress(0.15, desc=f"正在抓取 URL: {ref_url}...")
            url_content = GLOBAL_INPUT_PROCESSOR.fetch_url_content(ref_url)
            reference_text += url_content

        if reference_text:
            print(f"[WebUI]: 已提取参考资料，长度: {len(reference_text)} 字符。")
            print("参考资料预览:{}\n".format(reference_text[:500]))

        try:
            script_generator_instance.switch_provider(llm_provider_name)
            script_generator_instance.set_mcp_tools(mcp_tools)

            progress(0.3, desc="[1/4] 正在调用大模型 (深度思考中)...")

            script_obj = script_generator_instance.create_podcast_script(
                topic,
                custom_prompt,
                personas_list,
                emotion_names,
                reference_text=reference_text,
                podcast_type=podcast_type,
                skip_intro=skip_intro,   # <--- [传入]
                skip_outro=skip_outro,   # <--- [传入]
                output_dir=session_dir
            )

            # 将 session_dir 存入 script 对象，方便后续 Audio/Video 模块复用目录
            script_obj.metadata["session_dir"] = session_dir

            progress(0.9, desc="[1/4] 正在格式化输出...")
            script_out_ui, srt_content = format_script_for_ui(script_obj)

            progress(1.0, desc="[1/4] 稿件生成完毕！")

            return script_out_ui, srt_content, script_obj

        except Exception as e:
            print(f"稿件生成时出错: {e}")
            import traceback
            traceback.print_exc()
            script_out_ui = f"**稿件生成失败：**\n\n{e}\n\n请检查终端日志。"
            return script_out_ui, "", None


#
# --- (模块二 run_audio_generation 将在下一步重构) ---
# (它目前还是占位符，因为它还不能处理分段情绪)
#
def run_audio_generation(
        script_obj,
        tts_engine_name: str,
        timbre_audio_path: str,
        progress=gr.Progress(track_tqdm=True)
):
    """
    (模块 2) 音频生成逻辑 - 重构版
    """
    # --- 1. 路径准备 (在进入 Logger 之前完成，确保路径存在) ---
    # 尝试从稿件元数据中获取 session_dir (这是 Step 1 生成时创建的)
    session_dir = script_obj.metadata.get("session_dir") if (script_obj and hasattr(script_obj, 'metadata')) else None

    # 如果没有 (比如旧版稿件或手动调试)，创建一个临时的带时间戳目录作为 fallback
    if not session_dir:
        timestamp = int(time.time())
        session_dir = os.path.join("output", f"audio_fallback_{timestamp}")
        os.makedirs(session_dir, exist_ok=True)

    # --- 2. 开启日志捕获 (Log 也会保存到这个 session_dir) ---
    with LoggerContext(session_dir) as log_file:
        print(f"\n=== 开始音频生成 (Step 2) ===")
        print(f"工作目录: {session_dir}")

        progress(0, desc="[2/4] 正在初始化...")

        # --- 3. 基础防御性检查 ---
        if audio_model_load_error or not audio_generator_instance:
            msg = f"❌ 音频模块未正确加载: {audio_model_load_error}"
            print(msg)
            gr.Error(msg)
            return None, None

        if not isinstance(script_obj, PodcastScript):
            msg = "❌ 稿件对象无效，请先完成步骤 1 生成稿件。"
            print(msg)
            gr.Warning(msg)
            return None, None

        # 检查角色卡 (仅警告)
        if not script_obj.personas:
            print("⚠️ 警告：稿件中没有角色卡信息。所有对话将退化使用全局参考音频。")
            gr.Warning("警告：无角色卡信息，使用全局兜底音色。")

        # --- 4. 确定最终输出路径 ---
        # (修复点：文件名固定，方便后续 Video 模块查找，不再使用随机时间戳)
        output_filename = "podcast_audio.wav"
        final_output_path = os.path.join(session_dir, output_filename)
        print(f"音频目标路径: {final_output_path}")

        # --- 5. 构建配置 ---
        config = TTSConfig(
            script=script_obj,
            timbre_prompt_path=timbre_audio_path,  # 全局兜底 (Fallback Audio)
            output_path=final_output_path,  # 传入最终路径
            emotion_control=None,  # 由 Provider 内部根据 Presets 处理
            emotion_alpha=1.0
        )

        # --- 6. 执行生成 ---
        try:
            # 切换到用户选择的 TTS 引擎 (单卡/多卡)
            audio_generator_instance.switch_provider(tts_engine_name)

            progress(0.1, desc="[2/4] 开始分段合成 (由 IndexTTS 接管)...")

            # 调用核心生成逻辑
            result_path = audio_generator_instance.create_podcast_audio(config)

            print(f"✅ 音频生成完成: {result_path}")
            progress(1.0, desc="[2/4] 完成！")

            # 返回两次路径：一次给 Audio 组件播放，一次给 State 存储
            return result_path, result_path

        except Exception as e:
            # 捕获详细堆栈并写入日志
            err_trace = traceback.format_exc()
            print(f"❌ 音频生成过程中发生崩溃:\n{err_trace}")
            gr.Error(f"生成失败: {e}")
            return None, None


#
# ( ... run_video_assembly, run_cover_generation ... 保持不变 ...)
#
def run_video_assembly(
        script_obj: PodcastScript, audio_path: str, cover_image_path: str,
        font_file: Optional[gr.File], video_engine_name: str,
        progress=gr.Progress(track_tqdm=True)
):
    # (此函数保持不变)
    progress(0, desc="[3/4] 正在初始化...")
    if video_model_load_error or not video_generator_instance:
        error_msg = f"**视频模块加载失败：**\n\n{video_model_load_error}"
        gr.Error(error_msg)
        progress(1.0, desc="[3/4] 失败！")
        return None, None
    if not isinstance(script_obj, PodcastScript):
        gr.Warning("稿件未生成！请先返回步骤1生成稿件。")
        progress(1.0, desc="[3/4] 失败！")
        return None, None
    if not audio_path:
        gr.Warning("音频未生成！请先返回步骤2。")
        progress(1.0, desc="[3/4] 失败！")
        return None, None
    if not cover_image_path:
        gr.Warning("封面图片未提供！请上传或生成一个。")
        progress(1.0, desc="[3/4] 失败！")
        return None, None
    font_path = font_file if font_file else None
    output_dir = "placeholders"
    output_filename = f"podcast_video_{int(time.time())}.mp4"
    output_path = os.path.join(output_dir, output_filename)
    config = VideoAssemblyConfig(
        script=script_obj, audio_path=audio_path, cover_image_path=cover_image_path,
        output_path=output_path, font_path=font_path
    )
    try:
        video_generator_instance.switch_provider(video_engine_name)
        progress(0.2, desc="[3/4] 正在启动 FFMPEG 引擎...")
        final_video_path = video_generator_instance.create_podcast_video(config)
        progress(1, desc="[3/4] 视频组装完毕！")
        return final_video_path, final_video_path
    except Exception as e:
        print(f"❌ 模块3: 视频组装时出错: {e}")
        gr.Error(f"视频组装失败: {e}")
        progress(1.0, desc="[3/4] 失败！")
        return None, None


def run_cover_generation(script_obj: PodcastScript, progress=gr.Progress(track_tqdm=True)):
    # (此函数保持不变)
    progress(0, desc="[封面] 正在初始化...")
    if not doubao_image_provider:
        gr.Error("豆包封面生成器未正确加载。请检查 API Key 或安装。")
        return None
    if not isinstance(script_obj, PodcastScript):
        gr.Warning("稿件未生成！请先返回步骤1生成稿件。")
        return None
    prompt = f"一张播客封面，主题是: {script_obj.title}。风格：简约, 现代, 抽象。"
    output_dir = "placeholders"
    output_filename = f"cover_generated_{int(time.time())}.png"
    output_path = os.path.join(output_dir, output_filename)
    progress(0.3, desc="[封面] 正在联系豆包 API...")
    try:
        generated_image_path = doubao_image_provider.generate_image(prompt, output_path)
        progress(1, desc="[封面] 生成完毕！")
        return generated_image_path
    except Exception as e:
        print(f"❌ 模块3: 封面生成时出错: {e}")
        gr.Error(f"封面生成失败: {e}")
        return None


#
# ( ... run_publishing 保持不变 ...)
#
def run_publishing(script_obj, video_path, platforms, title_override, desc_override,
                   progress=gr.Progress(track_tqdm=True)):
    # (此函数保持不变)
    progress(0, desc="[4/4] 启动发布管理器...")
    if not isinstance(script_obj, PodcastScript) or not video_path:
        progress(1.0, desc="[4/4] 失败！")
        gr.Warning("视频未组装！请先完成步骤1、2和3。")
        return "发布失败：缺少视频文件。"
    title = title_override if title_override else script_obj.title
    desc = desc_override if desc_override else "\n".join([s.text for s in script_obj.segments[:3]]) + "..."
    print(f"模块4: 收到视频 {video_path}, 准备发布到 {platforms}")
    log_output = f"**发布任务开始：{title}**\n\n"
    for i, platform in enumerate(platforms):
        time.sleep(1.5)
        progress((i + 1) / len(platforms), desc=f"[4/4] 正在上传到 {platform}...")
        log_output += f"✅ **{platform}:** 视频上传成功 (API 模拟)\n"
    progress(1, desc="[4/4] 所有平台发布完毕！")
    log_output += "\n**所有任务已完成！**"
    return log_output


# --- 5. UI 构建方法 (已重构) ---

def create_script_generator_tab(shared_script_state):
    """
    构建 (模块 1) 的 UI 标签页
    """
    # (保持 persona_list_state 不变)
    persona_list_state = gr.State(value=[])

    with gr.Tab("1. 稿件生成 (Script Generator)"):
        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("### (1) 配置")
                if script_generator_instance:
                    llm_choices = script_generator_instance.get_available_providers()
                    mcp_choices = script_generator_instance.get_available_tools()
                    default_llm = default_provider_name
                else:
                    llm_choices = ["加载失败"]
                    mcp_choices = ["加载失败"]
                    default_llm = "加载失败"

                in_llm = gr.Dropdown(label="选择大模型", choices=llm_choices, value=default_llm,
                                     interactive=True if script_generator_instance else False)
                in_mcp = gr.CheckboxGroup(label="选择MCP工具", choices=mcp_choices, value=["web_search"])

                gr.Markdown("### (2) 主题与结构")
                in_topic = gr.Textbox(label="播客主题", value="深度解析...")
                in_podcast_type = gr.Dropdown(
                    label="播客类型 (决定开头/结尾风格)",
                    choices=list(PODCAST_STRUCTURE_TEMPLATES.keys()),
                    value="通用/闲聊 (General)",
                    interactive=True
                )

                with gr.Row():
                    in_skip_intro = gr.Checkbox(label="跳过开场 (Skip Intro)", value=False)
                    in_skip_outro = gr.Checkbox(label="跳过结尾 (Skip Outro)", value=False)


                in_ref_files = gr.File(
                    label="上传参考文档 (PDF, Word, MD, TXT)",
                    file_count="multiple",
                    file_types=[".pdf", ".docx", ".doc", ".txt", ".md"],
                    type="filepath"  # 确保返回路径
                )
                in_ref_url = gr.Textbox(
                    label="参考网页 URL (可选)",
                    placeholder="https://mp.weixin.qq.com/s/..."
                )

                prompt_text = gr.Textbox(label="最终提示词 (User Prompt)", lines=3,
                                         value=PROMPT_TEMPLATES["通用"]["标准播客稿"])
                prompt_cat_radio = gr.Radio(label="提示词类别", choices=list(PROMPT_TEMPLATES.keys()), value="通用", )
                prompt_gallery = gr.Dataset(
                    components=[gr.Textbox(visible=False)], label="选择模板",
                    samples=[[name] for name in PROMPT_TEMPLATES["通用"].keys()],
                    headers=["模板名称"],
                    # interactive=True
                )

            with gr.Column(scale=2):
                gr.Markdown("### (3) 角色卡与运行")
                in_personas = gr.CheckboxGroup(label="选择角色", choices=list(PRESET_PERSONAS.keys()),
                                               value=["主持人", "嘉宾 (专家)"])
                in_emotions = gr.CheckboxGroup(label="可用情绪", choices=ALL_EMOTIONS, value=ALL_EMOTIONS)

                run_button_1 = gr.Button("🚀 (1) 生成稿件", variant="primary")

                gr.Markdown("### (4) 稿件编辑与确认")
                gr.Markdown(
                    "生成后，你可以直接在下方修改文本。**修改完成后，务必点击“保存修改”按钮**，否则后续步骤将使用旧版稿件。")

                # 【修改点 1】：使用 Textbox 而不是 Markdown，设为 interactive=True
                # 默认给一个格式示例
                default_script_template = "**主持人 (热情)**: 欢迎来到节目！\n\n**嘉宾 (平静)**: 大家好，我是嘉宾。\n"

                out_script_editable = gr.Textbox(
                    label="稿件编辑器 (可直接手动输入)",
                    lines=20,
                    value=default_script_template,
                    interactive=True,
                    placeholder="在此处输入或修改剧本...\n格式要求：角色名 (情绪): 台词"
                )

                save_script_button = gr.Button("💾 保存并更新稿件状态 (Save Manual Changes)", variant="secondary")
                save_status = gr.Markdown("")  # 用于提示保存成功
                if model_load_error:
                    gr.Markdown(f"**❌ 模型加载失败:** {model_load_error}")
                    run_button_1.interactive = False
                with gr.Accordion("生成的稿件 (Markdown 预览)", open=True):
                    out_script_markdown = gr.Markdown("尚未生成...")
                with gr.Accordion("生成的字幕 (SRT 预览)", open=False):
                    out_srt_text = gr.Textbox(label="SRT 内容", lines=10, show_label=False)

        # --- 事件绑定 ---
        prompt_cat_radio.change(fn=update_template_gallery, inputs=prompt_cat_radio, outputs=prompt_gallery)
        prompt_gallery.select(fn=apply_template_to_textbox, inputs=[prompt_cat_radio], outputs=prompt_text)

        # --- 生成逻辑 ---
        def run_gen_wrapper(*args):
            # 调用核心生成函数
            markdown_text, srt, script_obj = run_script_generation(*args)
            # 将生成的 Markdown 直接填入可编辑框
            # 注意：run_script_generation 返回的是 Markdown 格式的 string
            # 如果格式工整，直接放入 Textbox 用户也可以编辑
            return markdown_text, srt, script_obj, "✅ AI 生成完毕，请检查或修改，然后点击保存。"

        def save_manual_changes(text_content, topic_val):
            try:
                # 调用解析函数
                new_script_obj = parse_script_from_ui_text(text_content, topic_val)

                # 重新生成预览用的 SRT (可选)
                _, new_srt = format_script_for_ui(new_script_obj)

                msg = f"✅ **保存成功！**\n包含 {len(new_script_obj.segments)} 个对话片段。\n角色: {[p.name for p in new_script_obj.personas]}"
                return new_script_obj, new_srt, msg
            except Exception as e:
                return None, "", f"❌ **保存失败**: {str(e)}"

        run_button_1.click(
            fn=run_gen_wrapper,
            inputs=[in_topic, prompt_text, in_llm, in_mcp, in_personas, in_emotions, in_ref_files, in_ref_url,
                    in_podcast_type,in_skip_intro,in_skip_outro],
            outputs=[out_script_editable, out_srt_text, shared_script_state, save_status]
        )
        save_script_button.click(
            fn=save_manual_changes,
            inputs=[out_script_editable, in_topic],
            outputs=[shared_script_state, out_srt_text, save_status]
        )



def create_audio_producer_tab(shared_script_state, shared_audio_state):
    with gr.Tab("2. 音频生成 (Audio Producer)"):
        gr.Markdown("### 分段合成模式")
        gr.Markdown("系统将根据**步骤1**中选定的【角色卡】及其【预设声线】（在 `presets.py` 中配置）来为每一句话合成语音。")

        with gr.Row():
            with gr.Column(scale=1):
                in_tts_engine = gr.Dropdown(
                    label="选择TTS引擎",
                    choices=audio_generator_instance.get_available_providers() if audio_generator_instance else [
                        "加载失败"],
                    value=default_audio_provider_name if audio_generator_instance else "加载失败",
                    # interactive=True
                )
                # 这个音频作为 Fallback，防止某个角色没配音
                in_timbre_audio = gr.Audio(label="全局兜底参考音频 (Fallback Audio)", type="filepath")

            with gr.Column(scale=2):
                run_button_2 = gr.Button("🚀 (2) 开始分段合成", variant="primary")
                out_audio = gr.Audio(label="最终完整音频", type="filepath")

        run_button_2.click(
            fn=run_audio_generation,
            inputs=[shared_script_state, in_tts_engine, in_timbre_audio],
            outputs=[out_audio, shared_audio_state]
        )


def create_video_assembler_tab(shared_script_state, shared_audio_state, shared_video_state):
    """构建 (模块 3) 的 UI 标签页 (已重写)"""
    with gr.Tab("3. 视频组装 (Video Assembler)"):
        gr.Markdown("此模块将使用**步骤1**的稿件 (用于字幕) 和**步骤2**的音频 (`shared_audio_state`) 来合成视频。")
        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("### (1) 配置")
                in_cover = gr.Image(label="封面图片 (上传或生成)", type="filepath", value=DUMMY_COVER)
                cover_gen_button = gr.Button("🚀 自动生成封面 (使用豆包)", variant="secondary")
                if not doubao_image_provider:
                    cover_gen_button.interactive = False
                    gr.Markdown("*(豆包封面生成器未加载)*")
                gr.Markdown("--- \n ### (可选) 字幕配置")
                in_font_file = gr.File(label="选择外挂字幕的字体文件 (.ttf, .otf)", file_types=[".ttf", ".otf", ".ttc"])
                in_video_engine = gr.Dropdown(
                    label="选择视频引擎",
                    choices=video_generator_instance.get_available_providers() if video_generator_instance else [
                        "加载失败"],
                    value=default_video_provider_name if video_generator_instance else "加载失败",
                    # interactive=True if video_generator_instance else False
                )
            with gr.Column(scale=2):
                gr.Markdown("### (2) 运行与输出")
                run_button_3 = gr.Button("🚀 (3) 组装视频", variant="primary")
                if video_model_load_error:
                    gr.Markdown(f"**❌ 视频模块加载失败:** {video_model_load_error}")
                    run_button_3.interactive = False
                out_video = gr.Video(label="最终视频预览")
        cover_gen_button.click(fn=run_cover_generation, inputs=[shared_script_state], outputs=[in_cover])
        run_button_3.click(
            fn=run_video_assembly,
            inputs=[shared_script_state, shared_audio_state, in_cover, in_font_file, in_video_engine],
            outputs=[out_video, shared_video_state]
        )


def create_publisher_tab(shared_script_state, shared_video_state):
    """构建 (模块 4) 的 UI 标签页 (保持不变)"""
    with gr.Tab("4. 平台发布 (Publisher)"):
        gr.Markdown("此模块将使用**步骤1**的元数据 (标题/描述) 和**步骤3**的视频 (`shared_video_state`) 来发布。")
        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("### (1) 配置")
                in_platforms = gr.CheckboxGroup(label="要推送的平台", choices=["YouTube", "Bilibili", "喜马拉雅"],
                                                value=["YouTube", "Bilibili"])
                gr.Markdown("### (2) 元数据 (可选)")
                in_title_override = gr.Textbox(label="覆盖自动标题")
                in_desc_override = gr.Textbox(label="覆盖自动描述", lines=4)
            with gr.Column(scale=2):
                gr.Markdown("### (3) 运行与输出")
                run_button_4 = gr.Button("🚀 (4) 发布视频", variant="primary")
                out_publish_log = gr.Markdown("尚未发布...")
        run_button_4.click(fn=run_publishing,
                           inputs=[shared_script_state, shared_video_state, in_platforms, in_title_override,
                                   in_desc_override], outputs=[out_publish_log])


# --- 6. 主函数：构建并启动 UI ---
def build_ui():
    """
    构建完整的 Gradio WebUI
    """
    with gr.Blocks(title="AI 播客自动化工作流 v2.1", theme=gr.themes.Soft()) as demo:
        gr.Markdown("# 🤖 AI 播客自动化工作流 (v2.1 - 角色卡系统)")

        # --- (修改) 检查并显示所有加载错误 ---
        if model_load_error:
            gr.Warning(f"稿件生成模块 (模块1) 加载失败: {model_load_error}")
        if audio_model_load_error:
            gr.Warning(f"音频生成模块 (模块2) 加载失败: {audio_model_load_error}")
        if video_model_load_error:
            gr.Warning(f"视频组装模块 (模块3) 加载失败: {video_model_load_error}")

        gr.Markdown("请按顺序执行 1-4 标签页中的步骤来完成整个工作流。")

        # --- 定义共享数据流 ---
        shared_script_state = gr.State()
        shared_audio_state = gr.State()
        shared_video_state = gr.State()

        # --- 创建四个标签页 ---
        with gr.Tabs():
            create_script_generator_tab(shared_script_state)
            create_audio_producer_tab(shared_script_state, shared_audio_state)
            create_video_assembler_tab(shared_script_state, shared_audio_state, shared_video_state)
            create_publisher_tab(shared_script_state, shared_video_state)

    return demo


if __name__ == "__main__":
    if model_load_error:
        print("=" * 50)
        print(f"❌ 警告：模型加载失败: {model_load_error}")
        print("=" * 50)
    else:
        print("✅ 稿件模型加载成功！")

    if audio_model_load_error:
        print("=" * 50)
        print(f"❌ 警告：音频模型加载失败: {audio_model_load_error}")
        print("=" * 50)
    else:
        print("✅ 音频模型加载成功！")

    if video_model_load_error:
        print("=" * 50)
        print(f"❌ 警告：视频引擎加载失败: {video_model_load_error}")
        print("=" * 50)
    else:
        print("✅ 视频引擎加载成功！")

    print("Gradio WebUI 正在启动...")
    print("请在浏览器中打开 http://127.0.0.1:7860")

    demo = build_ui()
    demo.launch()
