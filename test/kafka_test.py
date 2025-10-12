import json

from core.config import KAFKA_BOOTSTRAP_SERVERS, KAFKA_TOPIC_TEXT, KAFKA_TOPIC_PARTITION
from kafka import KafkaConsumer, TopicPartition

consumer = KafkaConsumer(
    bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
    auto_offset_reset='latest'
)
consumer.assign([TopicPartition(KAFKA_TOPIC_TEXT, KAFKA_TOPIC_PARTITION)])

for msg in consumer:
    segment = json.loads(msg.value.decode('utf-8'))
    print(segment)