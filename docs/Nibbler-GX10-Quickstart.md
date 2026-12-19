# Nibbler GX10 双模型中文控制台 · 0.4.4-gx10.2

适用华硕 Ascent GX10 / GB10，DGX OS 或 Ubuntu 24.04 ARM64。此为非官方社区移植版。安装包包含中文 WebUI、用户级 systemd 服务、ARM64 推理程序与 CUDA 13.5 静态运行时。保留原厂 NVIDIA 驱动，无需安装 Docker、Node.js、CUDA Toolkit 或编译器。

| 入口 | 默认端口 | 用途 | 查看密钥 |
| --- | --- | --- | --- |
| 中文控制台 | 8086 | 浏览器登录、启停引擎、模型管理、对话、修改配置 | `nibbler-gx10 web-key` |
| 推理 API | 8085 | 外部应用调用，只有引擎启动后可用 | `nibbler-gx10 key` |

**管理密钥可以控制服务和读取推理密钥，请只交给管理员。** 新装时两个端口默认监听所有 IPv4 接口，均为明文 HTTP。请仅在可信局域网使用，不要做公网端口映射。希望仅通过 SSH 访问时，先看第 3 节。

## 0.4.4-gx10.2 兼容修复

修复 gx10.1 在执行硬件自检前因驱动 API 13.0 小于运行时 13.5 而直接退出的问题。包仍使用 CUDA 13.5 静态运行时和原生 sm_121a 内核，无需为运行本包额外安装 Toolkit。相同 CUDA 主版本下会继续执行 GPU 探针。仅看到 trying minor version compatibility 属于提示，最终应看到 GX10 OK。若启动仍失败，请保留完整输出和 nvidia-smi 信息，尤其是失败的 CUDA 调用及错误码。不要照旧版提示安装 Windows 驱动。详见 [NVIDIA CUDA 小版本兼容说明](https://docs.nvidia.com/deploy/cuda-compatibility/latest/minor-version-compatibility.html)。

## 1. 安装或升级

将 deb 放到 GX10 主目录。在旧服务窗口按 Ctrl+C 停止旧引擎。若已运行 0.4.3 系列、0.4.4-gx10.1 或本版后台服务，先执行 `systemctl --user stop nibbler-gx10.service`。用原来下载模型的普通账户操作，保留旧模型、当前模型选择和 server.json。安装后由你选择何时启动管理端，安装脚本不会自行开放端口或下载权重。

```bash
cd "$HOME"
sudo apt install ./nibbler-gx10_0.4.4-gx10.2_arm64.deb
nibbler-gx10 --version
nibbler-gx10 check
nibbler-gx10 paths
nibbler-gx10 web-key
hostname -I
```

确认版本包含 `0.4.4-gx10.2`。复制管理密钥。若旧版手动设置了 HOST、PORT 或 NIBBLER_API_KEY，先阅读第 4 节。模型不在默认路径时，启动前按第 3 节设置 MODELS。

## 2. 打开 WebUI

### 推荐方式 · 后台运行

在 GX10 用户终端执行，以下 systemctl 命令不要加 sudo。

```bash
systemctl --user daemon-reload
systemctl --user enable nibbler-gx10.service
systemctl --user restart nibbler-gx10.service
systemctl --user status nibbler-gx10.service --no-pager
```

在 Windows 浏览器打开 `http://192.0.2.10:8086/`，把示例 IP 换成上一步显示的 GX10 局域网地址。GX10 本机可用 `http://127.0.0.1:8086/`。输入管理密钥，刷新页面后需要重新登录。引擎启动后，8085 根路径提供上游仪表盘。中文管理和模型切换仍使用 8086。

1. **从旧版升级**后请按 Ctrl+F5 刷新控制台。沿用现有模型目录和已保存的模型选择，无需重新下载。要用 Le-Labs，请按下一节选择版本卡片。首次安装时先运行「模型管理 → 硬件自检」。
2. 等待状态显示「推理就绪」。打开「在线对话」，发送“用一句话介绍太阳系”。进一步验收可在 GX10 运行 `nibbler-gx10 smoke`。
3. **修改设置**前先停止引擎。在「服务设置」修改端口、API Key、上下文、KV 缓存、并发、图片理解、下载镜像或随管理服务自动加载模型。保存后重新启动引擎。新密钥留空且不勾随机生成时，保留旧值。
4. 「运行概览」显示 GPU 读数、系统统一内存估算、活跃槽位、请求和速度。速度取自活跃槽位的合计，短请求可能落在采样间隔内。GPU 指标由 nvidia-smi 提供，不支持的指标显示暂无读数。统计随引擎重启重置。
5. 「在线对话」支持流式文本、多轮上下文、思考强度和图片。开启图片理解并重启后可选一张 JPEG / PNG，最多 6 MiB。整个会话请求含历史和编码后图片合计限 12 MiB，超限请开新对话。对话只保留在当前页面。
6. 「运行日志」保留当前管理进程最近 300 行。卸载模型会停止引擎并释放其资源，保留权重。校验、下载、自检、推理互斥。本版一次加载一个版本。

### 下载、切换和确认版本

| 版本 | 目录 | 分片 | 含共享文件的总量 |
| --- | --- | --- | --- |
| NVIDIA 官方版 | `qwen4-nvfp4/` | 4 | 10 个文件，约 48.44 GB |
| Le-Labs 破限制版 | `qwen4-lelabs/` | 11 | 17 个文件，约 48.44 GB |

两版共用 `dflash2/` 和 `w4/` 的三个文件。已安装官方版时，新增 Le-Labs 约需 **46.88 GB**，建议另留 55 GB。双版本完整目录约 **95.32 GB**。安装包不包含模型。下载前可使用 `df -h` 检查模型所在磁盘。

1. 停止当前引擎，进入「模型管理」。点击「Le-Labs 破限制版」卡片，只会选中下载或查看的对象，不会立刻更换正在运行的模型。
2. 点击「下载 / 续传」。中断后重新选中相同版本并再次点击即可。下载后检查 SHA-256。若已有本地文件，点击「SHA-256 校验」。首次使用 Le-Labs 和文件变更后必须通过校验。校验可能需要几分钟。
3. 点击「切换并加载」或「加载模型」。两个版本都已备齐时，可在运行中直接选择另一张卡片并确认切换。当前请求会中断，对话会清空。旧引擎退出后才加载新版本。
4. 等待「推理就绪」，确认对应卡片显示「运行中」。控制台在健康检查确认版本后才保存启动偏好。若新引擎启动失败，查看「运行日志」，再选择原版加载。不会自动恢复之前的推理会话。
5. 「卸载模型」只停止进程，不删除任何分片。需重启后自动加载时，在「服务设置」开启自动加载，详见第 3 节。

两版客户端模型 ID 均为 `qwen4-35b-a3b-nibbler`。可在 GX10 查看真实运行的版本，自定义端口时替换 8085。

```bash
curl -fsS http://127.0.0.1:8085/health | python3 -m json.tool
```

检查 `checkpoint` 为 `nvidia` 或 `lelabs`，实机推理还应显示 `engine` 为 `cuda`。网页偏好保存在 `~/.config/nibbler-gx10/checkpoint`，独立命令行默认仍为官方版。

**手动放置 Le-Labs** 时，只复制 config.json、tiktoken.model、tokenizer_config.json 和 11 个 model-*-of-00011.safetensors 至 qwen4-lelabs。不要将 lelabs-ablation.safetensors 放进权重目录，它是编辑参数，加载器会把它视为额外权重。分片 6 至 10 与原始 RadixArk 不同，勿混用。若某个文件校验失败，只移出报错文件或对应 .part，然后重新下载。下载清单锁定 [Le-Labs 版本](https://huggingface.co/Le-Labs/Qwen4-35B-A3B-Uncensored-NVFP4/tree/5b1710425fd1db617dd4a7dd2adce1fde2273468)，不执行仓库中的 Python 脚本。

**兼容性说明**　Le-Labs 使用自己的注意力输出投影和共享专家权重。此版在这些位置跳过官方 W4 侧文件，其他兼容矩阵仍可使用 W4。保留 DFlash 2。速度、实际输出及拒答率没有在 GB10 实测，不保证与官方版本相同或完全不拒答。

### 临时使用 · 前台运行

没有 systemd 用户会话，或只需临时体验时，在普通用户终端执行 `nibbler-gx10 web`。按 Ctrl+C 同时停止控制台和它启动的任务。前台与后台方式任选其一。WebUI 只管理自己启动的进程，不能接管手动运行的 start 或 up。

## 3. 后台管理、开机启动和端口

```bash
# 查看日志
journalctl --user -u nibbler-gx10.service -n 80 --no-pager
# 重启控制台，会中断所管理的引擎和下载
systemctl --user restart nibbler-gx10.service
```

默认在用户登录后启动管理服务。若要在系统启动后、用户尚未登录时运行，可选执行 `sudo loginctl enable-linger "$USER"`。此设置影响该用户的全部用户服务。若还需自动加载权重，在「服务设置」勾选对应选项并保存。首次开机前确保已下载模型且磁盘可用。

**自定义管理端口或模型位置**时，执行 `systemctl --user edit nibbler-gx10.service`，写入下列片段中需要的行。示例将管理端口改为 9086，目录必须是实际模型根目录；使用默认模型目录时删去 MODELS 行。

```ini
[Service]
Environment=WEB_PORT=9086
Environment=WEB_HOST=0.0.0.0
Environment=MODELS=/data/nibbler/models
```

保存后执行 `systemctl --user daemon-reload` 和 `systemctl --user restart nibbler-gx10.service`，再用新端口登录。前台方式可临时指定 `WEB_PORT=9086 nibbler-gx10 web`。API 端口和管理端口须不同。升级时如果原 API 已占 8086，请先改管理端口。

**仅通过 SSH 访问**时，在首次启动前先运行 `nibbler-gx10 config --host 127.0.0.1`，并在上面用户服务配置中仅设置 `Environment=WEB_HOST=127.0.0.1`，或用前台命令 `WEB_HOST=127.0.0.1 nibbler-gx10 web`。默认端口下，Windows PowerShell 执行以下命令并保留窗口。

```powershell
ssh -N -L 18086:127.0.0.1:8086 -L 18085:127.0.0.1:8085 user@gx10.example.org
```

按实际情况替换 SSH 用户名和主机名。浏览器访问 `http://127.0.0.1:18086/`，推理客户端填写 `http://127.0.0.1:18085/v1`。

### 密钥管理

配置默认在 `~/.config/nibbler-gx10/`，遵循 XDG_CONFIG_HOME。web.key 保存管理密钥，server.json 保存 API 地址、端口和推理密钥，web.json 保存网页启动参数。均为当前用户私有文件。忘记密钥时用文首命令查看。若管理密钥泄露，可停止管理服务后移走 web.key，再执行 `nibbler-gx10 web-key` 并重新启动。随后在控制台更换推理密钥。

## 4. 旧配置迁移与命令行模式

管理服务直接读取当前用户的 server.json，忽略 shell 中的 HOST、PORT、NIBBLER_API_KEY。若已用 gx10.3 的 config 命令保存过设置，无需导入。若使用命令行修改了配置，请重启管理服务以重新读取。下列 start 和 up 仅供独立命令行使用，请先停掉网页管理的引擎。

### 旧版手动配置过 API Key 的用户

如果之前在 `~/.bashrc` 中添加过 `source ~/.config/nibbler-gx10/env`，请注释掉这一行，避免下次打开终端时覆盖新版配置。旧版手动修改的 serve.sh 无需再次修改。

如需沿用当前终端的旧密钥和端口，**先执行下面的导入命令**。它不会在屏幕上打印密钥。想用新密钥可跳过导入。

```bash
if [ -n "${NIBBLER_API_KEY:-}" ]; then
  printf '%s\n' "$NIBBLER_API_KEY" | nibbler-gx10 config --port "${PORT:-8085}" --api-key-stdin
fi
```

确认导入成功后，在当前终端清除临时覆盖项。其他已打开的终端也需要清除或重新打开。

```bash
unset HOST PORT NIBBLER_API_KEY
```

### 单独使用 Le-Labs 命令行

以下命令按需选用。使用独立命令行前请先停止 WebUI 管理的引擎。其他命令使用同样的环境变量前缀。切回官方版用 `GX10_CHECKPOINT=nvidia` 或省略前缀。

```bash
# 下载并校验，不启动
GX10_CHECKPOINT=lelabs nibbler-gx10 fetch
# 校验已下载文件
GX10_CHECKPOINT=lelabs nibbler-gx10 verify
# 估算内存，然后启动
GX10_CHECKPOINT=lelabs nibbler-gx10 plan
GX10_CHECKPOINT=lelabs nibbler-gx10 start
```

也可直接执行 `GX10_CHECKPOINT=lelabs nibbler-gx10 up` 下载并启动。完整实机验收需先停机，执行 `GX10_CHECKPOINT=lelabs nibbler-gx10 accept`。

### 官方版命令行启动

使用默认端口和自动生成的密钥时，执行以下命令。第二条会显示完整密钥，请妥善保管。

```bash
nibbler-gx10 config
nibbler-gx10 key
```

如需自定义端口和密钥，执行 `nibbler-gx10 config --port 9090 --api-key`，在提示后输入密钥并回车。输入时屏幕不显示字符。建议使用至少 24 位随机字符，支持 1 至 512 个可见 ASCII 字符，不含空格。下文的 8085 需同步换成实际端口。

| 当前情况 | 在 GX10 执行 |
| --- | --- |
| 升级后已具备完整模型 | `nibbler-gx10 start` |
| 首次安装或下载中断 | `nibbler-gx10 up` |
| 中国大陆网络需要镜像 | `HF_ENDPOINT=https://hf-mirror.com nibbler-gx10 up` |

如果模型在自定义磁盘，先按下文设置 `MODELS`。启动后保留当前窗口，另开一个终端执行第 5 节的检查。

### 模型下载与复用

安装只写入程序和说明文件。首次运行 up 会检查端口、主机功能和 GPU，接着按固定模型清单校验并补齐缺失的权重，最后启动本地服务。官方版共 10 个文件，约 **48.44 GB**，建议为新下载预留 70 GB。官方版包括 NVIDIA Qwen4-35B-A3B NVFP4 四分片、DFlash 2 和 W4，不能换成任意 GGUF 或 Basalt 模型。模型授权见安装目录里的第三方声明。权重不随安装包分发。

如想先检查 GPU 而不下载模型，可单独执行 `nibbler-gx10 check`。如果探针报错，先排查驱动。看到 `GX10 OK` 只代表小型 GPU 运算通过，完整推理要等模型加载和生成。

### 旧模型与自定义目录

```bash
nibbler-gx10 paths
```

默认新目录为 `~/.local/share/nibbler-gx10/models`。启动器还会查看 `~/Nibbler-GX10-r2/models`、`~/Nibbler-GX10/models` 以及前两版安装前缀下的 models，优先使用匹配文件和下载进度较多的目录。不会移动文件，也不会把不同目录的分片拼在一起。

如果权重放在其他磁盘，请先指定包含 qwen4-nvfp4 或 qwen4-lelabs 以及 dflash2、w4 子目录的完整路径，再运行 up。新终端需要重新设置同一变量。

```bash
# 仅在自定义模型目录时使用。请改为自己的路径
export MODELS="/data/nibbler/models"
nibbler-gx10 up
```

网络中断可重跑 up 续传。默认从 Hugging Face 下载，需要镜像时可试 `HF_ENDPOINT=https://hf-mirror.com nibbler-gx10 up`。镜像需支持清单指定的提交和 Range，仍会校验 SHA-256。大小或散列不符时，仅将报错的文件或 .part 移出该模型目录，再重试。已备齐模型可离线执行 `nibbler-gx10 verify`。

### 修改已保存的配置

默认监听所有 IPv4 接口的 8085 端口。只在可信网络内运行，禁止公网端口映射。首次使用按用户生成随机密钥，保存在 ~/.config/nibbler-gx10/server.json，权限 600。配置目录遵循 XDG_CONFIG_HOME。不要以 sudo 运行服务。

- `nibbler-gx10 config` 显示保存的监听地址和端口，隐藏密钥。
- `nibbler-gx10 key` 查看当前环境将使用的密钥。
- `nibbler-gx10 config --port 9090 --api-key` 隐藏输入自定义密钥并保存。也可以只改其中一项。脚本可用 --api-key-stdin 从标准输入读一行。
- `nibbler-gx10 config --reset-key` 生成新随机密钥。
- `nibbler-gx10 config --host 127.0.0.1` 切换为本机。--host 0.0.0.0 恢复全网卡监听。
- HOST、PORT、NIBBLER_API_KEY 环境变量优先。旧版如已设置 ~/.bashrc 加载 env 文件，请移除对应加载行并执行 `unset HOST PORT NIBBLER_API_KEY` 后再使用保存的配置。
- 配置变更后先按 Ctrl+C 停止，再启动。下文示例假定默认端口。

## 5. 在 GX10 上验证服务

当第一个终端出现 `nibbler: engine,` 后保持运行。另开一个终端执行以下命令。健康信息中应有 `"engine":"cuda"`。smoke 还会提交真实请求并校验流式响应等接口。

```bash
curl -fsS http://127.0.0.1:8085/health
nibbler-gx10 smoke
curl -N http://127.0.0.1:8085/v1/chat/completions \
  -H "Authorization: Bearer $(nibbler-gx10 key)" \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen4-35b-a3b-nibbler","messages":[{"role":"user","content":"用两句话介绍太阳系。"}],"max_tokens":512,"stream":true}'
```

在第一个终端按 Ctrl+C 停止服务。日常启动只需一条命令，默认快速核对文件名和大小，不重新下载。

```bash
nibbler-gx10 start
```

如需每次启动时完整校验，可用 `VERIFY=1 nibbler-gx10 start`。已有模型首次运行 up 会完整读取和校验，可能需要一段时间。8085 被占用时改用 `PORT=18088 nibbler-gx10 start`，测试时同样设置 `PORT=18088 nibbler-gx10 smoke`，curl 地址也改为对应端口。

## 6. Windows 局域网连接

在 GX10 上运行 `hostname -I`，选取与 Windows 电脑同一局域网的 IPv4 地址。以下以文档专用地址 `192.0.2.10` 为例，请替换为真实地址。`0.0.0.0` 仅用于监听，客户端应填写 GX10 的实际地址。

| 客户端设置 | 示例 |
| --- | --- |
| 接口类型 | OpenAI Compatible |
| Base URL | `http://192.0.2.10:8085/v1` |
| 模型 ID | `qwen4-35b-a3b-nibbler` |
| API Key | 在 GX10 上执行 `nibbler-gx10 key`，将输出填入密钥框 |

在 Windows PowerShell 执行以下测试，先改 IP 和端口。第一条请求测试网络连通性，第二条使用密钥查询模型列表。输入密钥时不会显示明文。

```powershell
$base = 'http://192.0.2.10:8085'
Invoke-RestMethod "$base/health"
$secret = Read-Host 'API Key' -AsSecureString
$cred = [System.Management.Automation.PSCredential]::new('nibbler', $secret)
try {
    $headers = @{ Authorization = 'Bearer ' + $cred.GetNetworkCredential().Password }
    (Invoke-RestMethod "$base/v1/models" -Headers $headers).data.id
} finally {
    Remove-Variable headers, cred, secret -ErrorAction SilentlyContinue
}
```

看到 `qwen4-35b-a3b-nibbler` 表示模型列表鉴权成功。实际生成请用第 5 节的 `smoke` 验证。

## 7. 故障排查与验收

| 现象 | 处理方法 |
| --- | --- |
| 网页打不开 | 核对使用的是管理端口，查看 systemctl 用户服务状态，执行 `ss -lntp 'sport = :8086'` 和 `journalctl --user -u nibbler-gx10.service -n 80` |
| 无法连接用户总线 | 使用正常登录的 GX10 普通账户会话，或直接使用前台 web 命令 |
| 登录失败 | 使用运行管理服务的同一账户执行 `nibbler-gx10 web-key`，推理 API Key 无法登录 |
| 启动失败或端口占用 | 确认旧版 start 或 up 已停止，检查「运行日志」及 nvidia-smi |
| 修改配置后仍用旧值 | 查看 `nibbler-gx10 config` 的环境变量提示，清除覆盖项后停止并重启服务 |
| 端口被占用 | 用 `ss -lntp 'sport = :8085'` 检查监听进程，停止旧实例或设置其他端口 |
| 本机正常，Windows 超时 | 确认监听为 `0.0.0.0:8085`，再用 PowerShell 执行 `Test-NetConnection 192.0.2.10 -Port 8085`，检查 IP、网段和主机防火墙 |
| 健康检查正常，接口返回 401 | 健康检查允许匿名访问。用与启动服务相同的用户和环境查看密钥，更新客户端。重置密钥后记得重启服务 |
| 提示找不到模型 | 检查 `nibbler-gx10 paths`，确认模型根目录后执行 `nibbler-gx10 verify` |
| 配置文件权限异常 | 确认文件属于当前用户后执行 `chmod 600 ~/.config/nibbler-gx10/server.json` |

### 诊断命令

| 命令 | 用途 |
| --- | --- |
| `nibbler-gx10 --version` | 核对安装版本 |
| `nibbler-gx10 check` | 测试主机对齐读取、内存规划、NVFP4 运算、PDL、CUDA Graph 和主机映射写回 |
| `nibbler-gx10 fetch` | 探针通过后下载或校验模型，完成后退出 |
| `nibbler-gx10 plan` | 从已有模型头估算内存，不启动 GPU |
| `nibbler-gx10 run --chat '你好' -n 128` | 单次命令行生成，先停止服务 |
| `nibbler-gx10 accept` | 停止服务后执行完整实机验收，需要已下载的全部模型 |
| `nibbler-gx10 selftest` | 约 4.8 MB 分词文件加模拟 API 测试，不能据此判断 GPU 是否可用 |

accept 默认使用 18086 端口，顺序加载模型执行普通解码、投机解码和本地真实 API 测试，耗时较长。算术题要求答案以 42 开头，格式不同也可能触发失败。默认日志写入 `~/.local/state/nibbler-gx10/gx10-run.*`。不要同时启动多份服务。内存不足时先关闭其他推理程序，查看 `free -h`，可尝试 `KV_GIB=2 CTX=16384 SLOTS=1 nibbler-gx10 start`。默认配置为 32768 上下文、单槽、4 GiB KV 缓存。

本版交叉编译使用 GCC 14.2 和 CUDA 13.5。主机端程序使用 QEMU 和 Linux ARM64 运行库测试。已核对 Le-Labs 11 片文件头与索引的 124267 个张量，并用小型测试文件和模拟后端验证双向切换。缺少 GB10 实机，尚未确认真实 CUDA 执行、完整权重生成、速度与稳定性。硬件探针需要计算能力 12.1、48 个 SM、可映射主机内存以及兼容的 NVIDIA 驱动。驱动错误时先确认 `nvidia-smi` 正常，再按 GX10 的系统更新渠道处理。

## 8. 无管理员权限安装与卸载

此方式使用前台 web 命令，先以同一路径运行 web-key 获取密钥。已具备运行库时，可直接将同一个 deb 解压到用户目录，跳过系统安装。此方式不自动补充依赖。

```bash
cd "$HOME"
dpkg-deb -x ./nibbler-gx10_0.4.4-gx10.2_arm64.deb "$HOME/.local/opt/nibbler-gx10"
"$HOME/.local/opt/nibbler-gx10/usr/bin/nibbler-gx10" web
```

系统安装版先执行 `systemctl --user disable --now nibbler-gx10.service`，或停止前台进程。随后执行 `sudo apt remove nibbler-gx10`。用户目录解压版只需移走对应解压目录。模型、密钥配置和用户日志独立存储，卸载系统包会保留它们。系统版程序在 `/usr/lib/nibbler-gx10`，说明、许可证和构建信息在 `/usr/share/doc/nibbler-gx10`。

## 9. 在 GX10 上复测 160 tok/s

**先用原来的模型和标准模式建立基线。** 停止其他推理任务，保持单槽、32768 上下文、4 GiB KV，关闭图片理解。启动后等到「推理就绪」，先发一条短消息预热。进入「性能诊断 → 快速测试」，连续做三次，每次点击「下载最近报告」。按项目分别比较三次的中位数。管理端报告默认保存在 `~/.local/state/nibbler-gx10/spark-check/`。测试会占用推理资源，请避免其他客户端同时访问。

在同一账户的终端也可以测试正在运行的引擎。命令会读取当前 API 配置，无需把密钥写进命令行。每次换一个输出文件名以保留结果。命令行报告的 preset 取自 GX10_PRESET，未设置时为 unknown，网页报告自动标注该次启动的模式。

```bash
nibbler-gx10 spark-check --quick --out "$HOME/gx10-quick.json"
nibbler-gx10 spark-check --out "$HOME/gx10-full.json"
```

快速测试包括 C++ 新代码、中文自由写作、思考和 4K 读取。启用视觉时还会测图片。完整测试会尝试 32K 读取和四路并发，上下文小于 49152 或槽位少于 4 时分别跳过对应项目。默认配置跳过这两项是正常的。无需为了测试单路速度增加槽位。脚本拒绝对模拟引擎测速，报告保存在本机。

| 指标 | 怎样解读 |
| --- | --- |
| prose_zh.tok_s、write.tok_s | 分别是中文写作与 C++ 生成速度。相同模型、相同题目比较才有意义 |
| draft_accept | DFlash 草稿 token 被接受的比例。中文接受率低于代码时，两者速度可能明显不同。缺失表示没有可用统计 |
| read_4k、read_32k | 读取提示词的吞吐量，与输出速度分开看 |
| four_at_once | 四个请求的合计吞吐，不代表单路速度 |
| gpu_before、gpu_after | 测试前后 GPU 频率、温度、功耗等快照，依赖 nvidia-smi，不能单独证明持续降频 |

[官方基准](https://github.com/HelgeMagnusKeck/Nibbler/blob/v0.4.4/BENCHMARKS.md) 在 Windows ARM 的 RTX Spark N1X 上测得自由写作约 128–160 tok/s，新代码约 224–264 tok/s。平台、提示和语言与这里的测试不同。中文对话 160 tok/s 本身不足以判定异常。若代码也只有相似速度，先对照两版的接受率，再检查 GPU 频率、温度和后台负载。

### 选择性能模式

先停止引擎，进入「服务设置 → 性能模式」，保存后重新加载。每次只改变一个选项，测试后切回「标准」即可恢复。以下环境变量用于命令行启动。

| 模式 | 命令行 | 适用场景 |
| --- | --- | --- |
| 标准 | `GX10_PRESET=standard nibbler-gx10 start` | 默认保留旧启动参数，建议先测这一档 |
| 代码改写 | `GX10_PRESET=edit nibbler-gx10 start` | 宽复制、QSA key16 和 8192 快照间隔，约多占 0.6 GB。用同一份文件做少量改写复测，新写代码不代表改写速度 |
| 快速预填充 | `GX10_PRESET=fast nibbler-gx10 start` | 在改写参数上增加 KV8 及预填充优化，部分数值精度变化，重点观察长提示读取和输出质量 |

如需比较官方版与 Le-Labs，固定标准模式，分别加载后重复上述流程。报告中的 health.checkpoint 用于确认实际模型。两版共用草稿模型，接受率可能不同。不要用概览页瞬时峰值代替单次完成请求的生成速度。
