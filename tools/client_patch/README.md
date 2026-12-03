# ZFXX 安卓客户端最小补丁构建

对官方客户端 APK 打最小补丁，使其适配 ZFXX 自建服务端：

1. **注册不再要求手机号/邮箱**（删除对应非空校验，注册页隐藏这两个输入框）；
2. **服务端接入地址参数化**：全量替换硬编码的 `http://124.221.94.86/` 为构建参数
   `http://<HOST>/`（`<HOST>` 形如 `198.18.228.125:8080`）；
3. 重新打包、4 字节对齐、用测试证书重签名，产出可直接安装的 APK。

不改包名、应用名、图标，不动游戏逻辑与 ESC 协议；唯一的清单级改动是 P5 把 targetSdk 19 → 24（安装门槛，见下）。

## 前置条件

| 依赖 | 默认路径（可用环境变量覆盖） |
| --- | --- |
| JDK 11（`java` 在 PATH） | Zulu 11，`java -version` 可用即可 |
| apktool 3.x jar | `ZFXX_APKTOOL_JAR`，默认 `<TOOLS>/CJQYZ/.local/tools/apktool/apktool.jar` |
| Android build-tools（含 zipalign/apksigner/aapt） | `ZFXX_BUILD_TOOLS`，默认 `<TOOLS>/CJQYZ/.local/android-sdk/build-tools/35.0.0` |
| keytool | `ZFXX_KEYTOOL`，默认 `C:/Program Files/Zulu/zulu-11/bin/keytool.exe` |
| Python 3 | 命令 `py -3`（可用 `ZFXX_PYTHON` 改为 `python3`） |

shell 用 bash（Windows 下为 Git Bash / MSYS bash）。

## 用法

```bash
cd zfxx_next/tools/client_patch

# 方式一：环境变量
ZFXX_MOBILE_HOST=198.18.228.125:8080 ./build_patched_client.sh

# 方式二：命令行参数
./build_patched_client.sh --host 198.18.228.125:8080

# 指定原件与产物
./build_patched_client.sh --host 198.19.0.5:8080 \
  --apk "<UPSTREAM_ROOT>/123/天宫仙武mud.apk.1" \
  --out tmp/zfxx_client_patched.apk
```

参数说明：

| 参数 | 说明 | 默认 |
| --- | --- | --- |
| `--host HOST[:PORT]` | 服务端接入地址，脚本拼成 `http://HOST/`；不带 `http://`、不带路径 | 读环境变量 `ZFXX_MOBILE_HOST`，未设置则报错退出 |
| `--apk PATH` | 原版 APK（**只读**，脚本先拷贝到 `_work/`） | `<UPSTREAM_ROOT>/123/天宫仙武mud.apk.1` |
| `--out PATH` | 产物 APK | `tmp/zfxx_client_patched.apk` |

一条命令完成：解包 → 打补丁 → 重打包 → zipalign → apksigner 签名 → 静态验收。
任一步失败立即以非 0 退出码终止，不会产出"看起来成功"的 APK。

## 补丁清单

补丁由 `patch_client.py` 应用（所有锚点精确匹配，命中失败即报错）：

| 编号 | 位置 | 改动 | 对应 jadx |
| --- | --- | --- | --- |
| P0 | `res/drawable-hdpi-v4/mengban.png` | 实为 JPEG 却用 `.png` 扩展名，改回 `.jpg`（**只改名，图片字节不变**）。aapt2 编译期校验 PNG 签名，不改则无法打包 | — |
| P1 | `smali/com/zwyouto/main/logind$2.smali::checkreg()` | 删除 `regemail`、`regphone` 两个"非空"校验块；保留 `regid`/`regpass`/`regpass2` 非空与"两次密码一致" | `logind.java:604` |
| P2 | `res/layout/loginx.xml` | 注册页"手机号""邮箱"两行容器加 `android:visibility="gone"` | `logind.java:604` 对应 UI |
| P3 | 全部 `smali/**`（12 个文件） | `http://124.221.94.86/` → `http://<HOST>/`，共 12 处（`/mobistj/` 接口 10 处 + `/mud/upload.php`、`/upload.php` 各 1 处） | `logind.java:404/620/662/825`、`ucenter.java:173/215/256/297/398`、`mudmaind.java:986/1207/3299` |
| P5 | `apktool.yml` 的 `sdkInfo.targetSdkVersion` | `19` → `24`（`minSdkVersion` 保持原件 `15`），产物审计 `24 <= targetSdk < 28`；24 低于 28 保留明文 HTTP | — |

