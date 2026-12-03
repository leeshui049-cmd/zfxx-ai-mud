# client/ —— 补丁版安卓客户端

`zfxx_client_patched.apk` 是已打补丁、已重签名的安装包（约 3.3 MiB）：

- 服务端地址参数化 + 自动发现注入（UDP 45871）；
- 登录页「添加区服」；
- 安装下限提升到 targetSdk 24（Android 14/15 可装）。

直接安装即可；玩家与服主在同一局域网时无需填 IP。

## 自行重建

补丁工具在 [`tools/client_patch/`](../tools/client_patch/)，需要：

- 自备**上游原版 APK**（本仓库不再分发原件）；
- JDK 11、apktool、Android build-tools；
- 环境变量：`ZFXX_APKTOOL_JAR`、`ZFXX_BUILD_TOOLS`、`ZFXX_KEYTOOL`（可选，默认 PATH 里的 keytool）。

```bash
ZFXX_MOBILE_HOST=192.0.2.10:8080 \
ZFXX_APKTOOL_JAR=/path/to/apktool.jar \
ZFXX_BUILD_TOOLS=/path/to/build-tools/35.0.0 \
./tools/client_patch/build_patched_client.sh --apk /path/to/original.apk
```

产物默认写到 `client/zfxx_client_patched.apk`。签名用脚本首次运行自动生成的测试证书（`tools/client_patch/keystore/`，已 `.gitignore`）。

## 已知限制

- targetSdk 24 下客户端内置更新（`file://`）不可用；请用服主提供的 APK 覆盖安装。
- 原版 APK 的版权归上游，见 [`PROVENANCE.md`](../PROVENANCE.md)。
