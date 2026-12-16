# Document 脱敏样例清单

这里只登记可共享、已脱敏或合成的教学文档。禁止提交学生个人信息、真实账号、未授权课程资料或含敏感元数据的原始文件。

| 样例 | 必须覆盖 | 合成测试 | 真实脱敏文件 |
| --- | --- | --- | --- |
| TXT | UTF-8 中文、空文件、非法编码 | 已有 | 本地验证，尚未入库 |
| Markdown | 无空行标题、嵌套围栏、列表缩进、未关闭围栏 | 已有 | 本地验证，尚未入库 |
| DOCX | 多级标题、普通表格、合并单元格、损坏文件 | 已有 | 本地验证，尚未入库 |
| PPTX | 多页、表格、备注、组合形状、无备注框 | 已有 | 本地验证，尚未入库 |
| PDF | 多页文本、页码、损坏、扫描页 | 固定单页 PDF、损坏 PDF、MinerU JSON 适配测试 | 普通/扫描/公式样例本地验证 |
| JPG/图片 | OCR、页码和 bbox | 固定 PNG、MinerU JSON 适配测试 | 本地验证 |
| 旧版 Office | `.doc`、`.ppt` | 转换/拒绝边界测试 | MinerU 本地真实样例验证 |

每个加入的样例应记录来源、授权或合成依据、脱敏方式和对应测试。二进制测试文件在负责人确认来源前不进入 Git。

当前仓库中的 `mineru_*.json` 是可重复的合成适配器夹具；真实二进制样例位于
本地忽略目录，尚未进入 Git。Document 验收项与测试对应关系见
[Document 验收矩阵](../../../docs/features/document-retrieval/document-acceptance-matrix.md)。

固定二进制合成载荷使用 Base64 保存并通过 `fixture_manifest.json` 记录长度、
SHA-256、MIME、来源和用途：

- `synthetic_single_page.pdf.b64`：单页 PDF，验证 PDF 签名、页数和 MinerU 调用边界。
- `synthetic_two_pixel.png.b64`：2×2 PNG，验证图片签名、尺寸和 MinerU 调用边界。
- `corrupt_synthetic.pdf.b64`：损坏 PDF，验证错误路径。

对应测试为 `tests/test_document_fixture_manifest.py`。这些载荷完全合成，不含
真实课程资料或个人信息。
