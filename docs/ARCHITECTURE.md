# 架构说明

## 数据模型

所有端最终都归一成同一个 Python `dict`：

```
{ "playerData": {...}, "sceneData": {...} }          # 槽位文件
{ "pairs": [ {"Key": ..., "Value": ...}, ... ] }     # 全局文件
```

`codec.decode_save()` 自动识别输入是加密 `.dat` 还是明文 JSON，`encode_save(obj, fmt)` 按目标端重新编码。这样新增一个端只需要写一个新的 `Endpoint` 适配器，不需要碰格式逻辑。

## 为什么 Switch 用目录桥接

K20 / DroidSpace 的容器里无法稳定访问宿主的 GVFS/MTP 挂载，而且 Switch 的 DBI MTP 需要手动切换模式、不能常驻。因此 Switch 被建模为一个普通本地目录 `/data/endpoints/switch/`：

```
Switch --USB(MTP)--> 管理机 --switch-export.sh--> 容器 /data/endpoints/switch
                                                      |
                                              同步引擎把它当一端
                                                      |
Switch <--USB(MTP)-- 管理机 <--switch-import.sh---- 同一目录
```

## 一次同步周期

1. 对三个端点依次 `check()`（SSH 探测 / `adb connect` / 目录存在），失败的不参与本轮。
2. 读 `user4.dat` 与 `shared.dat`，解码成 canonical dict。
3. 按优先级选赢家：
   - `latest`：`playTime` 最大者（shared.dat 用 mtime）
   - `*-first`：对应端直接胜出
4. 对每个输家：
   - 检查该端游戏是否运行 → 是则跳过
   - `adapt()`：改写 `profileID`、`version`
   - shared.dat 强制中文语言键
   - 按目标端格式编码
   - 若字节相同 → no-op
   - 否则备份后写入
5. 写 `state.json`，记录每端 playTime/hash 与 last_cycle。

## 安全设计

- 游戏运行锁：探测失败时返回 True（宁可不同步也不覆盖正在玩的游戏）。
- 写入前备份，保留 30 份，面板可恢复。
- 强制同步仍受运行锁保护。
- `flock` 保证定时器与手动操作不并发写。
- 面板 Basic Auth；SSH 私钥只读挂载，不进镜像。
