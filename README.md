# Nibbler GX10

面向 ASUS Ascent GX10（NVIDIA GB10）的 Linux ARM64 本地推理服务。基于 [Nibbler v0.4.4](https://github.com/HelgeMagnusKeck/Nibbler/tree/v0.4.4) 开发，提供中文 WebUI、双模型管理和 Debian 打包脚本。当前社区版本为 `0.4.4-gx10.2`，由社区独立维护。

[安装与升级](docs/Nibbler-GX10-Quickstart.md) · [模型清单](installer/models.json) · [上游与变更](docs/UPSTREAM.md) · [MIT 许可证](LICENSE)

## 功能

- 在浏览器中下载、续传、校验和切换 NVIDIA 与 Le-Labs 两套 Qwen4-35B-A3B NVFP4 权重。两版共享 DFlash 2 和 W4 文件，一次加载一个版本。
- 管理引擎启停、自动加载、上下文、并发槽位和图片理解。提供流式聊天、服务日志及运行指标。
- 提供 OpenAI 兼容接口。推理 API Key 与管理密钥独立，可配置监听地址与端口。
- 使用内置 Spark 检查对比中文写作、代码生成、DFlash 接受率及提示读取速度，支持导出本地 JSON 报告。

## 运行环境

| 项目 | 要求 |
| --- | --- |
| 平台 | Linux aarch64，Ubuntu 24.04 或相应 DGX OS |
| 硬件 | GB10，CUDA 计算能力 12.1，目标架构 `sm_121a` |
| 存储 | 单模型建议至少 55 GB 可用空间，两版共存建议 110 GB |
| 驱动 | CUDA 13.x 或更高的驱动 API，具体功能用 `nibbler-gx10 check` 验证 |

仓库不包含模型、驱动或编译工具链。已有安装包时可以跳过编译，直接参阅 [Quickstart](docs/Nibbler-GX10-Quickstart.md)。

## 在 GX10 上构建

先安装 CUDA Toolkit 13.5，确认 CMake ≥ 3.28。以下命令在仓库根目录中执行。根据实际位置调整 `CUDA_HOME`。

```bash
sudo apt install build-essential g++-14 cmake ninja-build libcurl4-openssl-dev python3 dpkg-dev curl
export CUDA_HOME=/usr/local/cuda
JOBS=4 bash package.sh
sudo apt install ./dist/nibbler-gx10_0.4.4-gx10.2_arm64.deb
nibbler-gx10 check
```

## 启动中文控制台

默认管理端口为 8086，推理端口为 8085。新安装默认绑定 `0.0.0.0`，使用明文 HTTP。管理密钥能控制引擎和读取推理密钥，请避免公网暴露。以下前台启动示例将两个服务限制在本机，第一条命令会保存 API 监听地址。

```bash
nibbler-gx10 config --host 127.0.0.1
nibbler-gx10 web-key
WEB_HOST=127.0.0.1 nibbler-gx10 web
```

打开 [中文控制台](http://127.0.0.1:8086/)，输入管理密钥。在「模型管理」选择版本，下载校验后加载。推理就绪后，客户端可使用下列参数。

| 设置 | 值 |
| --- | --- |
| Base URL | `http://127.0.0.1:8085/v1` |
| Model | `qwen4-35b-a3b-nibbler` |
| API Key | 用 `nibbler-gx10 key` 查看 |

后台服务、SSH 隧道、局域网访问及性能模式详见 [中文教程](docs/Nibbler-GX10-Quickstart.md)。

## 测试

在装有 Bash、Python 3.10+ 和 Node.js 的 Linux 环境中运行 `bash tests/offline.sh`。这组测试使用临时文件和本地模拟服务，无需显卡或模型。GitHub Actions 执行同一组检查。

在真实 GPU 服务就绪后，可执行 `nibbler-gx10 spark-check --quick`。不同设备、模型和任务的速度会有差异。提交问题时请附上版本、硬件、驱动和复现步骤，先删除日志中的用户名、密钥、主机地址和对话内容。

## 许可

保留上游 MIT 许可证与[第三方声明](docs/THIRD-PARTY-NOTICES.md)。模型权重由用户另行下载，适用各模型仓库的许可条款。请分别查看 [NVIDIA](https://huggingface.co/nvidia/Qwen4-35B-A3B-NVFP4) 和 [Le-Labs](https://huggingface.co/Le-Labs/Qwen4-35B-A3B-Uncensored-NVFP4) 的模型说明。
