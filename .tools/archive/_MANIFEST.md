# .tools/archive 清单

> 仅收纳**已确认冗余**的文件；均未删除，可随时移回。整理日期 2026-12-03。

## 空文件（0 字节，意外输出）

| 文件 | 说明 |
|---|---|
| callsite2_annot.txt | 标注失败产生的空文件 |
| cctor_lits.txt | 同上 |
| kp2.txt | 同上 |
| sn_c.txt | 同上 |

## 重复转储（内容完全相同，保留一份原件）

| 归档文件 | 原件（保留在 .tools/） | 说明 |
|---|---|---|
| sk3.txt | `sk_full.txt` | md5 相同，`sk_full.txt` 被文档引用 |
| cball2.txt | `cball.txt` | md5 相同 |
| rs_dump.txt | `weekly_sales.txt` | 内容实为 WeeklySales（0x182C00 起），`rs_dump` 命名有误，保留语义正确的 `weekly_sales.txt` |

## 已解压的压缩包

| 文件 | 说明 |
|---|---|
| il2cppdumper.zip | 内容（config.json / ghidra*.py / ida*.py）已解压到 `.tools/Il2CppDumper/`，zip 冗余 |

## 备注

- 被文档或脚本引用的文件**不在此目录**；移动前已按 `.tools/README.md` §1 核对。
- 若需恢复：`mv .tools/archive/<文件> .tools/`。
