---
name: silksong-multidevice-save-share
description: 在多设备（PC/Wine、Switch 大气层、nx2android 手机移植版）之间迁移或共享《空洞骑士：丝之歌》存档，搭建/迁移/排障 Docker 存档同步服务。当用户说"把 Switch 存档弄到 PC""手机和电脑存档同步""丝之歌存档服务器""多端存档共享""存档变英文/读不到"时使用。含存档格式识别、解包/打包、三端同步、DBI MTP 桥接、备份回滚与安全规则。
agent_created: true
---

# 丝之歌多端存档共享（PC / Switch / 手机移植版）

目标：把同一个 106%/高进度存档在三端之间安全共享，而不是靠手工猜文件格式、互相覆盖。

## 核心原则（必须遵守）

1. **先只读，后写入。** 任何写存档动作前，先完整备份目标文件并确认备份非空。
2. **不要假设各端格式相同。** 必须先读文件头判断格式，再决定编码方式。
3. **游戏运行中不写。** 探测失败按"在运行"处理（fail-safe）。
4. **不要用 GUI 点击代替配置读取。** 用户要求"你读配置，我点"时，停止点击，只读配置和日志。
5. **语言问题和存档分开。** 手机游戏变英文的真因是 `env.txt` 的 `DM_LANG`，不是存档字段。

## 工作流

### 第 1 步：识别三端与格式

对每端执行只读探测，确认存档路径、格式、版本号：

```bash
# PC (Wine/RUNE)：注意 RUNE 版在 6144/ 子目录
ls -la "$HOME/.wine/drive_c/users/mark/AppData/LocalLow/Team Cherry/Hollow Knight Silksong/6144/"

# 手机 (nx2android)：需要 root；无 root 可让用户用 Shizuku 授权的文件管理器
# 把存档复制到 /sdcard 可访问目录再手动桥接（只提示，不展开）
adb -s <serial> shell "su -c 'ls -l /data/data/org.nx2a.hollowknightsilksong/files/save'"

# Switch：DBI 进 MTP 模式后，找存档目录
find '/run/user/1000/gvfs/mtp:host=*/7: 存档/Installed games/Hollow Knight Silksong' -type f -printf '%p %s\n'
```

格式判断规则见 `references/save-format.md`。**已验证的格式矩阵**：

| 端 | 槽位 userN.dat | shared.dat |
|---|---|---|
| PC / Wine | 加密 `.dat` | 加密 `.dat` |
| nx2android 手机 | 明文 JSON | **加密** `.dat` |
| Switch 大气层 | 明文 JSON | 明文 JSON |

### 第 2 步：备份

```bash
# 任何写入前
cp -- <source> <backup-dir>/<name>.$(date +%Y%m%d-%H%M%S).dat
test -s <backup> || echo "备份失败，停止"   # 必须确认非空
```

### 第 3 步：解包 / 转换 / 打包

用统一 codec（项目里 `app/codec.py`）：

```python
obj = codec.decode_save(raw)          # 自动识别加密或明文
obj = codec.adapt(obj, slot=4, version="1.0.0.0")   # 按目标端改写槽位/版本
raw = codec.encode_save(obj, target_fmt)            # plain 或 encrypted
```

加密格式：AES-256-**ECB**，PKCS#7，密钥 `UKu52ePUBwetZ9wNX88o54dnfKRu0T1l`，
22 字节头 + 变长长度前缀 + base64 + 尾字节 `0x0b`。

### 第 4 步：部署 / 使用同步服务

复用 `silksong-save-share` 项目（Release 版）。关键命令见 `references/environment.md`。
预构建多架构镜像是 `ghcr.io/markgeen/silksong-save-share:latest`（amd64 + arm64 自动匹配）；
本地构建无需 `--platform`，在哪种 CPU 上 build 就得到哪种架构。
K20/DroidSpace 上必须 `DOCKER_BUILDKIT=0`、`--network host`，SSH 走 2222 中继。

### 第 5 步：Switch DBI 桥接

Switch 不能常驻 MTP，用脚本手动桥接：

```bash
./scripts/switch-export.sh    # Switch MTP -> 服务器 Switch 目录
./scripts/sync-now.sh         # 三端同步
./scripts/switch-import.sh    # 服务器 -> Switch MTP
```

DBI MTP 不支持 `mv`（I/O error），只复制；脚本里必须先 `test -s` 再写。

### 第 6 步：验证

- 文件层：回读 MD5 与源文件一致；JSON 可解析；`playTime`、`profileID`、`version` 正确。
- 游戏层：进游戏看槽位是否显示目标进度（约 106% / 125 小时）。
- 面板层：`/api/status` 三端在线、运行中标记正确。

## 排障决策树

| 现象 | 先查什么 | 处理 |
|---|---|---|
| 游戏读不到存档 | `playerData.version` | 改成目标端版本再写；Switch 旧版用 `1.0.0.0` |
| 手机变英文 | `env.txt` 的 `DM_LANG` | 改成 `zh-CN` 后重启游戏；不要改存档语言字段 |
| adb `device not found` | 容器是否重建过 | 重建会丢 `adb connect`；每轮自动重连或点面板重连 |
| SSH 连不上 PC | 出站 22 是否被劫持 | PC 上 socat 2222 中继，配置 `ARCH_PORT=2222` |
| K20 build 失败 | BuildKit | `DOCKER_BUILDKIT=0 docker build --network host` |
| 备份里语言还是中文但游戏英文 | 游戏内存未落盘 | 退出游戏后再比对落盘文件 |
| 存档被截成 0 字节 | 源不存在时重定向 | 先 `test -s` 源文件，再写目标 |

详细命令和踩坑记录见 `references/troubleshooting.md`。

## 语气与边界

- 用户多次强调"不要瞎点 GUI"：遇到图形界面操作，让用户自己做，我只读配置和日志。
- 不要重复执行已经完成并验证过的任务。
- 公开仓库前必须脱敏：内网 IP、密码、SSH key、真实存档样本都不要提交。
