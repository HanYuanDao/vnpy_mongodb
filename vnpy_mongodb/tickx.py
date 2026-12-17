"""将新期 tickX 的 CTP 行情转换为 vn.py TickData。"""
from datetime import datetime
from sys import float_info

from bson import ObjectId
from pymongo import MongoClient
from pymongo.collection import Collection

from vnpy.trader.constant import Exchange, Interval
from vnpy.trader.database import BaseDatabase, BarOverview, TickOverview, DB_TZ
from vnpy.trader.object import BarData, TickData
from vnpy.trader.setting import SETTINGS


class TickXDatabase(BaseDatabase):
    """只读访问 xinqi.tickX，不初始化 vn.py 的行情表和索引。"""

    def __init__(self) -> None:
        self.client: MongoClient = MongoClient(
            host=SETTINGS["database.host"],
            port=SETTINGS["database.port"],
            username=SETTINGS["database.user"] or None,
            password=SETTINGS["database.password"] or None,
        )
        self.tick_collection: Collection = self.client["xinqi"]["tickX"]

    def load_tick_data(
        self,
        symbol: str,
        exchange: Exchange,
        start: datetime,
        end: datetime
    ) -> list[TickData]:
        """按交易日取数，按毫秒精确截取闭区间。"""
        start = start.astimezone(DB_TZ)
        end = end.astimezone(DB_TZ)
        query: dict = {
            "instrumentID": symbol,
            "tradingDay": {"$gte": start.strftime("%Y%m%d"), "$lte": end.strftime("%Y%m%d")}
        }
        # 同一天的窄区间先在服务端过滤，兼容 CTP 时间末尾的空字符。
        if start.date() == end.date():
            query["updateTime"] = {"$gte": start.strftime("%H:%M:%S"), "$lte": end.strftime("%H:%M:%S") + "\x00"}

        rows: list[tuple[datetime, ObjectId, TickData]] = []
        for d in self.tick_collection.find(query):
            clock: str = d["updateTime"].rstrip("\x00")
            dt: datetime = datetime.strptime(f"{d['tradingDay']} {clock}", "%Y%m%d %H:%M:%S")
            dt = dt.replace(microsecond=int(d["updateMillisec"]) * 1000, tzinfo=DB_TZ)
            if start <= dt <= end:
                rows.append((dt, d["_id"], _to_tick(d, exchange, dt)))

        # 同毫秒的多条快照全部保留，按 _id 确保重复回测的回放顺序一致。
        rows.sort()
        return [tick for _, _, tick in rows]

    def load_bar_data(
        self,
        symbol: str,
        exchange: Exchange,
        interval: Interval,
        start: datetime,
        end: datetime
    ) -> list[BarData]:
        """tickX 不存储 K 线。"""
        return []

    def get_bar_overview(self) -> list[BarOverview]:
        return []

    def get_tick_overview(self) -> list[TickOverview]:
        """没有预先生成的概览，避免打开界面时全表扫描。"""
        return []

    def save_tick_data(self, ticks: list[TickData], stream: bool = False) -> bool:
        raise PermissionError("xinqi.tickX 仅支持只读查询，不能保存 Tick")

    def save_bar_data(self, bars: list[BarData], stream: bool = False) -> bool:
        raise PermissionError("xinqi.tickX 仅支持只读查询，不能保存 K 线")

    def delete_tick_data(self, symbol: str, exchange: Exchange) -> int:
        raise PermissionError("xinqi.tickX 仅支持只读查询，不能删除 Tick")

    def delete_bar_data(self, symbol: str, exchange: Exchange, interval: Interval) -> int:
        raise PermissionError("xinqi.tickX 仅支持只读查询，不能删除 K 线")


def _price(value: float) -> float:
    """与 VTP 网关一致，CTP 用浮点最大值表示无报价。"""
    return 0 if value == float_info.max else value


def _to_tick(d: dict, exchange: Exchange, dt: datetime) -> TickData:
    """只映射 TickData 支持的字段，交易所缺失时使用调用方传入的值。"""
    exchange_id: str = (d.get("exchangeID") or "").strip(" \x00")
    tick: TickData = TickData(
        gateway_name="DB",
        symbol=d["instrumentID"],
        exchange=Exchange(exchange_id) if exchange_id else exchange,
        datetime=dt,
        volume=d.get("volume", 0),
        turnover=d.get("turnover", 0),
        open_interest=d.get("openInterest", 0),
        last_price=_price(d["lastPrice"]),
        limit_up=_price(d.get("upperLimitPrice", 0)),
        limit_down=_price(d.get("lowerLimitPrice", 0)),
        open_price=_price(d.get("openPrice", 0)),
        high_price=_price(d.get("highestPrice", 0)),
        low_price=_price(d.get("lowestPrice", 0)),
        pre_close=_price(d.get("preClosePrice", 0)),
    )
    for level in range(1, 6):
        for side in ("bid", "ask"):
            setattr(tick, f"{side}_price_{level}", _price(d.get(f"{side}Price{level}", 0)))
            setattr(tick, f"{side}_volume_{level}", d.get(f"{side}Volume{level}", 0))

    # XinQiCtaTemplate 按交易日判断跨日，不直接使用夜盘的自然日。
    setattr(tick, "tradDay", d["tradingDay"])
    return tick
