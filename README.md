# ゲーム発展国++ 文档索引（本地逆向，复刻用）

> 本目录全部内容由本地 Steam 正版构建的 IL2CPP 代码反汇编得出，仅用于本机/离线个人使用，
> 不公开分发、不绕过 Steam DRM。构建：Unity 2019.4.33f1 / IL2CPP x86 / metadata v24.4。
>
> 坐标约定：`RVA = VA − 0x10000000`（ImageBase `0x10000000`）。
> **所有除法均为 C# int 截断除法（向零取整）；JS 复刻统一用 `Math.trunc`，不能用 `floor`。**
> `Rndm(min, max)` 返回 `[min, max−1]` 的整数；JS 用 `min + Math.floor(rand() * (max - min))`。

## 1. 文档清单

| 文档 | 内容 | 何时读 |
|---|---|---|
| [remake_spec.md](docs/remake_spec.md) | **复刻实现规格**：运行时骨架、状态机、公式伪代码、数据表用法、UI 交互点、未验证取舍 | 动手写代码前先通读 |
| [development_loop.md](docs/development_loop.md) | 企画→開発→完成→レビュー→発売 全链路；制作費/SigotoMax/tick/随机事件/Para 成长/方向性升级；§8 字段与 helper 速查 | 实现开发与发售逻辑时查 |
| [sales_formula.md](docs/sales_formula.md) | 每 tick 销量/收入、粉丝增长、季节/末期系数、衰减与下架、里程碑、畅销榜、自社硬件销售 | 实现销售系统时查 |
| [save_format.md](docs/save_format.md) | 存档目录、XOR+CRC64 容器、DataOutputStream 原语、payload 字段顺序、固定容量表 | 需要读写原版存档时查 |

## 2. 推荐阅读顺序（复刻向）

1. [remake_spec.md](docs/remake_spec.md) §0–3：全局约定、tick 骨架、数据表、初始常量。
2. [development_loop.md](docs/development_loop.md) §1–6：企画状态机、制作費、開発启动、tick、随机事件、完成判定。
3. [remake_spec.md](docs/remake_spec.md) §10–12 对照 [development_loop.md](docs/development_loop.md) §5.7 / §7：Para 语义、方向性升级、レビュー、発売初始人气。
4. [sales_formula.md](docs/sales_formula.md) 全文：上架后的每 tick 结算。
5. [save_format.md](docs/save_format.md)：只在需要与原版存档互通时读；复刻自带存档可用 JSON。

## 3. 子系统 → 章节索引

| 主题 | 主文档 | 章节 | 复刻规格 |
|---|---|---|---|
| 企画状态机 `KikakuMode` | development_loop | §1 | remake_spec §4 |
| 制作費 `KikakuHiyou` | development_loop | §2、§9.2 | remake_spec §5 |
| 開発启动 / SigotoMax | development_loop | §3 | remake_spec §6 |
| 每 tick 开发推进 / 里程碑 | development_loop | §4 | remake_spec §7 |
| 开发随机事件 `KikakuZenkaiTime` | development_loop | §5 | remake_spec §8 |
| `Para` 语义 / `Para[5]/[6]` | development_loop | §5.7 | remake_spec §4.1 |
| 完成判定（自社/受注/硬件） | development_loop | §6 | remake_spec §9 |
| 方向性升级 `KikakuUpPara` | development_loop | §9.2 | remake_spec §10 |
| レビュー `CommonCode(0xA)` | development_loop | §7.1 | remake_spec §11 |
| 発売初始人气 `GameNinki` | development_loop | §7.2 | remake_spec §12 |
| 销售寿命 `HanbaiLong` | development_loop | §7.3 | remake_spec §13.1 |
| 每 tick 销量/收入 | sales_formula | §1–4 | remake_spec §13 |
| 销量里程碑 / 畅销榜 | sales_formula | §5–6 | remake_spec §13.4 |
| 自社硬件销售 | sales_formula | §7 | remake_spec §14 |
| 受注 / 硬件两阶段 | development_loop | §3.4、§6.2、§6.3 | remake_spec §15 |
| 存档容器与字段 | save_format | §1–7 | remake_spec §16 |

## 4. 通用约定（务必先读）

- **截断除法**：C# `int` 除法向零取整；JS 必须 `Math.trunc(a / b)`。负数时 `floor` 会偏一。
- **`Rndm`**：`Rndm(min, max) ∈ [min, max−1]`；`Rndm(0, n)` 即 `0..n−1`。
- **数组访问**：原版用 getter/setter + 空检查；复刻直接用普通数组，但**越界/空槽要用原版语义**（如 `HanbaiGame` 空位为 `999` 或 `-1`）。
- **静态字段**：`GameForm` 的 static_fields 由 `call 0x3D80(TypeInfo)` → `[TypeInfo+0x5C]` 取得；文档里的 `disp` 都是该对象内偏移。
- **getter/setter 形态**：getter `mov eax,[ecx+disp]; ret`；setter `mov [ecx+disp],eax; ret 4`。
- **除法魔数**：`0x51EB851F` sar5 = /100、sar4 = /50；`0x66666667` sar2 = /10；`0x55555556` = /3；`0x88888889` = /15 或 /30（看后续移位）。
- **数值顺序**：原版很多公式“每项先截断再相加/相乘”，复刻不要合并成浮点后一次取整。

