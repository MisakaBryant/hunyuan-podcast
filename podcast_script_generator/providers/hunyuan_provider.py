import re
from typing import List, Dict, Any

# 使用绝对路径导入
from podcast_script_generator.providers.base import BaseLLMProvider
from podcast_script_generator.models import PodcastScript, ScriptLine
from podcast_script_generator.engine import PodcastGenerator
from personas.models import PersonaCard
# --- (新增) 导入共享工具 ---
from podcast_script_generator.providers.utils import parse_answer_to_segments


class HunyuanProvider(BaseLLMProvider):
    """
    (已重构：这是一个纯粹的适配器)
    """

    def __init__(self, model_name_or_path: str = "models/Hunyuan-1.8B-Instruct"):
        """
        (此函数保持不变)
        """
        print("✅ [HunyuanProvider]: 正在初始化...")
        try:
            self.generator = PodcastGenerator(
                model_name_or_path=model_name_or_path
            )
            print("   [HunyuanProvider]: PodcastGenerator (模型) 已初始化。")
        except Exception as e:
            print(f"❌ [HunyuanProvider]: 初始化 PodcastGenerator 失败: {e}")
            raise
        print("✅ [HunyuanProvider]: 初始化完毕。")

    # --- (已删除) _parse_answer_to_segments 方法 ---

    def generate_script(self,
                        topic: str,
                        user_prompt: str,
                        tools: Dict[str, Any],
                        personas: List[PersonaCard],
                        emotions: List[str],
                        reference_text: str = ""  # <-- (新增)
                        ) -> PodcastScript:
        """
        (已重构：接收 personas/emotions 并传递)
        """
        print(f"🚀 [HunyuanProvider]: 正在生成脚本，主题：{topic}")

        search_tool = tools.get("web_search")
        parser_tool = tools.get("web_parser")

        try:
            result_dict = self.generator.generate_podcast(
                broadcast_title=topic,
                user_prompt=user_prompt,
                personas=personas,
                emotions=emotions,
                reference_text=reference_text,
                search_provider=search_tool,
                parser_provider=parser_tool
            )
        except Exception as e:
            print(f"❌ [HunyuanProvider]: 调用 PodcastGenerator 时出错: {e}")
            return PodcastScript(
                title=topic,
                segments=[ScriptLine(speaker="错误", emotion="悲伤", text=f"模型生成失败: {e}")]
            )

        print(f"    [HunyuanProvider]: 思考... {result_dict.get('thinking', 'N/A')}")
        print(f"    [HunyuanProvider]: 回答... {result_dict.get('answer', 'N/A')[:50]}...")

        title = result_dict.get("title", topic)
        answer_text = result_dict.get("answer", "")

        # --- (修改) 调用共享的 utils 函数 ---
        segments = parse_answer_to_segments(answer_text, personas)
        print("✅ [HunyuanProvider]: 脚本解析完毕！")

        return PodcastScript(
            title=title,
            segments=segments,
            personas=personas,
            metadata={
                "model_key": "hunyuan-local",
                "topic": topic,
                "thinking": result_dict.get('thinking', '')
            }
        )

    def generate_monologue(self, system_prompt: str, user_prompt: str) -> str:
        try:
            return self.generator.generate_text(system_prompt, user_prompt)
        except Exception as e:
            print(f"❌ [HunyuanProvider]: 生成独白失败: {e}")
            return f"(生成失败: {e})"
