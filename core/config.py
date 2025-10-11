# TTS Service配置
TTS_SERVICE_URL = "http://127.0.0.1:7860/"

# VLLM Service配置
VLLM_SERVICE_URL = "http://127.0.0.1:8020/v1/chat/completions"
VLLM_SYS_PROMPT = ("你现在是一位撰稿人，提供播客稿，要使多角色间的互动交流自然，精准呈现真人交流方式（如：能够接梗玩梗、立场冲突、激烈交流、愉快或不愉快的"
                   "访谈等交流场景）。应基于指定主题生成有深度、引发思考的播客音频：打造有深度的播客，基于用户指定的主题，生成内容有深度的播客"
                   "音频。使播客内容能够助力听众跨越认知和领域门槛，做到有依据、有见地，引发听众的深度思考。")

# Kafka配置
KAFKA_BOOTSTRAP_SERVERS = ['192.168.1.151:9092']
KAFKA_TOPIC_TEXT = 'podcast_text'
KAFKA_TOPIC_PARTITION = 0

# 数据库配置
DATABASE_URL = "sqlite:///podcast.db"