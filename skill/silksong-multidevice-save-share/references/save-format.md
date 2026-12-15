# 存档格式速查

## 加密 .dat（PC、nx2android 的 shared.dat）

字节布局：

```
[22 bytes SAVE_HEADER]
[varint: base64 字符串长度]
[base64(AES-256-ECB(cipher))]
[0x0b]
```

```python
SAVE_HEADER = bytes([
    0,1,0,0,0,255,255,255,255,1,0,0,0,0,0,0,0,6,1,0,0,0
])
KEY = b"UKu52ePUBwetZ9wNX88o54dnfKRu0T1l"
```

解密步骤：
1. 跳过 22 字节头
2. 读 varint（每字节高位为续位标志）
3. 取到倒数第 1 字节之前为 base64 文本
4. base64 decode -> AES-256-ECB decrypt
5. 去掉 PKCS#7 padding

加密步骤反过来：JSON -> PKCS#7 填充 -> AES-ECB -> base64 -> 头 + varint + b64 + `0x0b`。

## 明文 JSON（Switch 槽位/Shared、nx2android 槽位）

槽位文件顶层：
```json
{"playerData": {"version":"...", "playTime":..., "profileID":4, ...}, "sceneData": {...}}
```

全局文件顶层：
```json
{"pairs": [{"Key":"GameLang","Value":"199"}, {"Key":"M2H_lastLanguage","Value":"ZH"}, ...]}
```

语言键：
- `GameLang=199` 简体中文，`44` 英文
- `M2H_lastLanguage=ZH` 中文，`EN` 英文

## 版本字段

- `playerData.version`：游戏版本，PC/手机当前 `1.1.33339`（Sea of Sorrow），Switch 存档体系用 `1.0.0.0`
- `shared.dat` 的 `lastVersion` 常为 `1.0.0.0`，不要当游戏版本用
- 目标端游戏版本低于存档时，把 `version` 改低再写，避免"更新版本存档"拒绝读取

## 重要经验

- PC RUNE 版实际读的是 `6144/userN.dat`，不是存档根目录；用 `WINEDEBUG=+file` 抓路径确认。
- 手机 `save/` 与 `save.work/` 内容一致，语言改动在退出游戏时才落盘。
- Switch 的 shared.dat 原本只有 10 个 pairs 且 `GameLang=44`，是全新档；写 52 pairs 的中文版本可正常识别。
