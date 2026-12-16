# Java 签名与传输协议 v1

> 2026-12-15 · 对应 [runner.py](../../deploy/java-backend/cd/runner.py)、[protocol.py](../../deploy/java-backend/cd/protocol.py)、[image.py](../../deploy/java-backend/cd/image.py) 和[受限入口](../../deploy/java-backend/cd/receive)。

## 签名对象

Runner 使用本次发布返回的 Digest 校验 GHCR 完整 SHA 标签的原始 manifest、Docker-Content-Digest 响应头和各 blob。仅接受单平台 OCI v1 或 Docker schema 2，检查 linux/amd64、用户 10001:10001、仓库 source、title、revision 与 version。重新获取原始字节可避免 docker save 重组后改变注册表摘要。服务端不需要 GHCR 凭据。

manifest.json 使用 Python JSON 排序键、紧凑分隔符、ASCII 转义、禁止 NaN，结尾一个 LF。验签后重建期望对象并逐字节比较，拒绝重复键、附加字段和非规范编码。

| 字段 | 校验 |
| --- | --- |
| protocol_version、project、service、environment | 整数 1、TeachingAidSystem、java-backend、production |
| commit_sha、deployment_id | 与请求一致，40 位小写十六进制、gha-运行号-尝试号 |
| image、image_digest | ghcr.io/nanxun00/teaching-aid-java 和 sha256 加冒号及 64 位小写十六进制 |
| architecture、build_time | linux/amd64 和镜像 config.created 含时区时间 |
| files | image.pack、allowed-versions 的 SHA256 十六进制 |
| approved | deploy.sh、engine.py、protocol.py、image.py、receive 和 release-compose.yaml 的 SHA256。最后一项按仓库生产 compose.yaml 计算，服务器两个模板都要相同 |

manifest.sig 是对完整 manifest.json 的 OpenSSH SSHSIG。签名密钥独立，namespace 为 `teaching-aid-java-deploy`，验签要求 allowed_signers 授权主体 `java-deploy`。files 已承担签名校验表职责，无第二套 SHA256SUMS。签名信任 Runner 的 Git 历史判断。allowed-versions 来自完整历史的 `git rev-list <sha>`，首行必须是本次 SHA，后续每行一个祖先。服务端不联网查询 GitHub。

## 单次 SSH

唯一请求是 `submit <sha> gha-<run_id>-<attempt>`，单个 ASCII 空格，无额外换行。两个数字均为无前导零的正整数，上限分别 20 和 10 位。登录端强制命令，禁用交互、代理和转发。客户端严格固定主机记录，无 agent 回退，SSH 超时 1850 秒。接收器总限时 1800 秒，sudo 调用限时 1200 秒，root 读取限时 300 秒。

标准输入以 `TAJ1 4\n` 起始。按表中顺序，每个文件先发送 `<name> <decimal_size> <sha256_hex>\n`，紧接精确长度的原始字节，无分隔换行。长度正整数、无前导零，头部最多读取 160 字节，第四项结束后要求 EOF。

| 固定文件 | 上限 | 用途 |
| --- | ---: | --- |
| manifest.json | 16 KiB | 唯一签名对象 |
| manifest.sig | 4 KiB | 分离签名 |
| allowed-versions | 8 MiB | 祖先检查 |
| image.pack | 1 GiB | 镜像原始内容 |

image.pack 依次包含 4 字节大端无符号 manifest 长度、原始 manifest（至多 1 MiB）、原始 config（至多 2 MiB）和顺序层数据（1–128 层）。长度、摘要由已核对的描述符给出，拒绝内联数据、外置 URL、截断和尾随字节。服务端逐一验算，使用固定 OCI 路径和已验证摘要新建归档，仅生成目标仓库的完整 SHA 标签。不会解压客户端指定的 tar 路径。

接收端独占创建 incoming 下的任务目录，仅暂存匿名文件。帧校验完成后将文件描述符作为 sudo 标准输入。root 在独立临时目录重新处理全部帧，以排他创建打开固定文件。签名、摘要、版本、本地代码和配置校验通过后才允许导入。正式 releases 只保存校验后的四个文件，签名私钥、主机条目、指纹缓存、令牌和脚本均不传输。

成功须同时得到 SSH 零退出和唯一一行 `VERIFIED <deployment_id> <commit_sha> <image_digest>\n`。任何其他输出、网络中断、回滚或超时均判作失败。丢失回执不代表服务器没有提交，应按[运行手册](java-cd-operations.md)核对。
