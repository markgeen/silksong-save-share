# 排障清单（按出现频率排序）

## 1. 存档读不到 / 报损坏

按顺序检查：

1. **路径对不对**：RUNE 版在 `6144/` 子目录；用 `WINEDEBUG=+file wine game.exe` 抓 `get_nt_and_unix_names`。
2. **格式对不对**：文件头 `00 01 00 00 00 ff ff ff ff` 是加密；`{"` 开头是明文。
3. **version 对不对**：目标游戏比存档版本旧会拒绝。把 `playerData.version` 改成目标端版本（Switch 旧版用 `1.0.0.0`）。
4. **槽位对不对**：`profileID` 要与目标槽位一致。

## 2. 手机游戏变英文

**不要改存档语言字段。** 真因是外部配置：

```bash
grep DM_LANG /storage/emulated/0/Android/data/org.nx2a.hollowknightsilksong/files/env.txt
# DM_LANG=en-US -> 改 zh-CN，重启游戏
```

存档里 `GameLang=199` / `M2H_lastLanguage=ZH` 一直是中文；游戏内菜单改语言只管当前会话，退出后丢失。
验证方法：改 `DM_LANG` 前后各重启一次游戏，看菜单文字。

## 3. adb 掉线

- 容器重建会丢 `adb connect` —— 连接是运行时状态，不是手机设置。
- 手机换了 AP / 重新连 WiFi 后 IP 可能从 130 变 131。
- 服务里已有 `PHONE_CANDIDATES` 自动探测；手动：
  ```bash
  adb connect 192.168.3.130:6666
  adb connect 192.168.3.131:6666
  adb devices
  ```
- 用户担心"容器重建会不会关掉手机无线调试"：**不会**。

## 4. SSH 连 PC 失败

K20 DroidSpace 把容器内出站 22 劫持回自己（`keyscan` 任何 IP:22 都返回 K20 的 host key）。
解决：在 Arch 上开 socat 中继监听 2222，容器用 `ssh -p 2222`。

## 5. Docker 构建失败

- `bpf_prog_query(BPF_CGROUP_DEVICE) failed` -> `DOCKER_BUILDKIT=0`
- Alpine 的 `py3-pycryptodome` 与 `python:3.12-alpine` 解释器不匹配 -> `pip install pycryptodome`
- `docker restart` 报 stale containerd task -> `docker rm -f` 后按原参数重建，数据卷不动

## 6. Web 面板显示旧端点

`web.py` 与 `sync.py` 是两个独立进程，各有自己的全局端点变量。
面板 `/api/status` 必须先调用 `ep.check()` 刷新，否则显示已失效的 IP。

## 7. MTP 写入报错

- DBI MTP 不支持 `mv`：会报 `输入/输出错误`。改用 `cp` 到最终文件名。
- 写文件前必须 `test -s <src>`，否则可能把目标截成 0 字节（历史上真实发生过）。
- GVFS 挂载点：`/run/user/1000/gvfs/mtp:host=-_DBI_BZIDILLYASEVER/`
- 挂载命令：`gio mount 'mtp://-_DBI_BZIDILLYASEVER/'`

## 8. 备份被恢复后仍然不对

- 恢复前确认目标游戏已退出，否则运行锁会拒绝（这是保护）。
- 恢复的备份文件名格式：`pc.user4.dat.20261214-121624.dat`。
- 恢复会再做一次写入前备份，所以可以连续回滚。

## 9. 多手柄震动问题（容易误判为存档问题）

- 内核 FF 能力位要用 effect code 判断（`FF_RUMBLE=0x50`），不能从 bit0 解码。
- 多个手柄同时连接时，游戏/浏览器可能选到无 FF 的克隆手柄。
- 断开克隆手柄、只留一个 Xbox / 真 DS4 即可震动。与 Wine、存档无关。
