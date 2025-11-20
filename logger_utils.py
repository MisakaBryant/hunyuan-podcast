import sys
import os
import time
import re


class DualLogger:
    """
    日志分流器：将控制台输出同时写入终端和文件。
    类似于 Linux 的 'tee' 命令。
    """

    def __init__(self, filepath):
        self.terminal = sys.stdout
        self.log_file = open(filepath, "a", encoding="utf-8", buffering=1)  # buffering=1 行缓冲

    def write(self, message):
        try:
            self.terminal.write(message)
            self.log_file.write(message)
        except Exception:
            pass  # 防止日志出错导致程序崩

    def flush(self):
        try:
            self.terminal.flush()
            self.log_file.flush()
        except Exception:
            pass

    def close(self):
        self.log_file.close()


def create_session_dir(base_dir="output", topic="untitled"):
    """
    创建一个新的会话文件夹。
    格式: output/20231027_103055_TopicName/
    """
    # 清洗文件名，去除非法字符
    safe_topic = re.sub(r'[^\w\-_]', '_', topic)[:30]
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    folder_name = f"{timestamp}_{safe_topic}"

    full_path = os.path.join(base_dir, folder_name)
    os.makedirs(full_path, exist_ok=True)
    return full_path


class LoggerContext:
    """
    上下文管理器，用于在 `with` 语句中使用。
    进入时重定向 stdout/stderr，退出时恢复。
    """

    def __init__(self, log_dir):
        self.log_path = os.path.join(log_dir, "console_run.log")
        self.logger = None
        self.original_stdout = sys.stdout
        self.original_stderr = sys.stderr

    def __enter__(self):
        print(f"🔴 [Logger]: 开始重定向日志到 {self.log_path}")
        self.logger = DualLogger(self.log_path)
        sys.stdout = self.logger
        sys.stderr = self.logger  # 错误信息也抓取
        return self.log_path

    def __exit__(self, exc_type, exc_val, exc_tb):
        # 恢复标准输出
        sys.stdout = self.original_stdout
        sys.stderr = self.original_stderr
        if self.logger:
            self.logger.close()
        print(f"🟢 [Logger]: 日志重定向结束。")
