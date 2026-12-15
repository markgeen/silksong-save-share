# 致谢与第三方引用 / Credits & Third-party Notices

本项目能成立，离不开以下公开项目、资料与素材。此处列明出处与许可证，供分发时一并保留。

## 1. 存档解密与格式参考：ArixAR/hollow-sync

- 仓库：<https://github.com/ArixAR/hollow-sync>
- 许可证：GNU General Public License v3.0（全文见 [`licenses/hollow-sync-GPL-3.0.txt`](licenses/hollow-sync-GPL-3.0.txt)）
- 引用内容：PC 加密存档的封装格式（22 字节固定头、varint 长度前缀、`base64(AES-256-ECB + PKCS#7)`、尾字节 `0x0b`）、默认存档密钥，以及存档字段/语言键的处理规则。
- 说明：`app/codec.py` 是依据其公开格式结论用 Python **独立重写**的实现，未复制其 Rust/Tauri 源代码；本项目也不包含 hollow-sync 的任何程序文件。若你二次分发或修改本项目，请同时遵守其 GPL-3.0 条款与署名要求。

## 2. 手机移植版适配：shirai91/nx2android

- 仓库：<https://github.com/shirai91/nx2android>
- 许可证：MIT（沿袭上游 seedds/nxnative；许可证文本见 [`licenses/nx2android-MIT.txt`](licenses/nx2android-MIT.txt)）
- 引用内容：安卓移植版包名 `org.nx2a.hollowknightsilksong`、存档目录 `/data/data/org.nx2a.hollowknightsilksong/files/save`、`adb` + `su` 读写方式，以及“槽位文件为明文 JSON、`shared.dat` 为加密格式”的存档特征。
- 说明：本项目不包含移植版代码、APK、密钥或任何游戏本体文件。

## 3. 游戏素材与商标

- 《Hollow Knight: Silksong》（空洞骑士：丝之歌）的游戏、角色、图像与商标版权归 **Team Cherry** 所有。
- 面板使用的 `app/static/silksong-header.jpg`、`silksong-poster.jpg`、`silksong-logo.jpg` 取自 Steam 商店公开页面，并由此生成了 `favicon.ico`、`favicon-32x32.png`、`favicon-192.png`、`apple-touch-icon.png`，仅用于项目识别与界面展示。
- **上述图片与图标不在本项目的 MIT 许可证覆盖范围内**，其权利归原作者所有；如权利方要求，可自行删除 `app/static/` 下的图片，面板其余功能不受影响。
- 本项目为非官方粉丝工具，与 Team Cherry 无关联，也未获得其背书。

## 4. 其他工具与依赖

- **pycryptodome**（BSD-2-Clause / Public Domain）：AES 加解密。
- **Python 3.12 Alpine**、**android-tools**（adb）、**openssh-client**（ssh/scp）：运行镜像与设备传输。
- **DBI**（Nintendo Switch homebrew）：通过其 MTP 模式导出/导入 Switch 存档。
- **socat**：PC 端 2222 端口 SSH 中继场景。

## 5. 许可证关系

- 本项目自身代码以 **MIT** 许可证发布，见根目录 [`LICENSE`](LICENSE)。
- `licenses/` 下的第三方许可证文本仅用于署名与合规说明；如与 MIT 冲突，第三方项目自身的许可证优先。
- 游戏存档内容归玩家/Team Cherry 所有；本项目不附带任何存档样本或密钥文件。
