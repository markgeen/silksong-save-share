# Silksong Save Share

一个跑在 Docker 里的《空洞骑士：丝之歌》三端存档共享服务器：**用一台低功耗、常开的 ARM64 手机或 NAS 做同步节点**，在 PC、Switch、安卓移植版（nx2android）之间自动转换并同步同一份存档。

三端格式互不相同，服务负责解包/打包、版本与槽位适配、游戏运行锁、写入前备份；PC 不需要常开，更不需要在 Windows 上装 Docker 或让主力电脑长期挂着同步。

```
PC (键鼠，玩完即可关机) ──SSH─┐
手机 (nx2android，床边+手柄) ─adb─┼── 常驻节点：ARM64 手机 / NAS 上的 Docker
Switch (大气层，DBI 手动桥接) ─目录┘        转换 + 同步 + 备份 + Web 面板 (8093)
```

## 使用场景

一个人，一套存档，三块屏幕——这是项目最典型的使用方式：

1. **坐在电脑前**：键盘鼠标操作精确、转身方便，打主线/Boss 或需要精细走位的段落。退出游戏后，PC 上的存档就是最新的。
2. **快睡觉了躺床上**：不想继续坐电脑前，拿起**手机 + 手柄**，或者 **Switch**，玩钓鱼小游戏、收集、跑图这类轻松内容，躺着玩、有震动反馈更舒服。
3. **PC 可以关机**：不需要为了把存档同步给 Switch/手机而让电脑整晚开着；真正 7×24 常驻的只是那台低功耗的 ARM64 手机（作者的 K20）或家里的 NAS，它只跑这一个同步容器。

一轮完整的流程：

1. PC 退出游戏，存档落盘；同步服务发现 PC 在线且游戏已退出，拉取最新存档。
2. 服务按 `playTime`/优先级判定赢家，转换格式与版本后写入手机（局域网无线调试）；写入前自动备份。
3. PC 此时可以关机/合盖，存档已经在常驻节点上。
4. 要写回 Switch 时，把 Switch 用 USB 连到任意一台电脑进入 DBI MTP，运行 `switch-export.sh → sync-now.sh → switch-import.sh` 手动桥接；同步完成后即可拔线开玩。
5. 长期不玩某一端、或只想省电时，在 Web 面板点「暂停自动同步」，定时循环整轮跳过；需要时手动「立即同步」/「强制 A→B」/「恢复」。

为什么是这种形态：

- **不在 Windows 主力 PC 上跑 Docker**：Docker Desktop/WSL2 对常驻同步太重，而且 PC 大多数时间并不开机，为了给 Switch/手机同步而一直开着电脑不划算。
- **也不强制要求 NAS**：一台闲置的 ARM64 安卓手机（Android + DroidSpace 容器）就能当常驻节点，功耗和成本都远低于 NAS 或长开 PC。
- **Docker 只是打包方式**：把 Python、adb、ssh、加密库封装成一个多架构镜像（`linux/amd64` + `linux/arm64`），在 K20 上构建或从 GHCR 拉取时自动匹配本机架构。
- **前提与边界**：当前 PC 端点已在 Linux/Wine（Arch + SSH + POSIX 命令）上验证；Windows 原生 PC 若要作为被同步端，需要 WSL 或先适配 Windows OpenSSH 命令（尚未验证）。手机端点默认需要 root；无 root 用户见下文 Shizuku 提示。Switch 无法常驻挂载 MTP，所以仍然保留手动桥接步骤。

## 支持的存档格式

不同端的存档**不是同一种格式**——这是这个工具存在的主要原因。

| 端 | `user4.dat`（槽位） | `shared.dat`（全局） | 传输方式 |
|---|---|---|---|
| PC / Wine | AES-256-ECB 加密 `.dat` | 加密 `.dat` | SSH/SCP |
| 手机 / nx2android | 明文 JSON | **加密** `.dat` | adb root |
| Switch / 大气层 | 明文 JSON | 明文 JSON | 本地目录中转（DBI MTP） |

