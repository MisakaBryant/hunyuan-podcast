import argparse
import json

from openai import OpenAI


# # 实例化一个KafkaProducer示例，用于向Kafka投递消息
# producer = KafkaProducer(value_serializer=lambda v: json.dumps(v).encode('utf-8'),bootstrap_servers='192.168.1.151:9092')
# for x in range(0,10):
#     time.sleep(0.1)  # 每隔0.1秒发送一行数据
#     # 发送数据，topic为'test_data'
#     data = {
#         'name':'lizhiming',
#         'age':1,
#         'sad':345,
#         'sdfss':56
#     }
#     print(data)
#     producer.send('test_data', data)

def main(args):
    client = OpenAI(api_key="EMPTY", base_url="http://localhost:8020/v1")
    print("Type your message (type 'exit' to quit):")
    while True:
        try:
            user_input = input("> ")
            if user_input.strip().lower() == "exit":
                break
            stream = client.chat.completions.create(
                model="Hunyuan-4B-Instruct",
                messages=[{
                    "role": "system",
                    # "content": "/no_think 请你阅读并理解输入文本，要求依据输入文本内容进行扩写或讨论，输出两到四个播客主持人交谈的播客音频。要使多角色间的互动交流自然，精准呈现真人交流方式（如：能够接梗玩梗、立场冲突、激烈交流、愉快或不愉快的访谈等交流场景）。应基于指定主题生成有深度、引发思考的播客音频：打造有深度的播客，基于用户指定的主题，生成内容有深度的播客音频。使播客内容能够助力听众跨越认知和领域门槛，做到有依据、有见地，引发听众的深度思考。要求播客时长在3-30分钟，即文稿的长度在500字到5000字之间，随内容合理波动。请严格按照A:内容。 B:内容的格式输出",
                    "content": "请你阅读并理解输入文本，要求依据输入文本内容进行扩写或讨论，输出两到四个播客主持人交谈的播客音频。要使多角色间的互动交流自然，精准呈现真人交流方式（如：能够接梗玩梗、立场冲突、激烈交流、愉快或不愉快的访谈等交流场景）。应基于指定主题生成有深度、引发思考的播客音频：打造有深度的播客，基于用户指定的主题，生成内容有深度的播客音频。使播客内容能够助力听众跨越认知和领域门槛，做到有依据、有见地，引发听众的深度思考。要求播客时长在3-30分钟，即文稿的长度在500字到5000字之间，随内容合理波动。请严格按照A:内容。 B:内容的格式输出"
                },
                    {"role": "user", "content": user_input}],
                stream=True,
                temperature=0.7,
                top_p=0.9,
                extra_body={"top_k": 20, "repetition_penalty": 1.05, "stop_token_ids": [127960]}
            )
            for chunk in stream:
                if content := chunk.choices[0].delta.content:
                    print(content, end="", flush=True)
            print()  # Newline after response
        except KeyboardInterrupt:
            print("\nExiting.")
            break

if __name__ == "__main__":
    global_parser = argparse.ArgumentParser(description="inference", add_help=True)
    global_parser.add_argument(
        "--model_path",
        type=str,
        default="tencent/Hunyuan-1.8B-Instruct",
        help="model path or model name, e.g., 'Hunyuan-1.8b'",
    )
    main(global_parser.parse_args())