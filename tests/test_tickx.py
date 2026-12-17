from datetime import datetime, timedelta
from sys import float_info
from unittest import TestCase
from unittest.mock import patch

from bson import ObjectId

from vnpy.trader.constant import Exchange, Interval
from vnpy.trader.database import DB_TZ
from vnpy_mongodb import Database


class TickXTest(TestCase):
    def setUp(self) -> None:
        with patch("vnpy_mongodb.tickx.MongoClient") as client:
            self.db = Database()
        client.return_value.__getitem__.assert_called_once_with("xinqi")
        self.database = client.return_value.__getitem__.return_value
        self.database.__getitem__.assert_called_once_with("tickX")
        self.collection = self.database.__getitem__.return_value
        self.collection.create_index.assert_not_called()
        self.start = datetime(2023, 6, 5, 21, 0, 0, 5000, tzinfo=DB_TZ)
        self.doc = {
            "_id": ObjectId(), "instrumentID": "au2312", "exchangeID": "",
            "tradingDay": "20230605", "actionDay": "20230602",
            "updateTime": "21:00:00\x00", "updateMillisec": 5, "lastPrice": 452.88,
            "volume": 10, "turnover": 4500, "openInterest": 24,
            "openPrice": 450, "highestPrice": 455, "lowestPrice": 448,
            "preClosePrice": 449, "upperLimitPrice": 490, "lowerLimitPrice": 410,
            "bidPrice1": 452.86, "bidVolume1": 9, "askPrice5": 453, "askVolume5": 2,
            "bidPrice5": float_info.max, "averagePrice": 451
        }

    def test_tick_fields_and_trading_day(self) -> None:
        self.collection.find.return_value = [self.doc]
        tick, = self.db.load_tick_data("au2312", Exchange.SHFE, self.start, self.start)
        self.collection.find.assert_called_once_with({
            "instrumentID": "au2312",
            "tradingDay": {"$gte": "20230605", "$lte": "20230605"},
            "updateTime": {"$gte": "21:00:00", "$lte": "21:00:00\x00"}
        })
        self.assertEqual((tick.vt_symbol, tick.datetime, tick.tradDay), ("au2312.SHFE", self.start, "20230605"))
        self.assertEqual((tick.volume, tick.turnover, tick.open_interest), (10, 4500, 24))
        self.assertEqual((tick.last_price, tick.open_price, tick.high_price, tick.low_price), (452.88, 450, 455, 448))
        self.assertEqual((tick.pre_close, tick.limit_up, tick.limit_down), (449, 490, 410))
        self.assertEqual((tick.bid_price_1, tick.bid_volume_1, tick.bid_price_5), (452.86, 9, 0))
        self.assertEqual((tick.ask_price_5, tick.ask_volume_5), (453, 2))

    def test_boundaries_sort_and_preserve_same_millisecond(self) -> None:
        self.collection.find.return_value = [
            dict(self.doc, _id=ObjectId(), tradingDay="20230606", updateTime="21:00:00", lastPrice=454),
            dict(self.doc, _id=ObjectId(), exchangeID="SHFE", lastPrice=453),
            self.doc,
            dict(self.doc, _id=ObjectId(), updateMillisec=4),
            dict(self.doc, _id=ObjectId(), tradingDay="20230606", updateMillisec=6),
        ]
        ticks = self.db.load_tick_data("au2312", Exchange.DCE, self.start, self.start + timedelta(days=1))
        self.assertEqual([t.last_price for t in ticks], [452.88, 453, 454])
        self.assertEqual(ticks[1].exchange, Exchange.SHFE)
        self.assertEqual(ticks[-1].datetime, self.start + timedelta(days=1))

    def test_no_fallback_to_standard_collections(self) -> None:
        self.collection.find.return_value = []
        self.assertEqual(self.db.load_tick_data("au2312", Exchange.SHFE, self.start, self.start), [])
        self.assertEqual(self.db.load_bar_data("au2312", Exchange.SHFE, Interval.MINUTE, self.start, self.start), [])
        self.assertEqual(self.db.get_tick_overview(), [])
        self.assertEqual(self.db.get_bar_overview(), [])
        self.db.client.__getitem__.assert_called_once_with("xinqi")
        self.database.__getitem__.assert_called_once_with("tickX")

    def test_read_only(self) -> None:
        with self.assertRaises(PermissionError):
            self.db.save_tick_data([])
        with self.assertRaises(PermissionError):
            self.db.save_bar_data([])
        with self.assertRaises(PermissionError):
            self.db.delete_tick_data("au2312", Exchange.SHFE)
        with self.assertRaises(PermissionError):
            self.db.delete_bar_data("au2312", Exchange.SHFE, Interval.MINUTE)
        self.assertFalse(self.collection.method_calls)
