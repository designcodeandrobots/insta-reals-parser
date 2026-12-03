import csv
import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import fetch_views


class FetchViewsTest(unittest.TestCase):
    def test_cli_exports_dataset_with_encoded_query_parameters(self):
        reel_url = "https://www.instagram.com/reel/example/"
        responses = [
            {"data": {"id": "run-id"}},
            {"data": {"status": "SUCCEEDED", "defaultDatasetId": "dataset-id"}},
            [{"url": reel_url, "videoViewCount": 125, "likesCount": 7}],
        ]

        for token in ("mock-token", "mock+token&x=1"):
            with self.subTest(token=token), TemporaryDirectory() as directory:
                output_path = Path(directory) / "views.csv"
                answers = [token, "example", "10", str(output_path)]
                with patch("builtins.input", side_effect=answers), patch(
                    "fetch_views.time.sleep"
                ), redirect_stdout(io.StringIO()), patch(
                    "fetch_views.urllib.request.urlopen",
                    side_effect=[io.BytesIO(json.dumps(value).encode()) for value in responses],
                ) as urlopen:
                    fetch_views.main()

                launch, status, dataset = [call.args[0] for call in urlopen.call_args_list]
                self.assertEqual(launch.get_method(), "POST")
                self.assertEqual(json.loads(launch.data), {"username": ["example"], "maxItems": 10})
                self.assertEqual(status.get_method(), "GET")
                self.assertIsNone(status.data)
                self.assertEqual(dataset.get_method(), "GET")
                self.assertIsNone(dataset.data)

                launch_url = urlsplit(launch.full_url)
                status_url = urlsplit(status.full_url)
                dataset_url = urlsplit(dataset.full_url)
                self.assertEqual(launch_url.path, "/v2/acts/apify~instagram-reel-scraper/runs")
                self.assertEqual(status_url.path, "/v2/actor-runs/run-id")
                self.assertEqual(dataset_url.path, "/v2/datasets/dataset-id/items")
                self.assertEqual(parse_qs(launch_url.query), {"token": [token]})
                self.assertEqual(parse_qs(status_url.query), {"token": [token]})
                self.assertEqual(parse_qs(dataset_url.query), {"token": [token], "limit": ["10"]})

                with output_path.open(encoding="utf-8", newline="") as output:
                    row, = csv.DictReader(output)
                    self.assertEqual(row["url"], reel_url)
                    self.assertEqual(row["views"], "125")
                    self.assertEqual(row["likes"], "7")
