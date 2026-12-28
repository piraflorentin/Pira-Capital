"""Run with: python3 -m unittest discover -s scripts -p 'test_*.py'"""
import unittest

from fetch_history import snapshot


class SnapshotTests(unittest.TestCase):
    def test_yahoo_oldest_first(self):
        rows = [
            {"date": "12/15/2026", "close": "10.5", "volume": "100"},
            {"date": "12/16/2026", "close": "11.5", "volume": "200"},
        ]
        data = snapshot("SPY", rows)
        self.assertEqual(data["asof"], "12/16/2026")
        self.assertEqual(data["rows"], [["12/15/2026", "10.5", "100"],
                                        ["12/16/2026", "11.5", "200"]])

    def test_nasdaq_newest_first(self):
        rows = [
            {"date": "12/16/2026", "close": "$11.50", "volume": "1,200"},
            {"date": "12/15/2026", "close": "$10.50", "volume": "1,100"},
        ]
        data = snapshot("SPY", rows)
        self.assertEqual(data["asof"], "12/16/2026")
        self.assertEqual(data["rows"][0], ["12/15/2026", "10.5", "1100"])


if __name__ == "__main__":
    unittest.main()
