from dataclasses import dataclass, field
from typing import List

# --- (修改) 导入根目录的 PersonaCard ---
from personas.models import PersonaCard


@dataclass
class ScriptLine:
    """
    定义播客脚本中的“一句话”。
    """
    speaker: str  # 演讲者 (例如: "主持人")
    emotion: str  # 该演讲者说话时的情绪 (例如: "激动")
    text: str     # 该演讲者说的具体文本


@dataclass
class PodcastScript:
    """
    一个完整的播客脚本的结构化数据。
    """
    title: str
    segments: List[ScriptLine]

    # --- (新增) 存储本次生成所使用的角色卡 ---
    personas: List[PersonaCard] = field(default_factory=list)

    metadata: dict = field(default_factory=dict)