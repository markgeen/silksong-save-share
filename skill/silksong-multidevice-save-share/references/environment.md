# 原始环境（可复刻）

## 设备与地址

| 角色 | 设备 | 地址 | 备注 |
|---|---|---|---|
| PC | Arch + Wine 11.21 | `192.168.3.123`(有线) / `192.168.3.215`(WiFi) | SSH 端口 `2222` |
| 服务器 | 红米 K20 + DroidSpace Docker | `192.168.3.195` | `--network host` |
| 手机 | 一加15 + nx2android | `192.168.3.130:6666` / `131:6666` | 无线调试 |
| Switch | 大气层硬破 + DBI | USB MTP | 手动桥接 |

K20 会把容器内出站 TCP 22 劫持回自己，所以 Arch 上跑 socat 中继：

```bash
# Arch 用户级 systemd: silksong-ssh-relay.service
ExecStart=/usr/bin/socat TCP-LISTEN:2222,fork,reuseaddr TCP:127.0.0.1:22
```

## 路径

```text
PC 存档:  ~/.wine/drive_c/users/mark/AppData/LocalLow/Team Cherry/Hollow Knight Silksong/6144/
手机存档: /data/data/org.nx2a.hollowknightsilksong/files/save/
手机外部配置: /storage/emulated/0/Android/data/org.nx2a.hollowknightsilksong/files/env.txt
Switch DBI 存档: /run/user/1000/gvfs/mtp:host=*/7: 存档/Installed games/Hollow Knight Silksong/<profile>/
Switch Title ID: 010013C00E930000
```

## K20 部署命令

```bash
cd silksong-save-share
cp .env.example .env
chmod +x scripts/*.sh
./scripts/install-k20.sh
```

镜像构建必须在 K20 上禁用 BuildKit：

```bash
DOCKER_BUILDKIT=0 docker build --network host -t silksong-save-share:latest .
```

Web 面板：`http://192.168.3.195:8093/`，默认 `silksong / 12345678`。

## 常用只读排障命令

```bash
# 容器与日志
ssh root@192.168.3.195 'docker ps --filter name=silksong-save-share; \
  docker exec silksong-save-share tail -50 /data/sync.log'

# 手机存档格式
adb -s 192.168.3.131:6666 exec-out "su -c 'head -c 24 /data/data/org.nx2a.hollowknightsilksong/files/save/shared.dat'" | xxd

# Switch MTP 挂载
gio mount -l -i | grep -A4 activation_root
gio mount 'mtp://-_DBI_BZIDILLYASEVER/'
find '/run/user/1000/gvfs/mtp:host=-_DBI_BZIDILLYASEVER' -type d -name '*Silksong*'

# 语言真因
adb -s 192.168.3.131:6666 shell "cat /storage/emulated/0/Android/data/org.nx2a.hollowknightsilksong/files/env.txt"
```

## 关键历史结论

- 中文路径会让 Wine 版游戏卡死，必须改成 ASCII 目录名。
- 手机游戏语言由 `env.txt` 的 `DM_LANG` 决定，`GameLang` 存档字段只是表象。
- 同步器只读写存档目录，从不碰 `env.txt`。
- 容器重建会丢 `adb connect`，但不会关闭手机上的无线调试开关。
