# HunYuan Podcast

一个基于AI的自动播客生成系统，能够基于主题生成多人播客对话。系统支持多种主题输入（文字、网址、文件），支持多人物对话生成，通过情感控制实现不同说话风格，并能够自动生成逼真的人声，为用户提供沉浸式的播客体验。

## 环境要求

### 系统依赖

1. **FFmpeg**
   - Windows: 
     ```powershell
     winget install Gyan.FFmpeg
     # 或使用 Scoop
     scoop install ffmpeg
     ```
   - Linux:
     ```bash
     sudo apt update && sudo apt install ffmpeg
     ```
   - macOS:
     ```bash
     brew install ffmpeg
     ```

2. **Python 环境**
   - Python 3.9+
   - 建议使用虚拟环境：
     ```bash
     python -m venv venv
     # Windows
     .\venv\Scripts\activate
     # Linux/macOS
     source venv/bin/activate
     ```

### Python 依赖安装

```bash
pip install -r requirements.txt
```

### 外部服务依赖

1. **Kafka**
   - 安装指南：[Apache Kafka Quickstart](https://kafka.apache.org/quickstart)
   - 确保Kafka服务器正在运行，并配置以下环境变量：
     - `KAFKA_BOOTSTRAP_SERVERS`：Kafka服务器地址
     - `KAFKA_TOPIC_TEXT`：文本主题名称
     - `KAFKA_TOPIC_PARTITION`：分区编号

2. **vLLM服务**
   - 项目地址：[vLLM GitHub](https://github.com/vllm-project/vllm)
   - 基础安装：
     - 检查gpu支持
       ```bash
       nvidia-smi
       ```

       此处显示的cuda版本是最高支持的版本
      - 安装anaconda或miniconda

     - 创建新的虚拟环境
       ```bash
       conda create -n vllm python==3.10
       ```

     - 安装cuda toolkit，版本请参考vllm文档中指定的版本 [GPU - vLLM 文档](https://docs.vllm.com.cn/en/latest/getting_started/installation/gpu.html#nvidia-cuda) ，当前为12.8

     - 安装cuda对应版本的pytorch [Get Started](https://pytorch.org/get-started/locally/)
   - 详细部署指南请参考vLLM官方文档
   - 配置环境变量：`VLLM_SERVICE_URL`

3. **IndexTTS服务**
   - 项目地址：[IndexTTS GitHub](https://github.com/index-tts/index-tts.git)
   - 语音合成服务
   - 配置环境变量：`TTS_SERVICE_URL`

## 配置说明

1. 创建`.env`文件并配置以下环境变量：
   ```env
   KAFKA_BOOTSTRAP_SERVERS=localhost:9092
   KAFKA_TOPIC_TEXT=your_text_topic
   KAFKA_TOPIC_PARTITION=0
   VLLM_SERVICE_URL=http://localhost:8000
   TTS_SERVICE_URL=http://localhost:7860
   ```

## 目录结构

```
hunyuan-podcast/
├── voice/         # 播客音色音频文件
├── core/          # 核心配置和服务
├── dao/           # 数据访问层
├── dto/           # 数据传输对象
├── model/         # 数据模型
├── service/       # 业务逻辑层
├── test/          # 测试文件
├── utils/         # 工具函数
└── main.py        # 应用入口
```

## 运行应用

```bash
python main.py
```

服务将在 http://localhost:8000 启动，可通过浏览器访问。

## 注意事项

- 确保在启动应用前，所有依赖的外部服务（Kafka、vLLM、IndexTTS）均已正确配置并运行
- 首次运行时会自动创建必要的目录（output、uploads等）
- 请确保系统有足够的磁盘空间用于存储生成的音频文件