注册请求仍带 `&phone=&email=`，因为两个输入框被隐藏后 `getText()` 恒为空字符串，
所以 MD5 签名键退化为 `MD5(id + pass + "AP4s3dF5")`，与服务端"手机/邮箱冗余"的约定一致。

## 产物

| 路径 | 说明 |
| --- | --- |
| `tmp/zfxx_client_patched.apk` | 最终可安装 APK（默认路径） |
| `_work/unpacked/` | 解包 + 补丁后的工程目录（可复查 smali/res） |
| `_work/unsigned.apk`、`_work/aligned.apk` | 未签名 / 已对齐中间产物 |
| `_work/badging_original.txt`、`_work/badging_patched.txt` | 原件与产物的 `aapt dump badging` |
| `keystore/zfxx-test.jks`、`keystore/keystore.properties` | 首次运行自动生成的测试签名与口令 |

`_work/`、`keystore/`、`*.apk`、`*.jks` 已由 `.gitignore` 排除，不入库。

## 签名与安装

- 首次运行用 `keytool` 自动生成 RSA 2048 测试证书（有效期 3650 天），口令随机生成后
  写入 `keystore/keystore.properties`，仅本机使用；**不是正式发布证书**。
- 重签名后与官方包签名不同，安装前需先卸载旧版（`adb uninstall com.jhxk.mudsns`）。
- 补丁产物 targetSdk = 24（P5 从原件 19 抬高），Android 14/15 上**直接安装即可**，不需要 `--bypass-low-target-sdk-block`：

```bash
adb install -r tmp/zfxx_client_patched.apk
```

> 历史说明：旧包 targetSdk 19 在 Android 14 上需要 `--bypass-low-target-sdk-block`，现已不需要。

## 重建 / 复现

脚本每次运行都会：清空 `_work/` → 从原件重新解包 → 重新应用全部补丁 → 重新打包签名，
因此结果可重复。换服务端地址只需改 `--host` 重跑，不需要手工改 smali。

```bash
# 完整重建（换地址）
./build_patched_client.sh --host 198.19.0.5:8080
```

## 验证

静态验收由脚本自动完成并打印：

- `apktool b` 退出码 0；
- `apksigner verify --print-certs` 通过并打印证书摘要；
- `zipalign -c 4` 对齐检查通过；
- `aapt dump badging` 首行（包名/versionCode/versionName）与原件逐字一致；
- 补丁后 `smali/` 中旧 host 残留 0 处、新 host 12 处（`/mobistj/` 10 处）。

**未做真机验证**：安装、启动、注册流程联调由 Lead 在有设备的环境完成。

## 已知风险 / 注意

1. **重签名**：与原厂证书不同，属于"第三方重打包"，部分 ROM 或安全策略可能拦截；
   正式分发应换用自有发布证书（替换 `keystore/` 内容）。
2. **targetSdk 24**：P5 已从原件 19 抬到 24，Android 14/15 直接安装；只有旧包（19）在 Android 14+ 仍需 `--bypass-low-target-sdk-block`（历史说明，见上）。
3. **P0 图片改名**：`mengban` 资源名与资源 ID 不变（`0x7f020038`），仅文件扩展名变化，
   不影响运行时图片解码。
4. **P2 隐藏行**：两个输入框所在行被 `gone`，行间两条 1dp 分割线仍保留，注册页可能出现
   一条略粗的分割线（纯视觉，不影响功能）。
5. **服务端契约**：客户端注册仍会发送空的 `phone`、`email` 参数，服务端需允许为空；
   `key` 校验为 `MD5(id + pass + "AP4s3dF5")`。
6. 客户端内 `mudmaind` 的 `/mud/upload.php`、`/upload.php` 也随 host 一起替换到新服务器，
   若新服务端不提供上传接口，相关功能（如头像/存档上传）会失败，但不影响登录与游戏主流程。
