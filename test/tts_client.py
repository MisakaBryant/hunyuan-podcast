from pathlib import Path

from gradio_client import Client, handle_file

client = Client("http://127.0.0.1:7860/")
prompt_path = Path("/home/misaka/Downloads/file.mp3")
result = client.predict(
        emo_control_method="与音色参考音频相同",
        prompt=handle_file(prompt_path),
        text="Hello!!",
        emo_ref_path=handle_file(prompt_path),
        emo_weight=0.65,
        vec1=0,
        vec2=0,
        vec3=0,
        vec4=0,
        vec5=0,
        vec6=0,
        vec7=0,
        vec8=0,
        emo_text="",
        emo_random=False,
        max_text_tokens_per_segment=120,
        param_16=True,
        param_17=0.8,
        param_18=30,
        param_19=0.8,
        param_20=0,
        param_21=3,
        param_22=10,
        param_23=1500,
        api_name="/gen_single"
)
print(result)