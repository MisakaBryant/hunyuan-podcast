import json
from typing import List, Dict, Any

# --- (修改) 导入根目录的 PersonaCard ---
from podcast_script_generator.providers.base import BaseLLMProvider
from podcast_script_generator.models import PodcastScript, ScriptLine
from personas.models import PersonaCard
from podcast_script_generator.providers.utils import extract_json_from_text
from templates import PODCAST_STRUCTURE_TEMPLATES, WORKFLOW_TEMPLATES


class ScriptGenerator:
    """
    (已重构：现在管理并注入 MCP 工具池)
    """

    def __init__(self,
                 providers: Dict[str, BaseLLMProvider],
                 default_provider_key: str,
                 tool_pool: Dict[str, Any]):
        """
        (此函数保持不变)
        """
        if not providers:
            raise ValueError("必须至少提供一个 Provider")
        if default_provider_key not in providers:
            raise ValueError(f"默认 key '{default_provider_key}' 在 providers 字典中不存在")

        self.providers = providers
        self.active_provider_key = default_provider_key
        self.active_provider = self.providers[default_provider_key]
        self.tool_pool = tool_pool
        self.selected_tool_keys: List[str] = []

        print(f"[ScriptGenerator]: 初始化完毕。可用 Providers: {list(self.providers.keys())}")
        print(f"[ScriptGenerator]: 可用工具 (Tool Pool): {list(self.tool_pool.keys())}")
        print(f"[ScriptGenerator]: 默认 Provider: {self.active_provider_key}")

    def set_mcp_tools(self, tool_keys: List[str]):
        """(此方法保持不变)"""
        print(f"[ScriptGenerator]: MCP 工具选择已更新为 {tool_keys}")
        self.selected_tool_keys = tool_keys

    def switch_provider(self, provider_key: str) -> bool:
        """(此方法保持不变)"""
        if provider_key not in self.providers:
            print(f"[ScriptGenerator]: 切换失败。未知的 Provider key: {provider_key}")
            return False
        self.active_provider_key = provider_key
        self.active_provider = self.providers[provider_key]
        print(f"[ScriptGenerator]: Provider 已切换为 {self.active_provider_key}")
        return True

    def get_available_providers(self) -> List[str]:
        """(此方法保持不变)"""
        return list(self.providers.keys())

    def get_available_tools(self) -> List[str]:
        """(此方法保持不变)"""
        return list(self.tool_pool.keys())

    def create_podcast_script(self,
                              topic: str,
                              user_prompt: str,
                              personas: List[PersonaCard],
                              emotions: List[str],
                              reference_text: str = "",
                              podcast_type: str = "通用/闲聊 (General)",
                              skip_intro: bool = False,
                              skip_outro: bool = False,
                              output_dir: str = None
                              ) -> PodcastScript:
        """
        生成完整的播客脚本。
        :param topic:
        :param user_prompt:
        :param personas:
        :param emotions:
        :param reference_text:
        :param podcast_type:
        :param skip_intro:
        :param skip_outro:
        :return:
        """

        """
        执行 4 步生成流：Intro -> Outline -> Body (Context Aware) -> Outro
        """
        print(f"[ScriptGenerator]: 🚀 开始生成 '{podcast_type}' 类型的播客...")

        # 0. 准备基础数据
        injected_tools = {k: self.tool_pool[k] for k in self.selected_tool_keys if k in self.tool_pool}
        host_persona = personas[0] if personas else PersonaCard(name="主持人", description="默认主持人")
        guest_names = ", ".join([p.name for p in personas[1:]]) if len(personas) > 1 else "嘉宾"
        structure_template = PODCAST_STRUCTURE_TEMPLATES.get(podcast_type,
                                                             PODCAST_STRUCTURE_TEMPLATES["通用/闲聊 (General)"])

        context_vars = {
            "host_name": host_persona.name,
            "host_real_name": host_persona.real_name if host_persona.real_name else host_persona.name,  # 新增
            "guest_names": guest_names,
            "guest_real_names": ", ".join([p.real_name for p in personas[1:]]),  # 新增
            "topic": topic
        }

        final_segments = []

        # ==========================================
        # Step 1: 生成开头 (Intro)
        # ==========================================
        intro_text = ""
        if not skip_intro:
            print("[ScriptGenerator]: 1️⃣ 正在生成开场白 (Intro)...")
            intro_sys = "你是一个专业的播客内容创作者。"
            intro_user = structure_template["intro_prompt"].format(**context_vars)

            # DEBUG
            print(f"[ScriptGenerator]: Intro System Prompt:\n{intro_sys}\n")
            # 使用 generate_monologue 生成单段文本
            intro_text = self.active_provider.generate_monologue(intro_sys, intro_user)

            # 将 Intro 加入最终列表
            final_segments.append(ScriptLine(speaker=host_persona.name, emotion="热情", text=intro_text))

        # ==========================================
        # Step 2: 生成大纲 (Outline)
        # ==========================================
        print("[ScriptGenerator]: 2️⃣ 正在策划访谈大纲 (Outline)...")
        outline_sys = WORKFLOW_TEMPLATES["outline_gen"]  # 来自 templates.py
        # 将参考资料也喂给大纲生成，防止大纲瞎编
        outline_user = f"主题：{topic}\n"
        if reference_text:
            outline_user += f"参考资料摘要：{reference_text[:1000]}...\n"  # 截取一部分避免过长
        outline_user += "请生成 JSON 格式的大纲。"

        # 复用 generate_monologue 来获取大纲文本 (因为它返回 raw string)
        raw_outline_text = self.active_provider.generate_monologue(outline_sys, outline_user)
        outline_json = extract_json_from_text(raw_outline_text)

        print(f"[ScriptGenerator]: 大纲生成完毕，包含 {len(outline_json.get('outline', []))} 个环节。")

        # ==========================================
        # Step 3: 生成正文 (Main Body) - 注入上下文
        # ==========================================
        print("[ScriptGenerator]: 3️⃣ 正在生成正文对话 (Main Body)...")

        # --- 构建“防重复” + “上下文”的超级 Prompt ---
        # 如果有 Intro，必须明确告知模型 Intro 已经发生过了
        context_instruction = ""
        if not skip_intro:
            context_instruction = (
                f"【重要上下文】：播客的开场白（Intro）**已经**由主持人 {host_persona.name} 说完了，"
                f"并介绍了嘉宾 {guest_names}。\n"
                "1. **绝对禁止**再次打招呼（如“大家好”、“欢迎收听”）。\n"
                "2. **绝对禁止**再次介绍嘉宾。\n"
                "3. 请直接根据大纲的第一个环节开始实质性对话。\n"
            )
        else:
            context_instruction = "请直接开始对话。\n"

        # 组合大纲信息
        outline_str = json.dumps(outline_json, ensure_ascii=False, indent=2)

        # 如果嘉宾为空，则不是访谈
        if len(personas) <= 1:
            full_body_prompt = (
                f"【当前上下文状态】\n"
                f"1. 开场白（Intro）已经由主持人 {host_persona.name} 说完了。\n"
                f"2. 这是一个**单人主讲**的节目，没有嘉宾。\n"
                f"3. 现在请你生成**正文内容**的逐字稿。\n\n"

                f"【内容大纲】：\n{outline_str}\n\n"
                f"【用户额外要求】：{user_prompt}\n\n"

                f"【⚠️ 格式绝对禁忌 (违反会报错) ⚠️】：\n"
                f"❌ 绝对禁止虚构嘉宾或观众进行对话。\n"
                f"❌ 绝对禁止以冒号开头 (例如 ': 接下来...')。\n"
                f"❌ 绝对禁止省略说话人名字。\n"
                f"❌ 绝对禁止输出 '<answer>' 标签。\n\n"

                f"【✅ 必须遵守的格式】：\n"
                f"1. 必须严格保持单人独白形式。\n"
                f"2. **每一行**都必须是：**{host_persona.name} (情绪): 内容**\n"
                f"3. 为了语音合成自然，请将长篇大论拆分成多个短段落，**每一段**开头都要写上角色名。\n"
                f"4. **第一句话**必须明确写出角色名，例如 '**{host_persona.name} (认真): 刚才我们提到了...**'。\n\n"

                "请开始生成正文脚本："
            )
        else:
            context_instruction = ""
            if not skip_intro:
                context_instruction = (
                    f"【当前上下文状态】\n"
                    f"1. 开场白（Intro）已经由主持人 {host_persona.name} 说完了，嘉宾 {guest_names} 也介绍过了。\n"
                    f"2. **绝对禁止**再次打招呼（如“大家好”）。\n"
                    f"3. **绝对禁止**再次介绍嘉宾。\n"
                )
            else:
                context_instruction = "请直接开始对话。\n"

            # 【重要】这里必须是一个 f-string 字符串，不能是元组！
            full_body_prompt = (
                f"{context_instruction}\n"
                f"【访谈大纲】：\n{outline_str}\n\n"
                f"【用户额外要求】：{user_prompt}\n\n"

                f"【⚠️ 格式绝对禁忌】\n"
                f"❌ 禁止以冒号开头 (例如 ': 大家好')。\n"
                f"❌ 禁止省略说话人名字。\n\n"

                f"【✅ 必须遵守的格式】\n"
                f"1. **每一行**必须是：**角色名 (情绪): 对话内容**\n"
                f"2. **第一句话**必须写出名字：**{host_persona.name} (热情): 老李，最近...**\n"
                f"3. 即使是接话，也要写名字！\n\n"

                "请开始生成正文脚本："
            )

        # 调用 Provider 的 generate_script (它会处理 ScriptLine 的解析)
        main_script = self.active_provider.generate_script(
            topic,
            full_body_prompt,  # 替换原始的 user_prompt
            injected_tools,
            personas,
            emotions,
            reference_text
        )

        final_segments.extend(main_script.segments)

        # ==========================================
        # Step 4: 生成结尾 (Outro)
        # ==========================================
        if not skip_outro:
            print("[ScriptGenerator]: 4️⃣ 正在生成结束语 (Outro)...")
            outro_sys = "你是一个专业的播客内容创作者。"
            outro_user = structure_template["outro_prompt"].format(**context_vars)
            # DEBUG PRINT
            print(f"[ScriptGenerator]: Outro System Prompt:\n{outro_sys}\n")

            outro_text = self.active_provider.generate_monologue(outro_sys, outro_user)
            final_segments.append(ScriptLine(speaker=host_persona.name, emotion="感激", text=outro_text))

        main_script.segments = final_segments

        # 可以把大纲保存到 metadata 里，方便前端查看
        if outline_json:
            main_script.metadata["outline"] = outline_json

        if output_dir:
            # 确保目录存在
            import os
            os.makedirs(output_dir, exist_ok=True)

            # 保存 script.json
            json_path = os.path.join(output_dir, "script.json")

            # 将 PodcastScript 对象转为 dict (这里假设你有 to_dict 方法或手动转换)
            # 简单方式：
            script_data = {
                "title": topic,
                "type": podcast_type,
                "segments": [{"speaker": s.speaker, "emotion": s.emotion, "text": s.text} for s in final_segments],
                "personas": [p.name for p in personas],
                "reference": reference_text[:500] + "...",  # 仅存摘要
                "metadata": main_script.metadata
            }

            try:
                with open(json_path, 'w', encoding='utf-8') as f:
                    json.dump(script_data, f, ensure_ascii=False, indent=4)
                print(f"[ScriptGenerator]: ✅ 脚本文件已保存至: {json_path}")
            except Exception as e:
                print(f"[ScriptGenerator]: ⚠️ 保存 JSON 失败: {e}")

        print(f"[ScriptGenerator]: ✅ 全流程完成。总片段数: {len(final_segments)}")
        return main_script
