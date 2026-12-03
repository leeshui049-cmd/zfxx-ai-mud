#!/usr/bin/env bash
# =============================================================================
# ZFXX 安卓客户端最小补丁构建脚本
#   去注册手机号/邮箱必填 + 服务端接入地址参数化 + 重签名
#
# 用法:
#   ZFXX_MOBILE_HOST=198.18.228.125:8080 ./build_patched_client.sh
#   ./build_patched_client.sh --host 198.18.228.125:8080
#   ./build_patched_client.sh --host host:port --apk <原件> --out <产物>
#
# 流程: apktool d -> patch_client.py -> apktool b -> zipalign -> apksigner
# 产物: 默认 tmp/zfxx_client_patched.apk
# 签名: 首次运行自动用 keytool 生成测试证书（keystore/，已 .gitignore 排除）
# 原件: 只读取拷贝，绝不修改原 APK
# =============================================================================
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

# ---- 参数与默认值 -----------------------------------------------------------
HOST="${ZFXX_MOBILE_HOST:-}"
SRC_APK="${ZFXX_CLIENT_APK:-$REPO_ROOT/client/original/天宫仙武mud.apk}"
OUT_APK="${ZFXX_OUT_APK:-$REPO_ROOT/client/zfxx_client_patched.apk}"

APKTOOL_JAR="${ZFXX_APKTOOL_JAR:-}"
BUILD_TOOLS="${ZFXX_BUILD_TOOLS:-}"
KEYTOOL="${ZFXX_KEYTOOL:-keytool}"

usage() {
  cat >&2 <<'EOF'
用法: build_patched_client.sh [选项]

  --host HOST[:PORT]  服务端接入地址，拼成 http://HOST/（默认读环境变量 ZFXX_MOBILE_HOST）
  --apk  PATH         原版 APK（只读，默认 client/original/天宫仙武mud.apk，需自备）
  --out  PATH         产物 APK（默认 client/zfxx_client_patched.apk）
  -h, --help          显示本帮助

需要环境变量（重建客户端时才用）：
  ZFXX_APKTOOL_JAR    apktool.jar 路径
  ZFXX_BUILD_TOOLS    Android build-tools 目录（含 zipalign/apksigner/aapt）
  ZFXX_KEYTOOL        keytool 路径（默认 PATH 里的 keytool）

示例:
  ZFXX_MOBILE_HOST=192.0.2.10:8080 ./build_patched_client.sh
  ./build_patched_client.sh --host 192.0.2.10:8080 --out client/zfxx_client_patched.apk
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --host) HOST="${2:-}"; shift 2 ;;
    --apk)  SRC_APK="${2:-}"; shift 2 ;;
    --out)  OUT_APK="${2:-}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "未知参数: $1" >&2; usage; exit 2 ;;
  esac
done

fail() { echo "FAIL: $*" >&2; exit 1; }

[ -n "$HOST" ] || { echo "FAIL: 未指定服务端地址（--host 或环境变量 ZFXX_MOBILE_HOST）" >&2; usage; exit 2; }
if ! [[ "$HOST" =~ ^[A-Za-z0-9._-]+(:[0-9]{1,5})?$ ]]; then
  fail "host 格式不合法: '$HOST'（应形如 198.18.228.125:8080，不要带 http:// 或路径）"
fi
[ -f "$SRC_APK" ] || fail "原件不存在: $SRC_APK（用 --apk 或 ZFXX_CLIENT_APK 指定）"
[ -n "$APKTOOL_JAR" ] || fail "未设置 ZFXX_APKTOOL_JAR（apktool.jar 路径）"
[ -n "$BUILD_TOOLS" ] || fail "未设置 ZFXX_BUILD_TOOLS（Android build-tools 目录）"
[ -f "$APKTOOL_JAR" ] || fail "apktool.jar 不存在: $APKTOOL_JAR"
[ -x "$BUILD_TOOLS/zipalign.exe" ] || fail "zipalign 不存在: $BUILD_TOOLS/zipalign.exe"
[ -x "$BUILD_TOOLS/apksigner.bat" ] || fail "apksigner 不存在: $BUILD_TOOLS/apksigner.bat"
[ -x "$BUILD_TOOLS/aapt.exe" ] || fail "aapt 不存在: $BUILD_TOOLS/aapt.exe"
command -v "$KEYTOOL" >/dev/null 2>&1 || fail "找不到 keytool（用 ZFXX_KEYTOOL 指定）"
command -v java >/dev/null 2>&1 || fail "PATH 中找不到 java（需要 JDK 11）"

# ---- Python (`py -3`) -------------------------------------------------------
PY_BIN="${ZFXX_PYTHON:-py}"
PY_ARGS=()
if [ "$PY_BIN" = "py" ]; then PY_ARGS=(-3); fi
"$PY_BIN" "${PY_ARGS[@]}" --version >/dev/null 2>&1 || fail "Python 不可用（$PY_BIN ${PY_ARGS[*]:-}）"
export PYTHONIOENCODING=utf-8

