import unittest
from tts_service import *


class MyTestCase(unittest.TestCase):
    def test_something(self):
        emo = [0, 0, 0, 0, 0, 0.02, 0, 0.1]
        result = generate_speech("", emo, "/home/misaka/Downloads/file.mp3")
        self.assertEqual(True, False)  # add assertion here


if __name__ == '__main__':
    unittest.main()
