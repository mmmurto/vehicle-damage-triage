"""Run from repository root: python -m unittest ml.test_predict"""

import json
import unittest
from PIL import Image
from .predict import predict


class PredictionTest(unittest.TestCase):
    def test_serializable(self):
        for size in [(640, 480), (1, 1), (200, 400)]:
            image = Image.new("RGB", size, "gray")
            result = predict(image)
            self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
            self.assertEqual(result["task"], "visible_shattered_glass_pattern")
            self.assertTrue(result["label"])
            self.assertEqual(result, predict(image))