# ---- 命令执行封装（逐段核对退出码） -----------------------------------------
run() {
  echo "+ $*"
  local rc=0
  "$@" || rc=$?
  if [ "$rc" -ne 0 ]; then
    echo "FAIL: 命令退出码 $rc: $*" >&2
    exit "$rc"
  fi
}

# 口令类命令只打印描述，不打印含密钥的参数
run_secret() {
  local desc="$1"; shift
  echo "+ $desc"
  local rc=0
  "$@" || rc=$?
  if [ "$rc" -ne 0 ]; then
    echo "FAIL: $desc（退出码 $rc）" >&2
    exit "$rc"
  fi
}

WORK="$SCRIPT_DIR/_work"
KS_DIR="$SCRIPT_DIR/keystore"
KS="$KS_DIR/zfxx-test.jks"
PROPS="$KS_DIR/keystore.properties"

echo "==> 原件: $SRC_APK"
echo "==> 产物: $OUT_APK"
echo "==> 地址: http://$HOST/"

# ---- 1. 只读拷贝 + 解包 -----------------------------------------------------
rm -rf "$WORK"
mkdir -p "$WORK"
run cp "$SRC_APK" "$WORK/original.apk"
if command -v md5sum >/dev/null 2>&1; then md5sum "$WORK/original.apk" | sed 's/^/    原件 md5: /'; fi

echo
echo "==> [1/6] apktool 解包"
run java -jar "$APKTOOL_JAR" d "$WORK/original.apk" -o "$WORK/unpacked" -f

# ---- 2. 应用补丁 ------------------------------------------------------------
echo
echo "==> [2/6] 应用补丁"
run "$PY_BIN" "${PY_ARGS[@]}" "$SCRIPT_DIR/patch_client.py" --root "$WORK/unpacked" --host "$HOST"

# ---- 3. 补丁后即时审计（构建前拦截） ---------------------------------------
echo
echo "==> [3/6] 补丁后审计"
old_host_hits="$(grep -rho --include='*.smali' '124\.221\.94\.86' "$WORK/unpacked" 2>/dev/null | wc -l | tr -d ' ')"
echo "    旧 host 124.221.94.86 残留: $old_host_hits 处（预期 0）"
[ "$old_host_hits" -eq 0 ] || fail "旧 host 仍有残留: $old_host_hits 处"

host_hits="$(grep -rho --include='*.smali' "http://$HOST/" "$WORK/unpacked" 2>/dev/null | wc -l | tr -d ' ')"
echo "    新 host URL: $host_hits 处（预期 12）"
[ "$host_hits" -eq 12 ] || fail "新 host URL 数异常: $host_hits != 12"

mobistj_hits="$(grep -rho --include='*.smali' "http://$HOST/mobistj/" "$WORK/unpacked" 2>/dev/null | wc -l | tr -d ' ')"
echo "    其中 /mobistj/ 接口: $mobistj_hits 处（预期 10）"
[ "$mobistj_hits" -eq 10 ] || fail "/mobistj/ 接口数异常: $mobistj_hits != 10"

# P5: targetSdk 必须在 [24, 28)：24 起 Android 15 才允许安装，28 起默认禁止明文 HTTP
TARGET_SDK_HITS="$(sed -n "s/^[[:space:]]*targetSdkVersion:[[:space:]]*'\\{0,1\\}\\([0-9]\\+\\)'\\{0,1\\}[[:space:]]*$/\\1/p" "$WORK/unpacked/apktool.yml" | head -1)"
echo "    targetSdkVersion: ${TARGET_SDK_HITS:-?}（要求 24 <= targetSdk < 28）"
[ -n "$TARGET_SDK_HITS" ] || fail "apktool.yml 中解析不到 targetSdkVersion"
[ "$TARGET_SDK_HITS" -ge 24 ] || fail "targetSdk=$TARGET_SDK_HITS < 24：Android 15 会拒绝安装（INSTALL_FAILED_DEPRECATED_SDK_VERSION）"
[ "$TARGET_SDK_HITS" -lt 28 ] || fail "targetSdk=$TARGET_SDK_HITS >= 28：默认禁止明文 HTTP，客户端连不上 http://$HOST/"

# ---- 4. 重新打包 ------------------------------------------------------------
echo
echo "==> [4/6] apktool 重新打包"
run java -jar "$APKTOOL_JAR" b "$WORK/unpacked" -o "$WORK/unsigned.apk"

echo
echo "==> [5/6] zipalign 4 字节对齐"
run "$BUILD_TOOLS/zipalign.exe" -p -f 4 "$WORK/unsigned.apk" "$WORK/aligned.apk"

