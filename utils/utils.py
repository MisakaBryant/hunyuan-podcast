import re

from personas.presets import PRESET_PERSONAS
from podcast_script_generator.models import PodcastScript, ScriptLine
from personas.models import PersonaCard


def find_all_models() -> dict:
    """
    Scan the 'models' directory and return a list of all model names available.
    :return: Dict [model_name: str] = model_path: str
    """
    pass


"""
此处存放一些工具类方法
主要作用于webui的一些反向操作（比如重新解构文本到任务对象）
"""


def parse_script_from_ui_text(text: str, topic: str) -> PodcastScript:
    """
    将 UI 编辑框中的文本解析回 PodcastScript 对象。
    【关键修复】：解析出的角色名会自动去 PRESET_PERSONAS 中查找对应的音频配置。
    """
    segments = []

    # 1. 预处理文本
    lines = text.strip().split('\n')

    # 正则匹配：
    # 支持格式：
    # **角色名 (情绪)**: 内容
    # 角色名 (情绪): 内容
    # 角色名: 内容
    pattern = re.compile(r"^\s*(?:\*\*)?([^(（\s*]+)(?:\*\*)?\s*(?:[(（](.+?)[)）])?\s*(?:\*\*)?[:：]\s*(.+)",
                         re.DOTALL)

    detected_names = set()

    # --- 第一遍扫描：解析对话 ---
    last_speaker = "主持人"  # 兜底

    for line in lines:
        line = line.strip()
        if not line: continue
        if line.startswith("###"): continue  # 跳过标题
        if line.startswith("*") and not line.startswith("**"): continue  # 跳过注释
        if "===" in line: continue  # 跳过分隔符

        match = pattern.match(line)

        if match:
            # 情况 A: 标准格式 (角色: 内容)
            speaker_name = match.group(1).strip()
            emotion = match.group(2).strip() if match.group(2) else "平静"  # 默认情绪
            content = match.group(3).strip()

            segments.append(ScriptLine(speaker=speaker_name, emotion=emotion, text=content))
            detected_names.add(speaker_name)
            last_speaker = speaker_name

        elif line.startswith(":") or line.startswith("："):
            # 情况 B: 缺主语 (: 内容) -> 补给上一个人
            content = line.lstrip(":： \t")
            segments.append(ScriptLine(speaker=last_speaker, emotion="平静", text=content))

        else:
            # 情况 C: 纯文本 -> 视为上一句的延续，或者旁白
            # 这里简单处理：如果看起来像是一句话，就归给上一个人
            if len(line) > 2:
                # 为了防止把奇怪的符号当成话，加个长度判断
                segments.append(ScriptLine(speaker=last_speaker, emotion="平静", text=line))

    # --- 第二遍处理：重建“有灵魂”的角色卡 ---
    reconstructed_personas = []

    # 建立一个 name -> PersonaCard 的映射表，方便查找
    # 这里的 key 是 presets.py 里的 Key（例如 "主持人"、"男主持人"）
    # 同时我们也尝试匹配 real_name 或 nicknames

    preset_lookup = {}
    for key, p_card in PRESET_PERSONAS.items():
        preset_lookup[p_card.name] = p_card
        if p_card.real_name:
            preset_lookup[p_card.real_name] = p_card
        # 也可以把 key 本身加进去
        preset_lookup[key] = p_card

    for name in detected_names:
        # 尝试在预设库里找这个名字
        # 1. 直接匹配 name
        if name in preset_lookup:
            print(f"[Parser]: 成功为 '{name}' 匹配到预设角色卡。")
            reconstructed_personas.append(preset_lookup[name])
        else:
            # 2. 模糊匹配或未找到
            # 如果没找到，说明用户手写了一个新名字（比如“路人甲”）
            # 这种情况下，我们只能创建一个空壳，TTS 只能用全局兜底音频
            print(f"[Parser]: ⚠️ 警告：未在预设中找到 '{name}'，将使用空白角色卡（音频将使用全局兜底）。")
            reconstructed_personas.append(PersonaCard(name=name, description="Manual Unknown"))

    # 如果列表为空（比如全是旁白），加一个默认的
    if not reconstructed_personas and PRESET_PERSONAS:
        reconstructed_personas.append(list(PRESET_PERSONAS.values())[0])

    return PodcastScript(
        title=topic if topic else "手动修改稿件",
        segments=segments,
        personas=reconstructed_personas,  # <--- 这里现在包含了 voice_base
        metadata={"source": "manual_edit"}
    )
