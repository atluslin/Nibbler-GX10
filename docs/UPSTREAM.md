# 上游与变更记录

本项目从 [HelgeMagnusKeck/Nibbler v0.4.4](https://github.com/HelgeMagnusKeck/Nibbler/tree/3bf184a49ffbdcd3399409a2312cc139c86b1cbb) 提取 Linux 推理服务、CUDA 内核、模型加载和构建所需的第三方组件。Windows 应用、上游大型测试数据和独立安装器未收录。

## 0.4.4-gx10.2

恢复 GX10 上的 CUDA 小版本兼容检测。保留跨主版本最低要求和真实 CUDA 错误检查。硬件识别采用计算能力 12.1、48 SM 和可映射主机内存，不依赖 integrated 标志。探针和引擎共用此逻辑。

## 0.4.4-gx10.1

- 参考 [DGX Spark PR #2](https://github.com/HelgeMagnusKeck/Nibbler/pull/2) 的实机记录和[分支提交](https://github.com/radhakrisri/Nibbler/commit/1c78adb3f9f59d90eba9a87af57d33f00a1b1418)。沿用上游的 ARM 有符号 char、浮点收缩设置与 Linux 读盘回退。
- 在 `src/` 中接入鉴权、版本和模型选择。Le-Labs 的 gdn_out、shared 和 attn_o 使用对应检查点的权重。
- `gx10/` 包含硬件探针、模型校验和运行脚本。[上游 spark-check.py](https://github.com/HelgeMagnusKeck/Nibbler/blob/v0.4.4/installer/linux/spark-check.py) 在本项目中扩展了 API 密钥、中文写作、按配置跳过不适用测试及 JSON 报告功能。
- `web/` 提供中文控制台。`packaging/` 包含启动器、用户级 systemd 单元与 Debian 元数据。
- 原生构建默认使用本机 CPU 优化。交叉构建使用 GCC 14.2、generic+crypto 和 CUDA 13.5。两种构建的二进制文件可能不同。
- [上游基准](https://github.com/HelgeMagnusKeck/Nibbler/blob/v0.4.4/BENCHMARKS.md) 的硬件和系统与 GX10 不同，请以本机测试结果为准。
