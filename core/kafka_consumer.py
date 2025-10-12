import asyncio
import json

from kafka import KafkaConsumer, TopicPartition

from core.config import KAFKA_BOOTSTRAP_SERVERS, KAFKA_TOPIC_TEXT, KAFKA_TOPIC_PARTITION

audio_queue: asyncio.Queue = asyncio.Queue()

def _kafka_consumer_thread(loop: asyncio.AbstractEventLoop) -> None:
    """
    后台线程：持续 poll Kafka → 解析 → 丢进异步队列
    """
    consumer = KafkaConsumer(
        bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
        auto_offset_reset='latest',
        enable_auto_commit=True,
        group_id='tts-group'
    )
    consumer.assign([TopicPartition(KAFKA_TOPIC_TEXT, KAFKA_TOPIC_PARTITION)])

    for msg in consumer:                       # 阻塞没关系，在线程里
        try:
            segment = json.loads(msg.value.decode('utf-8'))
            asyncio.run_coroutine_threadsafe(audio_queue.put(segment), loop)
        except Exception as e:
            print('[kafka thread] drop bad msg:', e)