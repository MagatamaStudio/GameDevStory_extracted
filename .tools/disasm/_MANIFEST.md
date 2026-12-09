# .tools/disasm 转储清单

> 由项目根目录整理而来的一次性反汇编转储（原根目录散落 31 个 `.txt`）。
> 首列坐标均为 **RVA**（`disasm.py` 输出 `addr − ImageBase`，与文档 §8 口径一致）；仅本地/离线自用。
> 这些是分析过程的原始材料，**结论以 `extracted/docs/` 为准**；本目录只作溯源。

## commoncode/ — `GameForm::CommonCode`（0x143C90 / 0x143CD0）分支

| 文件 | 起点 | 内容 |
|---|---|---|
| cc1arg.txt | 0x143C90 | CommonCode 第一入口序言（取参） |
| cc_head.txt | 0x143CD0 | CommonCode 第二入口开头 |
| cc_h2.txt | 0x144200 | case 0xD/0xE（硬件企画 有償/無償）段 |
| cc10.txt | 0x145D47 | case 0xA（レビュー）段 |
| cc9a.txt | 0x146785 | case 0x9（発売）前半：基础人气累加 |
| cc9b.txt | 0x1471FA | case 0x9 中段：阈值乘算 / 组合修正 |

## devloop/ — 开发循环与完成判定

| 文件 | 起点 | 内容 |
|---|---|---|
| devwin.txt | 0x1A6002 | 完成判定窗口（自社企画 0x1A6B63 一带） |
| devwin2.txt | 0x1A6E00 | 受注案件交付段（0x1A6FFC 一带） |
| devwin3.txt | 0x174900 | 开发进度/销售相关片段（待辨认） |
| devwin4.txt | 0x185A80 | `MainProcess` 开发 tick 主段 |
| devwin5.txt | 0x1A5E60 | 段尾小片段（起始错位） |
| ball1.txt | 0x188D00 | 来访者/人球（`CallBallEnd` 附近） |

## sigoto_economy/ — 開発量・制作費

| 文件 | 起点 | 内容 |
|---|---|---|
| sig.txt | 0x23A000 | `SigotoMax` 段（起始错位） |
| smax.txt | 0x23A060 | `SigotoMax` 计算主体 |
| smax2.txt | 0x23A82D | `SigotoMax` 后续（社員/リスト上限） |
| hiyou1.txt | 0x1FA080 | 制作費 `KikakuHiyou` 计算段 |
| hiyou2.txt | 0x21A820 | `ModeForm==6` 社員配置确认（`KikakuHiyou` 累加） |
| hiyou3.txt | — | **0 字节，无效输出**（保留占位） |

## review/ — 発売人气/销售槽注册（0x1497–0x14A9）

| 文件 | 起点 | 内容 |
|---|---|---|
| rel_a.txt | 0x149740 | case 0x9 产品注册/销售槽段 |
| rel_b.txt | 0x149BD9 | 同段续 |
| rel_c.txt | 0x14A8E7 | 同段续 |
| rel_d.txt | 0x14A000 | 同段续 |

## misc/ — 其它片段与探针

| 文件 | 起点 | 内容 |
|---|---|---|
| evd1.txt | 0x22D280 | `AddKaiwa` 事件对话段 |
| evd2.txt | 0x2396B0 | 与 kp.txt 重复（企画付款/启动） |
| kp.txt | 0x2396B0 | 企画付款确认段（`KikakuSigotoNow` 等） |
| km.txt | 0x23C7A0 | 受注（`ZyuchuEnabled`/`KikakuZyuchu`）段 |
| km1.txt | 0x1FC600 | 小片段（起始错位，用途待辨认） |
| km2.txt | 0x203D00 | 硬件规格 UI（`HardGraph`/`HardIndex` 写入） |
| km3.txt | 0x23C700 | 受注报酬（`ZyuchuHousyu`）段 |
| kbase.txt | — | **0 字节，无效输出**（保留占位） |
| helpers_probe.txt | 0x2000 | 辅助 thunk（add/sub/mul/set/get 等）探针 |

## 说明

- 新增/活跃的分析脚本与标注输出仍在 `.tools/` 根目录（如 `annotate_dev4.py`、`sk_full.txt`、`dv4.txt`），未移动，避免破坏 `extracted/docs/` 里的路径引用。
- 如需重新生成，参见 `.tools/annotate_dev4.py`；新转储建议直接输出到 `.tools/` 并按上述分组归档。