# ---- 5. 签名（首次自动生成测试证书） ---------------------------------------
echo
echo "==> [6/6] apksigner 签名"
if [ ! -f "$KS" ] || [ ! -f "$PROPS" ]; then
  echo "    首次运行：生成测试签名证书（仅用于本地安装验证，非正式发布证书）"
  mkdir -p "$KS_DIR"
  SIGN_PASS="$("$PY_BIN" "${PY_ARGS[@]}" -c 'import secrets;print(secrets.token_urlsafe(18))')"
  printf 'storepass=%s\nkeypass=%s\nalias=zfxx\n' "$SIGN_PASS" "$SIGN_PASS" > "$PROPS"
  chmod 600 "$PROPS" 2>/dev/null || true
  run_secret "keytool -genkeypair -keystore keystore/zfxx-test.jks -alias zfxx (-dname CN=ZFXX Test, ...)" \
    "$KEYTOOL" -genkeypair -keystore "$KS" -alias zfxx -keyalg RSA -keysize 2048 -validity 3650 \
      -storepass "$SIGN_PASS" -keypass "$SIGN_PASS" \
      -dname "CN=ZFXX Test, OU=Dev, O=ZFXX, C=CN"
else
  echo "    复用已有测试签名: keystore/zfxx-test.jks"
fi
STORE_PASS="$(sed -n 's/^storepass=//p' "$PROPS")"
ALIAS="$(sed -n 's/^alias=//p' "$PROPS")"
[ -n "$STORE_PASS" ] && [ -n "$ALIAS" ] || fail "读取 keystore.properties 失败: $PROPS"

mkdir -p "$(dirname "$OUT_APK")"
rm -f "$OUT_APK"
run_secret "apksigner sign --ks keystore/zfxx-test.jks --out $OUT_APK ..." \
  "$BUILD_TOOLS/apksigner.bat" sign --ks "$KS" \
    --ks-pass "pass:$STORE_PASS" --key-pass "pass:$STORE_PASS" --ks-key-alias "$ALIAS" \
    --out "$OUT_APK" "$WORK/aligned.apk"

# ---- 6. 静态验收 ------------------------------------------------------------
echo
echo "==> 静态验收"
run "$BUILD_TOOLS/apksigner.bat" verify --print-certs "$OUT_APK"
run "$BUILD_TOOLS/zipalign.exe" -c 4 "$OUT_APK"
echo "+ aapt dump badging <原件拷贝> > $WORK/badging_original.txt"
# 注意: aapt 无法打开含中文的路径，这里用同字节拷贝 _work/original.apk（md5 已在上面打印）
"$BUILD_TOOLS/aapt.exe" dump badging "$WORK/original.apk" > "$WORK/badging_original.txt" 2>&1 || fail "aapt 读取原件失败"
echo "+ aapt dump badging $OUT_APK > $WORK/badging_patched.txt"
"$BUILD_TOOLS/aapt.exe" dump badging "$OUT_APK" > "$WORK/badging_patched.txt" 2>&1 || fail "aapt 读取产物失败"
ORIG_LINE="$(head -1 "$WORK/badging_original.txt")"
NEW_LINE="$(head -1 "$WORK/badging_patched.txt")"
echo "    原件: $ORIG_LINE"
echo "    产物: $NEW_LINE"
[ "$ORIG_LINE" = "$NEW_LINE" ] || fail "包名/版本信息发生变化"
echo "    包名/版本一致 ✔"

# P5 产物复核: 最终 APK 的 targetSdk 与补丁目录一致，且 minSdk 未被改动
BADGE_TS="$(tr -d '\r' < "$WORK/badging_patched.txt" | sed -n "s/^targetSdkVersion:'\\([0-9]\\+\\)'$/\\1/p" | head -1)"
echo "    产物 targetSdkVersion: ${BADGE_TS:-?}（补丁目录 $TARGET_SDK_HITS）"
[ "$BADGE_TS" = "$TARGET_SDK_HITS" ] || fail "产物 targetSdk=$BADGE_TS 与 apktool.yml=$TARGET_SDK_HITS 不一致"
ORIG_MIN="$(tr -d '\r' < "$WORK/badging_original.txt" | sed -n "s/^sdkVersion:'\\([0-9]\\+\\)'$/\\1/p" | head -1)"
NEW_MIN="$(tr -d '\r' < "$WORK/badging_patched.txt" | sed -n "s/^sdkVersion:'\\([0-9]\\+\\)'$/\\1/p" | head -1)"
echo "    minSdkVersion 原件 $ORIG_MIN / 产物 $NEW_MIN"
[ "$ORIG_MIN" = "$NEW_MIN" ] || fail "minSdkVersion 被改动: $ORIG_MIN -> $NEW_MIN"
echo "    targetSdk 门槛 ✔（Android 14+ 可安装，明文 HTTP 保留）"

echo
echo "==> 完成"
ls -l "$OUT_APK"
echo "产物: $OUT_APK"
echo "中间产物: $WORK （_work/，不入库）"
echo "测试签名: $KS_DIR （keystore/，不入库）"
