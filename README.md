# VeighNa框架的MongoDB数据库接口

<p align="center">
  <img src ="https://vnpy.oss-cn-shanghai.aliyuncs.com/vnpy-logo.png"/>
</p>

<p align="center">
    <img src ="https://img.shields.io/badge/version-1.1.0-blueviolet.svg"/>
    <img src ="https://img.shields.io/badge/platform-windows|linux|macos-yellow.svg"/>
    <img src ="https://img.shields.io/badge/python-3.10|3.11|3.12|3.13-blue.svg" />
</p>

## 说明

基于pymongo 4.11.3 开发的MongoDB数据库接口。

新期版本的 `vnpy_mongodb.Database` 只读访问 `xinqi.tickX`。CTA 回测请选择 `tick` 周期。
按 `instrumentID` 和 `tradingDay` 查询，使用交易日和行情时分秒、毫秒构造时间，
不使用 `actionDay`。数据库按时钟升序返回，同毫秒的记录按 `_id` 排序，不去重。
CTA 回测及策略预热在撮合前按交易日依次回放 21:00–次日 02:30、09:00–11:30、13:00–15:15，
只保留这些闭区间内的 Tick。跨午夜时 `tick.datetime` 的日期仍是交易日，时钟从 23 点回到 0 点。
不读取原有 K 线或概览表，不创建索引，保存和删除请求会抛出 `PermissionError`。

## 使用

在VeighNa中使用MongoDB时，需要在全局配置中填写以下字段信息：

|名称|含义|必填|举例|
|---------|----|---|---|
|database.name|名称|是|mongodb|
|database.host|地址|是|localhost|
|database.port|端口|是|27017|
|database.database|新期版本固定使用 xinqi，此项不参与选库|否|xinqi|
|database.user|用户名|否||
|database.password|密码|否||