### `Para` 语义（0x5C0）

| idx | 名称 | 说明 |
|---|---|---|
| 0 | おもしろさ | 评审/人气核心，权重最高 |
| 1 | 独創性 | 同上，与 Para0 有联动修正 |
| 2 | グラフィック | 评审权重中 |
| 3 | サウンド | 评审权重中 |
| 4 | バグ | バグ残数；`>0` 不能完成，进入 Mode 1 バグ取り |
| 5 | 期待度（推定） | 仅展示/事件修正，不进 GameNinki |
| 6 | 知名度 | 仅展示/事件修正，不进 GameNinki |

## 5. 高频全局字段速查

| 字段 | disp | 说明 |
|---|---|---|
| `KikakuMode` | 0x594 | 8 ハード後半 / 7 ハード前半 / 0 ソフト / 5 受注 / 1 バグ取り / 2 発売待ち |
| `KikakuSigotoNow` / `Max` | 0x584 / 0x588 | 当前/上限开发量 |
| `KikakuDevelop` | 0x5B8 | 开发职员计数，决定 per |
| `KikakuPara` | 0x5C0 | 见上表 |
| `KikakuNewHardPara` | 0x5AC | 硬件企画两阶段目标 |
| `KikakuEventTime` / `ZenkaiTime` | 0x5B0 / 0x5B4 | 事件标记 / 随机计时 |
| `KikakuUpPara` | 0x5D4 | 方向性升级目标 Para 下标（4=バグ） |
| `GameMax` | 0x724 | 已发售作品累计数 |
| `GameNinki` | 0x750 | 発売初始人气 |
| `GameCrossTen` | 0x74C | レビュー总分 0–40 |
| `HanbaiLong` / `Bonus` / `NinkiLong` | 0x794 / 0x790 / 0x79C | 销售寿命三件套 |
| `Shikin` | 0xA2C | 现金 |
| `TimeDay` / `TimeHour` | 0x19C / 0x1A0 | 日历 |
| `TimeDayWidth` / `TimeWeekHanbai` | 0x1A4 / 0x1A8 | 140 / 10 |

完整表见 [development_loop.md](docs/development_loop.md) §8 与 [sales_formula.md](docs/sales_formula.md) §8。

## 6. 数据与资源

| 路径 | 内容 |
|---|---|
| `extracted/data/game_data.json` | **主数据包**：`meta` + `tables`（23 张表、531 行）+ `literal_arrays`（29 条）+ `legacy_named_tables` |
| `extracted/data/game_tables.json` | `AddZyanru` / `AddNaiyo` / `AddHard` 明细 |
| `extracted/data/literal_arrays.json` / `.csv` | cctor 字面量数组（初始常量） |
| `extracted/data/add_tables/*.csv` | 23 张 Add* 表逐表 CSV（AddHard/AddZyanru/AddNaiyo/AddItem/AddHousin…） |
| `extracted/data/AddHard.csv` 等 | 早期单体导出（保留） |
| `extracted/_plaintext/` | 语言包模板（英/日）、文件清单、音效清单 |
| `extracted/{game,load,system,xls,office,…}/` | 解包后的原始资源（图片/文本/表格） |

`game_data.json` 的 `meta` 字段含提取方式与行数校验，可作为数据完整性基线。

## 7. 分析产物地图

| 位置 | 内容 |
|---|---|
| `.tools/` 根 | 活跃分析脚本（`annotate_dev4.py` 等）与标注输出（`sk_full.txt`、`dv4.txt`、`case9_annot.txt`…）。文件族索引见 `.tools/README.md`；**文档中的 `.tools/xxx` 路径均指这里，勿移动。** |
| `.tools/disasm/` | 已归档的一次性反汇编转储，按 `commoncode/devloop/sigoto_economy/review/misc` 分组，清单见 `.tools/disasm/_MANIFEST.md` |
| `.tools/raw/` | 解包资源导出（`*.bin`/`*.orig.bin`），由 `dump_textassets.py` 生成 |
| `.tools/Il2CppDumper/` | IL2CPP dump 工具与中间产物 |

## 8. 未验证 / 保守结论索引

- `docs/`各文档末尾 §9（development_loop / sales_formula / save_format）为“未验证/保守结论”清单，复刻时按其中“保守处理”执行。
- 重点待实测项：`Para[5]` 名称与 UI 槽位、有償ハード `KikakuHiyou` 的扣款口径（是否与配置页工资重复）、畅销榜分维度索引、`MyHardEnabled` 2→3 切换点、存档 CRC/XOR 实测对照。
- `KikakuUpPara` 方向性升级已在 [development_loop.md](docs/development_loop.md) §9.2 结案，细节见 `remake_spec.md` §10。

## 9. 免责声明

本目录仅为对本机合法持有游戏的学习性静态分析记录，不含游戏本体、不提供绕过 Steam DRM 的方法，
不得公开发布或用于商业用途。复刻产物仅限个人离线使用。
