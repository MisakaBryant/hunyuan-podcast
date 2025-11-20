import json
import re
from typing import List, Dict, Any
from personas.models import PersonaCard
from podcast_script_generator.models import ScriptLine


def build_dynamic_system_prompt(personas: List[PersonaCard], emotions: List[str]) -> str:
    """
    构建包含真名和昵称的 System Prompt。
    """
    if not personas:
        return "你是一个播音员..."  # (保持原有的兜底逻辑)

    prompt = (
        "你是一个金牌播客编剧。你需要生成一段多角色对话的播客稿件。\n"
        "你需要先思考，然后给出答案。\n"
        "请严格按照 <think>思考内容</think><answer>答案内容</answer> 的格式输出。\n\n"
        "=== 角色设定 (重要) ===\n"
    )

    speaker_names = []  # 用于 system prompt 的格式约束
    names_context = []  # 用于告诉模型谁是谁

    for card in personas:
        # 1. 构建角色定义
        prompt += f"--- 角色ID: {card.name} ---\n"  # 系统用的ID

        # 注入真名和昵称逻辑
        real_name_str = card.real_name if card.real_name else card.name
        nickname_str = "、".join(card.nicknames) if card.nicknames else "无"

        prompt += f"【设定真名】: {real_name_str}\n"
        prompt += f"【别人怎么叫他/她】: {nickname_str}\n"
        prompt += f"【性格描述】: {card.description}\n\n"

        speaker_names.append(f"'{card.name}'")

        # 收集名字信息用于互相称呼的指令
        names_context.append(f"{card.name} 的真名是 {real_name_str}，大家常叫他 {nickname_str}")

    prompt += "=== 对话规则 ===\n"
    prompt += f"1. **格式约束**：必须严格使用系统ID作为行首标签。例如：'{personas[0].name} (开心): ...'，**不要**用真名作为行首标签。\n"
    prompt += f"2. **称呼自然**：在对话内容中，角色之间要互相称呼真名或昵称，**绝对不要**使用'主持人'、'嘉宾'这种生硬的代称。\n"
    prompt += f"   (参考关系: {'; '.join(names_context)})\n"
    prompt += f"3. **情绪标签**：只能从列表 [{', '.join(emotions)}] 中选择。\n"
    prompt += "4. 对话要极度口语化，包含打断、语气词(呃、那个、哈哈)。\n"
    prompt += "5. answer是完整的一段话,不要有加粗，每一句之间用句号隔开。\n"

    # 打印调试信息
    print(f"[Utils] build_dynamic_system_prompt: 构建的 System Prompt:\n{prompt}\n")

    return prompt


def parse_answer_to_segments(answer_text: str, personas: List[PersonaCard]) -> List[ScriptLine]:
    """
    解析 '角色名 (情绪): ...' 标签
    (已修复：支持全角/半角括号，以及全角/半角冒号)
    """
    segments = []
    if not answer_text:
        return [ScriptLine(speaker="旁白", emotion="平静", text="（模型没有返回有效的回答）")]

    # --- (这是【完美修复】的正则表达式) ---
    # 1. (.+?)   : 角色名 (非贪婪)
    # 2. \s* : 可选空格
    # 3. [（\(]  : 匹配 全角'（' 或 半角'('
    # 4. (.+?)   : 情绪 (非贪婪)
    # 5. [）\)]  : 匹配 全角'）' 或 半角')'
    # 6. \s* : 可选空格
    # 7. [:：]   : 【关键修改】匹配 英文':' 或 中文'：'
    # 8. (.+)    : 对话内容
    pattern = re.compile(r"(.+?)\s*[（\(](.+?)[）\)]\s*[:：](.+)", re.DOTALL)

    lines = answer_text.strip().split('\n')

    for line in lines:
        line = line.strip()
        if not line:
            continue

        match = pattern.match(line)

        if match:
            speaker = match.group(1).strip()
            emotion = match.group(2).strip()
            text = match.group(3).strip("。 ")  # 去除首尾的句号和空格

            if text:
                segments.append(ScriptLine(speaker=speaker, emotion=emotion, text=text))
        else:
            # (如果这一行不匹配，我们现在只警告，而不是添加“旁白”)
            print(f"[Warning] parse_answer_to_segments: 无法解析行 (已跳过): '{line}'")

    return segments


# ---Input Parser---
# 支持多模态输入，
# def parse_input_script(input_text: str) -> List[ScriptLine]:
#     """
def extract_json_from_text(text: str) -> Dict[str, Any]:
    """
    从 LLM 的回复中提取 JSON 对象。
    支持提取 ```json ... ``` 代码块，或者直接查找 {} 内容。
    """
    if not text:
        return {}

    # 1. 尝试寻找 Markdown 代码块
    code_block_pattern = re.search(r'```json\s*(\{.*?})\s*```', text, re.DOTALL)
    if code_block_pattern:
        json_str = code_block_pattern.group(1)
    else:
        # 2. 尝试寻找最外层的 {}
        brace_pattern = re.search(r'\{.*}', text, re.DOTALL)
        if brace_pattern:
            json_str = brace_pattern.group(0)
        else:
            # 3. 实在找不到，尝试直接解析（防止它没写花括号但格式是对的，虽然少见）
            json_str = text

    # 清理常见的非法字符（可选，视模型情况而定）
    json_str = json_str.replace("，", ",")  # 替换中文逗号

    try:
        return json.loads(json_str)
    except json.JSONDecodeError as e:
        print(f"[Utils] JSON 解析失败: {e}\n原文片段: {text[:100]}...")
        return {}
