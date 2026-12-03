# 客户端 targetSdk 升级：19 → 24（Android 14+ 可安装）

## 结论

- 补丁链新增 **P5**：`apktool.yml` 的 `sdkInfo.targetSdkVersion` 由 `19` 改成 `24`；`minSdkVersion` 保持原件 `15` 不动。
- 产物 `tmp/zfxx_client_patched.apk` 的 targetSdk = **24**（`apktool.yml`、`aapt dump badging`、编译后二进制清单三方一致）。
- 不加 `usesCleartextTraffic`，也不加 network security config：24 < 28，明文 HTTP 默认允许。
- 玩家侧：Android 14/15 上**直接安装即可**（`adb install -r` 或点 APK），不再需要 `adb install --bypass-low-target-sdk-block`。

## 为什么必须升

- Android 14（API 34）起拒绝安装 targetSdk < 23 的应用，报 `INSTALL_FAILED_DEPRECATED_SDK_VERSION`。
- Android 15（API 35）把下限继续抬到 **24**，报错原文形如 `App package must target at least SDK version 24, but found 23`。来源：[Android 15 行为变更](https://developer.android.com/about/versions/15/behavior-changes-all)、[Chromium 实测记录](https://chromium.googlesource.com/catapult.git/+/8c184bf50d33dddcb0fa650999e6e4a4aa8f01b6%5E%21/)、[Android 15 安装限制说明](https://github.com/jasonbayton/11ty/blob/main/_src/android/advisories/android-15-app-install.md)。
- 我们的测试机是 **Android 15**，所以只升到 23 **仍然装不上**，必须 24。

## 为什么是 24，不是 23 / 28 / 37

| 候选 | 结论 | 原因 |
|---|---|---|
| 23 | 不够 | 只满足 Android 14；Android 15 测试机继续拒绝安装 |
| **24** | **选它** | 同时满足 Android 14（≥23）与 Android 15（≥24）的最小值；任何能装 23 的机器都能装 24 |
| 28 | 不行 | 28 起 targetSdk 默认禁止明文 HTTP，客户端连 `http://<PC-IP>:8080` 会全挂（要额外开 `usesCleartextTraffic`，没必要） |
| 37 | 不行 | Android 17 起收发 UDP 广播/组播需要 `ACCESS_LOCAL_NETWORK` 运行时授权，会多一个权限弹窗；局域网发现依赖 UDP 广播 |

更高 targetSdk（32/33/34/35）只会叠加新限制（通知权限、精确闹钟、前台服务类型、edge-to-edge 等），对本客户端零收益。

## 改了哪里 / 如何重复构建

1. `tools/client_patch/patch_client.py` 新增 **P5** `p5_raise_target_sdk()`：
   - 常量 `TARGET_SDK = 24`、`EXPECTED_MIN_SDK = 15`；
   - 改 `apktool.yml` 的 `targetSdkVersion`，写入后**审计**：targetSdk 必须是 24、minSdk 必须仍是 15；
   - 清单若自带 `uses-sdk android:targetSdkVersion` 属性则同步（本客户端原件没有该元素，apktool 重建时按 yml 注入）；
   - 已是 24 时跳过（幂等）。
2. `tools/client_patch/build_patched_client.sh`：
   - 补丁后审计断言 `24 <= targetSdk < 28`，越界直接 fail；
   - 最终 APK 用 `aapt dump badging` 复核：产物 targetSdk 必须等于补丁目录的值，且 minSdk 与原件一致。
3. 重复构建：

```bash
cd tools/client_patch
./build_patched_client.sh --host <PC-IP>:8080
```

## 23/24 带来的行为变化与风险

### 1) 运行时权限模型（targetSdk ≥ 23）

客户端全 smali **没有任何** `requestPermissions` / `checkSelfPermission` / `ActivityCompat` 调用（grep 0 处）。因此：

- **不会在启动时弹权限窗**：系统不会主动弹；targetSdk ≥ 23 的 App 只能自己请求。
- 危险权限默认**静默拒绝**，不会导致启动崩溃；只有真正调用到受保护 API 时才失败（SecurityException / 读写失败）。

逐权限（基于 smali 实测引用）：

| 权限 | 类别 | smali 用在哪 | 升 24 后 |
|---|---|---|---|
| INTERNET | normal | 登录/游戏连接 | 正常 |
| ACCESS_NETWORK_STATE | normal | 网络状态 | 正常 |
| ACCESS_WIFI_STATE | normal | WiFi 信息 | 正常 |
| CHANGE_WIFI_STATE | normal | 局域网发现 | 正常 |
| CHANGE_WIFI_MULTICAST_STATE | normal | P4 新增（UDP 组播接收） | 正常 |
| CHANGE_NETWORK_STATE | normal | 网络 | 正常 |
| WAKE_LOCK / VIBRATE / RECEIVE_BOOT_COMPLETED / BROADCAST_STICKY / DISABLE_KEYGUARD | normal | 保持后台/震动等 | 正常（安装即授予） |
| READ_PHONE_STATE | dangerous | **无引用**（无 TelephonyManager / getDeviceId） | 拒绝，无影响 |
| WRITE_EXTERNAL_STORAGE | dangerous | 语音文件 `/sdcard/my/*.amr`、应用内 APK 下载 | 拒绝 → 录音与升级不可用 |
| RECORD_AUDIO | dangerous | 语音录制（AudioRecorder / MediaRecorder） | 拒绝 → 语音录制不可用（代码本身有"录音失败"兜底） |
| ACCESS_COARSE_LOCATION / FINE | dangerous | **无引用**（无 LocationManager） | 拒绝，无影响 |
| CALL_PHONE | dangerous | **无引用**（无 ACTION_CALL） | 拒绝，无影响 |
| CAMERA | dangerous | **无引用**（无 Camera API） | 拒绝，无影响 |
| WRITE_SETTINGS | special | **无引用**（无 Settings.System） | 拒绝，无影响 |
| SYSTEM_ALERT_WINDOW | special | **无引用**（无悬浮窗代码） | 拒绝，无影响 |
| READ_LOGS / MOUNT_UNMOUNT_FILESYSTEMS / CHANGE_CONFIGURATION | signature | **无引用** | 永远拿不到（原件也一样） |
| GET_TASKS | 已废弃 | 无引用 | API 21 起 no-op |
| ACCESS_DOWNLOAD_MANAGER / DOWNLOAD_WITHOUT_NOTIFICATION / FLASHLIGHT / WRITE_HISTORY_BOOKMARKS / INSTALL_SHORTCUT | 非标准或旧权限 | 无引用 | 无影响 |

**结论**：核心登录 + 连接 + 游戏主流程只依赖 INTERNET（normal），不受影响。受影响的只有两个可选功能：**语音录制**、**应用内下载更新**。没有弹窗，没有启动崩溃风险。

### 2) `file://` 暴露（targetSdk ≥ 24）

`smali/com/zwyouto/myactivex/Download.smali` 用 `"file://" + File` 拼出 APK 路径，再 `ACTION_VIEW` 拉起系统安装器。targetSdk ≥ 24 时 StrictMode 会抛 `FileUriExposedException`（[官方说明](https://developer.android.com/reference/android/os/FileUriExposedException)），即应用内"下载更新并安装"会崩。

- 影响面：仅更新下载路径；登录、连接、游戏、局域网发现不受影响。
- 最小规避（后续可做）：把 `file://` 换成 FileProvider 的 `content://`，或干脆去掉应用内升级、改为发放 APK 由玩家手动安装。
- 现状：未改，仅记录。

### 3) 其他 targetSdk 门槛

- 24 起 `CONNECTIVITY_ACTION` 清单接收受限：原件清单里**没有任何 `<receiver>`**，不适用。
- `aapt badging` 里原先基于 `targetSdkVersion < 21` 的 implied feature（GPS/network）消失；摄像头/麦克风/位置/电话/WiFi 的 implied feature 因权限声明仍在。只影响应用商店过滤，sideload 安装不看 feature，无影响。

### 4) 明文 HTTP（确认不受影响）

明文默认策略由 targetSdk 决定：`< 28` 允许明文，`>= 28` 默认禁止。24 < 28，且产物清单中没有 `usesCleartextTraffic` / `networkSecurityConfig`，因此 `http://<PC-IP>:8080` 照旧可用。

## 验证（静态，无真机）

- 构建脚本 `exit 0`；产物 `tmp/zfxx_client_patched.apk`，md5 `a961f586995cfca91299a3ab7f69e020`。
- 复解包产物 `apktool.yml`：`minSdkVersion: 15` / `targetSdkVersion: 24`。
- `aapt dump badging`：`sdkVersion:'15'` / `targetSdkVersion:'24'`。
- `aapt dump xmltree` 编译后二进制清单：`uses-sdk minSdk=0xf(15) / targetSdk=0x18(24)`。
- `apksigner verify`：v1 / v2 / v3 全部通过；`zipalign -c 4` 通过。
- 包名 `com.jhxk.mudsns`、versionCode/versionName 与原件一致。
- **未做真机安装验证**（无法在 Android 14+ 上实证）。依据：安装门槛只取决于清单里的 targetSdk 数值，24 满足 Google 公布的系统下限（14: 23，15: 24），且签名/对齐/包名/版本均与原件一致。

## 玩家仍装不上怎么办

按可能性从高到低：

1. **装的是旧包**：仍报 `INSTALL_FAILED_DEPRECATED_SDK_VERSION` → 核对 APK 的 targetSdk 是否为 24（我们发布时附 md5 和大小，例如本次为 3372659 字节 / `a961f586995cfca91299a3ab7f69e020`）。
2. **OEM / 厂商管控**：华为"纯净模式"、小米/OV 的"应用来自外部"校验、企业 MDM 策略 → 需玩家在系统设置里允许安装未知来源。
3. **安装包损坏**：下载不完整、传输中改名 → 用 md5 校验后重传。
4. **系统低于 Android 5.0**（minSdk 15 允许，但已极罕见）：仍可安装，只是部分新 API 不可用；不属于本补丁的目标。
5. **拿到的是旧包（targetSdk 19）**：Android 14+ 仍会报 `INSTALL_FAILED_DEPRECATED_SDK_VERSION`；测试机可临时 `adb install --bypass-low-target-sdk-block` 绕过。**历史说明：旧包 targetSdk 19 在 Android 14 上需要该参数，现已不需要**（补丁产物已是 24）；正式玩家请直接换 24 的包，无需任何参数。

> 注：若将来确认玩家全是 Android 14 且绝无 15/16，可把 `patch_client.py` 的 `TARGET_SDK` 改回 23，但 24 已覆盖 23 的全部场景，没有必要。