加密格式：22 字节固定头 + 变长长度前缀 + base64(AES-256-ECB + PKCS#7) + 尾字节 `0x0b`。
默认密钥来自公开的 hollow-sync 项目，可用 `SAVE_KEY` 覆盖。

## 目录结构

```
silksong-save-share/
├── Dockerfile              # python:3.12-alpine + adb + ssh + pycryptodome
├── docker-compose.yml
├── entrypoint.sh           # 同时启动 sync 与 web
├── .env.example            # 默认就是作者的环境，复制成 .env 即可用
├── app/
│   ├── codec.py            # 存档编解码（唯一需要理解格式的地方）
│   ├── config.py           # 所有配置从环境变量读取
│   ├── endpoints.py        # PC(ssh) / 手机(adb) / Switch(目录) 三种适配器
│   ├── sync.py             # 同步引擎、优先级、备份、强制同步、恢复
│   └── web.py              # Web 面板
├── scripts/
│   ├── install-k20.sh      # K20/DroidSpace 一键构建并启动
│   ├── sync-now.sh         # 手动立即同步一次
│   ├── switch-export.sh    # Switch MTP -> 服务器（在运行 DBI 的机器上执行）
│   ├── switch-import.sh    # 服务器 -> Switch MTP
│   └── k20-open-port.sh    # 非 host 网络时开放 8093
├── skill/                  # AI 指导 Skill（见下文「AI 指导 Skill」）
│   └── silksong-multidevice-save-share/
│       ├── SKILL.md
│       └── references/
├── tests/test_codec.py     # 格式往返测试
```

## 快速开始（复刻作者环境）

前提：PC 是 `192.168.3.123`，K20 是 `192.168.3.195`，手机是 `192.168.3.130/131`。

> 以下默认值就是原作者的内网环境，方便原样复刻。**换到自己的局域网前请先改 `.env`**；默认面板密码 `12345678` 仅作演示，部署后请立刻修改。

```bash
cp .env.example .env        # 默认值已填好，一般不用改
chmod +x scripts/*.sh
./scripts/install-k20.sh    # 构建镜像并启动容器
```

打开 `http://192.168.3.195:8093/`，账号密码见 `.env`（默认 `silksong / 12345678`，**建议立刻修改**）。

手动同步一次：

```bash
./scripts/sync-now.sh
```

## Docker 镜像与 CPU 架构

- 基础镜像 `python:3.12-alpine` 是多架构官方镜像（`linux/amd64`、`linux/arm64` 等），本项目没有架构专属二进制，**本地 `docker build` 会自动匹配当前机器架构**：在 K20（ARM64 Ubuntu/DroidSpace）上构出来就是 arm64 镜像，在 x86_64 PC 上构出来就是 amd64 镜像，不需要额外加 `--platform`。
- 预构建镜像发布在 GitHub Container Registry：`ghcr.io/markgeen/silksong-save-share:latest`，同一 tag 下包含 `linux/amd64` 与 `linux/arm64` 两个平台，`docker pull` / `docker run` 时 Docker 会按本机架构自动选对应镜像（K20、树莓派等 arm64 设备直接拉即可，不用手写 `--platform=linux/arm64`）：

  ```bash
  docker pull ghcr.io/markgeen/silksong-save-share:latest
  # 或指定版本
  docker pull ghcr.io/markgeen/silksong-save-share:v1.0.0
  ```

  若镜像包可见性仍是 Private，在 GitHub 仓库的 Packages 页面把它设为 Public 后匿名 `docker pull` 才可用。
- 离线/自建（K20 上推荐）：

  ```bash
  DOCKER_BUILDKIT=0 docker build --network host -t silksong-save-share:latest .
  ```

  构建出的镜像只适用于当前 CPU 架构；把 K20 上构的 arm64 镜像拷到 x86 电脑上不能运行，反之亦然。跨架构分发请用上面的多架构 GHCR 镜像，或分别在两台机器上各自 `docker build`。

## AI 指导 Skill

仓库里的 [`skill/silksong-multidevice-save-share/`](skill/silksong-multidevice-save-share/) 是配套的 AI Agent Skill（WorkBuddy / Claude Code 等支持 `SKILL.md` 的客户端可加载），把「识别三端存档 → 备份 → 转换 → Docker 部署 → Switch DBI 桥接 → 排障」整套流程写成可执行的指导，让 AI 直接按你的环境搭起来或排查。

安装到用户级技能目录（以 WorkBuddy 为例）：

```bash
mkdir -p ~/.workbuddy/skills
cp -r skill/silksong-multidevice-save-share ~/.workbuddy/skills/
```

之后对 AI 说「把手机和电脑的丝之歌存档同步起来」「Switch 存档导入 PC」「存档变英文了」等，它会自动加载这份 Skill 并按 `references/` 里的格式、路径、踩坑记录处理。

## 换到你自己的环境

只需要改 `.env`：

- `ARCH_HOST` / `ARCH_CANDIDATES`：PC 的 IP（有线和 WiFi 都写上）
- `ARCH_PORT`：PC 的 SSH 端口。如果宿主把出站 22 劫持了，在 PC 上跑一个中继：
  `socat TCP-LISTEN:2222,fork,reuseaddr TCP:127.0.0.1:22`
- `PC_SAVE_DIR`：游戏存档目录（RUNE 版注意是 `6144/` 子目录）
- `PHONE` / `PHONE_CANDIDATES`：`adb connect` 的地址（手机开无线调试）
- `PHONE_SAVE_DIR`：nx2android 的存档目录
- `SLOT_FILE` / `SLOT_NUMBER`：要同步的槽位
- `SLOT_VERSION`：写给 PC/手机的 `playerData.version`（默认 `1.1.33339`，对应 Sea of Sorrow）；`auto` 表示跟随源端
- `SWITCH_SLOT_VERSION`：写给 Switch 的 `playerData.version`（旧版游戏用 `1.0.0.0`）
- `ENABLE_PC` / `ENABLE_PHONE` / `ENABLE_SWITCH`：按需开关端点

> **手机没有 root？** 当前手机端适配器通过 `adb shell su -c` 读取 `/data/data/org.nx2a.hollowknightsilksong/files/save/`，默认假定手机已 root（Magisk/KernelSU）。无 root 设备可以借 **Shizuku** 授权支持 ADB 权限的文件管理器（如 MT 管理器等）读取该应用私有目录，把 `save/` 里的存档复制到 `/sdcard` 等可访问目录，再把 `PHONE_SAVE_DIR` 指向该目录并配合手动/脚本同步；或者干脆只用 PC + Switch，不启用手机端点。想省事还是 root 最直接。

## Switch 怎么用

Switch 不能常驻挂载 MTP，所以用两个脚本做**手动桥接**：

1. Switch 进 DBI，选择 **MTP (SD)** / **MTP (系统)**，USB 连到电脑。
2. 在运行同步服务的管理机上：
   ```bash
   ./scripts/switch-export.sh    # 把 Switch 存档拉进服务器的 Switch 目录
   ./scripts/sync-now.sh         # 让三端比对同步
   ```
3. 同步完成后写回 Switch：
   ```bash
   ./scripts/switch-import.sh
   ```
4. 退出 DBI，启动游戏验证。

> DBI 的 MTP 不支持 `mv`（会报 I/O error），脚本里只做复制，不做重命名。
> 写回前服务会自动在 `/data/backups/` 留一份快照。

## 同步规则

- **槽位文件**：按 `playerData.playTime` 比大小，时间长的赢。
- **优先级**：`latest`（默认）、`pc-first`、`phone-first`、`switch-first`，可在面板切换。
- **shared.dat**：按 mtime 比新旧，但**语言键始终被强制为中文**（`GameLang=199` / `M2H_lastLanguage=ZH`），不会被覆盖成英文。
- **游戏运行锁**：任一端游戏进程在跑，就跳过对该端的写入（fail-safe：探测失败也视为在跑）。
- **备份**：每次写入前把目标文件快照到 `/data/backups/`，保留最近 30 份，可在面板一键恢复。
- **并发锁**：定时器与面板手动操作用 `flock` 互斥。
- **暂停开关**：面板「暂停自动同步」后，定时循环整轮跳过（连 adb/ssh 探测都不跑，最省资源），状态持久化在 `config.json`；「立即同步」「强制 A→B」「恢复」始终可用，不受暂停影响。适合长期不玩某端时临时停掉后台探测。

## Web 面板

- 地址：`http://<Docker主机>:8093/`
- 顶部展示《空洞骑士：丝之歌》官方商店图（Steam 官方素材，随镜像打包，无需联网）。
- 浏览器标签页/任务栏/桌面快捷方式图标：使用 Steam 官方 32×32 角标生成 `favicon.ico`、`favicon-32x32.png`、`apple-touch-icon.png`，并附 `site manifest`（手机「添加到主屏幕」也显示丝之歌图标）。
- 功能：三端状态、在线/运行中标记、实时日志、备份列表与恢复、立即同步、**暂停/恢复自动同步**、强制 A→B、优先级切换、重连设备。
- Basic Auth，账号密码由 `PANEL_USER` / `PANEL_PASSWORD` 控制。

## 常见坑

| 现象 | 原因 | 处理 |
|---|---|---|
| K20 上 build 失败 `bpf_prog_query` | BuildKit 与老内核不兼容 | `DOCKER_BUILDKIT=0 docker build` |
| 容器内 `Crypto` 模块找不到 | Alpine 包解释器不匹配 | 用 `pip install pycryptodome` |
| 手机 `device not found` | 容器重建会丢 `adb connect` | 每轮自动重连；或点面板「重新连接设备」 |
| SSH 连 PC 失败 | K20 劫持出站 22 | PC 上开 2222 中继，配置 `ARCH_PORT=2222` |
| 桥接网络没有局域网路由 | DroidSpace 限制 | `--network host` |
| 游戏读不到存档 | `version` 字段不匹配 | 调 `SWITCH_SLOT_VERSION` / `SLOT_VERSION` 后强制同步 |
| 手机又变英文 | nx2android 的 `env.txt` 里 `DM_LANG=en-US` | 与存档无关，改 `DM_LANG=zh-CN` 后重启游戏 |
| 写文件变成 0 字节 | 源不存在时用了重定向 | 脚本里都先 `test -s` 再复制 |

## 开发 / 测试

```bash
python3 -m pip install pycryptodome
python3 -m unittest discover -s tests -v
```

## 致谢

感谢所有让这个项目成为可能的公开工作，完整署名与许可证见 [`CREDITS.md`](CREDITS.md)：

- **[ArixAR/hollow-sync](https://github.com/ArixAR/hollow-sync)**（GPL-3.0）：存档加解密格式与默认密钥的逆向参考，许可证全文见 `licenses/hollow-sync-GPL-3.0.txt`。
- **[shirai91/nx2android](https://github.com/shirai91/nx2android)**（MIT）：安卓移植版包名、存档路径与存档格式适配。
- **Team Cherry**：《空洞骑士：丝之歌》游戏与官方素材版权方；面板使用的 Steam 商店图片不在 MIT 许可范围内。
- 以及 `pycryptodome`、`android-tools`、`openssh-client`、DBI、socat 等开源工具。

## License

本项目代码以 MIT 许可证发布（见 `LICENSE`）。存档格式与算法参考了开源项目 `ArixAR/hollow-sync`；`app/static/` 下的游戏图片与图标版权归 Team Cherry 所有，不适用 MIT。本项目仅供个人合法拥有的游戏存档跨设备迁移使用，为非官方粉丝工具。
