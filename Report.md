# AI 播客自动化工作流 (AI Podcast Automation Workflow)

**版本**: 2.2 **日期**: 2025年11月20日

## 1. 项目概述 (Project Overview)

本项目是一个高度模块化、可扩展的 AI 播客生成系统。旨在通过全自动化的工作流，从单一主题或参考资料出发，生成具有深度、多角色互动、音效完整的专业级播客内容。

**核心理念：**

- **深度内容 (Deep Insight):** 不只是简单的问答，而是通过多模态输入（PDF/Web）和思维链（CoT）生成具有事实依据的深度对话。
- **高度拟人 (Personas):** 引入“酒馆角色卡”系统，支持自定义人设、性格和声线，实现真实的角色扮演。
- **专业制作 (Production Ready):** 自动处理开场白 (Intro)、结束语 (Outro)、背景音乐和响度统一，输出即为成品。
- **模块化架构 (Modular Architecture):** 采用 Provider/Adapter 模式，轻松替换 LLM、TTS 或其他组件。

## 2. 系统架构 (System Architecture)

系统分为四个核心模块，通过统一的 WebUI 进行编排。

### 2.1 模块划分

1. **`podcast_script_generator` (稿件生成器)**
   - **职责**: 处理多模态输入，调用 LLM 生成结构化对话脚本。
   - **核心**: 支持角色卡 (Personas)、情绪标记、深度分析指令。
2. **`podcast_audio_producer` (音频生成器)**
   - **职责**: 将脚本转换为高质量语音。
   - **核心**: 支持分段合成、角色声线匹配、情感控制、背景音乐混音。
3. **`podcast_video_assembler` (视频组装器)**
   - **职责**: 将音频与封面、字幕合并为视频。
   - **核心**: 自动生成 SRT 字幕，FFmpeg 渲染。
4. **WebUI (Gradio)**
   - **职责**: 提供交互界面，管理状态流转。

### 2.2 设计模式

- **策略模式 (Strategy Pattern):** 用于 `ScriptGenerator`, `AudioGenerator`, `VideoGenerator`。控制器持有抽象接口，具体实现（如 Hunyuan, IndexTTS）可在运行时动态切换。
- **适配器模式 (Adapter Pattern):** `HunyuanProvider`, `IndexTTSProvider` 等类将具体引擎的 API 转换为系统通用的接口。
- **依赖注入 (Dependency Injection):** MCP 工具（搜索、解析器）和角色卡通过参数注入到生成器中，而非硬编码。

## 3. 核心功能详解 (Key Features)

### 3.1 多模态输入与深度生成 (Multi-modal RAG)

- **InputProcessor**: 支持解析 PDF, Word (Docx), TXT, Markdown 文件以及 URL 链接。
- **上下文管理**: 自动计算 Token，智能截断过长资料，保留关键信息。
- **深度 Prompt**: 强制模型基于参考资料进行事实核查和逻辑推演，拒绝空泛内容。

### 3.2 角色卡系统 (Personas & Tavern)

- **定义**: 每个角色包含 `name` (姓名), `description` (人设Prompt), `voice_presets` (声线映射)。
- **动态 Prompt**: 系统根据选定的角色动态构建 System Prompt，强制 LLM 输出 `角色 (情绪): 内容` 格式。
- **预设与自定义**: 内置多种预设（如“深度访谈”、“激烈辩论”），同时支持在 UI 中实时编辑角色。

### 3.3 完整的节目结构 (Structure)

- **Intro/Outro**: 独立生成开场白和结束语，根据节目类型（访谈/说书）自动切换模板。
- **分段合成**: 音频生成阶段逐句处理，精确匹配每个角色的声线和当前情绪。
- **后处理**: 自动添加片头片尾音乐，并对人声进行响度标准化 (Normalization)。

### 3.4 MCP 工具集成 (Model Context Protocol)

- **Web Search**: 集成博查 (Bocha) API，提供实时联网搜索能力。
- **Web Parser**: 集成 SMMRY 或自定义解析器，对搜索结果进行深度阅读和摘要。

## 4. 运行环境与部署 (Environment & Deployment)

本项目采用 **单机私有化部署** 方案，充分利用本地算力。

### 4.1 硬件配置 (Hardware)

- **GPU 0 (NVIDIA GeForce RTX 5060 Ti 16GB):**
  - 部署 **Hunyuan-1.8B-Instruct** (或 4B) 大语言模型。
  - 负责所有文本生成、逻辑推理和角色扮演任务。
- **GPU 1 (NVIDIA GeForce RTX 4070 Super):**
  - 部署 **Index-TTS** 模型。
  - 负责所有语音合成任务。
- **CPU/RAM:** 负责 WebUI, FFmpeg 渲染及数据处理。

### 4.2 软件栈 (Software Stack)

- **Python:** 3.10+ (使用 `uv` 进行环境管理)
- **WebUI:** Gradio 5.x
- **LLM 推理:** Transformers, Accelerate (支持 `device_map="auto"` 或指定设备)
- **TTS 推理:** Index-TTS (自定义 PyTorch 实现)
- **音频处理:** Pydub, Scipy
- **视频处理:** FFmpeg (系统级依赖)
- **文档解析:** PyMuPDF, Python-docx, BeautifulSoup4

### 4.3 模型路径

- LLM: `podcast_script_generator/models/Hunyuan-1.8B-Instruct`
- TTS: `checkpoints/` (包含 IndexTTS 权重)

## 5. 扩展指南 (Extension Guide)

### 添加新的 LLM

1. 在 `podcast_script_generator/providers/` 下新建 `my_model.py`。
2. 继承 `BaseLLMProvider` 并实现 `generate_script`。
3. 在 `webui.py` 的 `llm_provider_map` 中注册。

### 添加新的 TTS

1. 在 `podcast_audio_producer/providers/` 下新建 `my_tts.py`。
2. 继承 `BaseTTSProvider` 并实现 `generate_audio`。
3. 在 `webui.py` 的 `audio_provider_map` 中注册。