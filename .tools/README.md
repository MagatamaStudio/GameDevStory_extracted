# .tools 文件族索引

> 本目录是《ゲーム発展国++》静态分析的工作区，仅本地/离线自用，不公开分发、不绕过 Steam DRM。
> 结论以 `extracted/docs/` 为准；这里只放脚本、转储与中间产物。

## 0. 使用须知

- **不要移动/重命名本目录下的 `.py` 与 `.txt`**：61 个脚本全部硬编码绝对路径
  `D:/Gemes/Game.Dev.Story/.tools/...`，且互相读写大量 txt；搬动会断链。
- 转储首列坐标为 **RVA**（`addr − ImageBase`），`RVA = VA − 0x10000000`。
- 新转储建议命名 `<主题>_<序号>.txt`，并在此 README 补一行说明。
- 大文件（`mp*`、`sk*`、`subfull.txt` 等）是反汇编全文，按需查看，勿全量载入。

## 1. 文档在用的关键文件（必须保持原名）

| 文件 | 被谁引用 |
|---|---|
| `annotate_dev4.py` | 标准标注器：`python annotate_dev4.py <start> <end> [out]` |
| `sk_full.txt` | SubKeyEvent 全量标注（方向确认/提交逻辑） |
| `dv4.txt` | DoEvent 开发事件标注 |
| `case9_annot.txt`、`casea_annot.txt` | CommonCode 0x9 / 0xA 标注 |
| `devtick_annot.txt`、`devtick2_annot.txt` | 开发 tick 标注 |
| `mp_annot.txt` | MainProcess 标注 |
| `hiyou0.txt`、`hiyou1.txt` | 制作費/有償ハード |
| `extend_weekly.py`、`extend_weekly.txt` | 销量公式 |
| `save_writes.txt` | 存档字段顺序 |
| `field_thunks.json`、`cctor_arrays.json` | getter/setter 与 cctor 数组 |
| `../extracted/data/combo_table.json` | `merge_game_data.py` 读取；20×81 组合表字面量（`BootForm::GraphicLoad` @0x133E7C） |
| `combo_matrix.json` | 上述字面量的解码矩阵（校验用，非运行时） |

## 2. 文件族（按前缀）

| 族 | 代表文件 | 用途 |
|---|---|---|
| 标注器 | `annotate_dev*.py`、`annotate_method.py`、`disasm.py` | capstone 反汇编 + 符号/字段标注 |
| SubKeyEvent | `sk_full/sk4`、`sub*`、`release_sk*`、`sub_a/c/z` | 键处理、方向选择、发售确认 |
| MainProcess | `mp2/mp3/mp_annot/mp_dev`、`mpcaller`、`tick_block`、`dev_progress*` | 主循环/开发 tick |
| CommonCode | `cc_*`、`case1/2/4/9/d/a/b_annot`、`commoncode_hits`、`calcu.txt` | 企画/レビュー/発売分支 |
| 方向性升级 | `k_click`、`k_up1..6`、`kc/ke`、`dr`、`cm`、`up/up2`、`kdev1..3`、`ka..ku` | KikakuUpPara 链路、_draw5 |
| 有償ハード付款 | `khy_*`、`hiyou0..2`、`khy_refund/sw` | KikakuHiyou 写入/退款 |
| NewHardPara | `nhp_*` | 硬件两阶段目标 |
| ZenkaiTime | `zt`、`zt1..8` | 随机事件计时 |
| 方針 | `housin4*`、`sub_housin4` | KikakuHousin 系数 |
| 销量/销售 | `sales_hits*`、`weekly_sales`、`sell_block`、`hanbai_start`、`slot*`、`scan_sales_*` | 销量结算/槽位/榜 |
| 存档 | `save_writes/save_methods`、`dump_*`、`parse_save.py` | 存档容器与字段 |
| 解包/资源 | `extract_*`、`scan_assets`、`export_out`、`inventory`、`dirs*` | 数据表/资源提取 |
| 符号/类表 | `names*`、`monoscripts`、`dump_classes`、`game_classes`、`gameform_*` | 类/方法/字符串符号 |
| 校验 | `verify_*`、`pair_test`、`fix_one` | 提取结果对照 |
| 分块转储 | `s1..s4`、`n1/n2`、`sn_*`、`*_block`、`heads`、`tail` | 按地址切块的原始片段，按内容辨认 |

## 3. 子目录

| 目录 | 内容 |
|---|---|
| `il2cpp_out/` | IL2CPP dump 产物：`dump.cs`、`il2cpp.h`、`stringliteral.json`、`DummyDll/` |
| `Il2CppDumper/` | dumper 本体（exe + 插件脚本） |
| `raw/` | 解包资源导出（`*.bin` / `*.orig.bin`），由 `dump_textassets.py` 生成 |
| `disasm/` | 已归档的一次性转储（commoncode/devloop/sigoto_economy/review/misc），见 `disasm/_MANIFEST.md` |
| `archive/` | 已确认冗余件（空文件、重复转储、已解压的 zip），见 `archive/_MANIFEST.md` |

## 4. 常用命令

```
# 标注任意地址区间（必须从指令边界开始）
python annotate_dev4.py 0x230300 0x230650 out.txt

# 纯反汇编（输出 RVA）
python disasm.py 0x143C90 0x144000 > out.txt

# 重新导出数据表
python export_tables.py && python merge_game_data.py
```

## 5. 字符串字面量 id 解析

反汇编里的 `mov edx, dword ptr [0x1109816c]` 是 `static_fields` 中的字面量缓存槽
（VA = 0x10000000 + RVA）。`il2cpp_out/stringliteral.json` 的 `address` 正是该槽 RVA，
按地址直接查值即可：

```python
import json
m = {int(x['address'], 16): x['value'] for x in json.load(open('il2cpp_out/stringliteral.json', encoding='utf-8'))}
print(m[0x109816C])   # HelpTalk[14] 提示文本
```

`0x10xxxxx` 地址不是 metadata 文件偏移（metadata 仅 ~3.9MB），不要拿 `stringLiteralDataOffset` 去减。
