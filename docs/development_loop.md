# ゲーム発展国++ 开发循环（企画→開発→完成→発売〔レビュー含む〕，本地分析，仅供自用）

> 本文件由本地 Steam 正版构建的 IL2CPP 代码反汇编得出，仅用于本机/离线个人使用，不公开分发、不绕过 Steam DRM。
>
> 主要依据：`GameForm::MainProcess`（RVA 0x16BBD0）里的开发推进段（约 0x185E00–0x1A6Dxx）、
> `GameForm::CommonCode`（0x143C90 / 0x143CD0）的企画/レビュー/発売分支（case 0xE、0xD、0xA、0x9），
> 以及 `SigotoMax` 计算（约 0x23A4xx）与制作費计算（0x1F9D23–0x1F9E44）。
> 反汇编与标注输出：`.tools/casea_annot.txt`、`.tools/case9_annot.txt`、`.tools/devtick_annot.txt`、
> `.tools/devtick2_annot.txt`、`.tools/mp_annot.txt`、`.tools/hiyou0.txt`、`.tools/hiyou1.txt`。
>
> **所有除法均为 C# int 截断除法（向零取整）；JS 复刻时必须用 `trunc`，不能用 `floor`。**

## 0. 速览

```
新規ソフト          : UI 付款直接 Shikin-=cost（§2），随后 SigotoNow=1、KikakuMode=0
ハード企画 有償      : CommonCode(0xD) Calcu(-KikakuHiyou,2)，KikakuMode=7（0x144678）
ハード企画 無償      : CommonCode(0xE) 不扣費，KikakuMode=8（0x14434D）
開発開始            : SigotoMax = (HardSigoto + ZyanruSigoto + NaiyoSigoto)*100 × 方針系数
                      （方針 4 不乘系数，改为预留空闲职员）
每 tick             : SigotoNow += per(KikakuDevelop)
                      pct = SigotoNow*100/SigotoMax
                      pct≥40 → EventTime[2] + AddEvent(0xC,0,0)
                      pct≥80 → EventTime[3] + AddEvent(0xD,0,0)
                      pct=100 → 夹到 SigotoMax + AddEvent(1,0,0)
完成                : AddEvent(1) → DoEvent(1)：
                      Para[4]==0 → 完成对话 → Mode=2（若 Mode==0 先置 1）
                      Para[4]>0  → Mode=1（バグ取り）
                      Mode 2 = 発売待ちメニュー
発売   (case 0x9)   : Mode 2 下选「発売」（KeyFlag 0x6B）→ 确认（KeyFlag 7 / StatusX 1）后进入
                      → 参数复制 GamePara / 系列记录 → GameNinki 基础值
                      → レビュー CommonCode(0xA)（4 人评分 → GameCrossTen 合计）
                      → レビュー/GameMax 补正 → 注册销售槽位 → HanbaiLong/Bonus/NinkiLong
                      → SigotoNow=0、Mode=0
销售                : 见 `sales_formula.md`
```

- 状态机字段 `KikakuMode`（disp 0x594，getter 0x32B0 / setter 0x42A0）。
- 进度三字段：`KikakuSigotoNow`（0x584）、`KikakuSigotoMax`（0x588）、`KikakuDevelop`（0x5B8）。
- 事件队列：`EventMode`（0x9E8）/`EventTemp`（0x9EC）/`EventTemp2`（0x9F0），仅在 `MainMode`（0xB38）==0 时处理。
- `GameMax`（0x724）= 已发售作品累计数（软件发售 `CommonCode(9)` 后 +1，硬件/受注发售亦 +1），供各档阈值使用。
- 硬件企画完成判定为被动：`Mode 7/8` 时 `NewHardPara[0..3] <= Para[0..3]` 即 `AddEvent(1)`（§6.3）。

---

## 1. 企画状态机

| `KikakuMode` | 含义（按分支行为归纳） | 主要动作 |
|---|---|---|
| 8 | ハード企画·無償（case 0xE） | 不扣費，初始化字段后 `ModeForm=0`，进入硬件开发 |
| 7 | ハード企画·有償（case 0xD） | `Calcu(-KikakuHiyou,2)` 扣費，再初始化，等待开发启动 |
| 0 | 软件开发中（自社新作/続編） | UI 付款后 `SigotoNow=1`、`Mode=0`，开发推进 tick |
| 5 | 受注案件开发中 | 开发推进 + 交付判定 |
| 1 | バグ取り段階 | 完成事件时 `Para[4]>0` 则置 1；`Para[4]` 归零后 tick 才抛完成事件（`StopTime>=30`） |
| 2 | 発売待ち（発売メニュー） | `DoEvent(1)` 完成对话后置 2；UI 在 `Mode 2` + `KeyFlag 0x6B` 显示発売项，确认后调 `CommonCode(9)`（0x20AA3F / 0x20ACB7）；発売处理末尾 `SigotoNow=0、Mode=0`（0x1469E6） |
| 4 | 未在代码中出现 | `set_KikakuMode` 仅见 0/5/7/8，1/2 为直接字段写入 |

- 制作費不足时不切换模式，而是 `ModeForm = 0xF`、`ModeCaption = 0x34` 跳出（0x1FA039–0x1FA0D6）。
- 受注案件交付判定在 `KikakuMode == 5` 分支（见 §6.2）。
- `KikakuSeries`（0x598）为 `-1` 表示**自社企画**；`≥0` 表示系列续作相关，制作費分支只处理 `-1`。

---

## 2. 企画制作費（KikakuHiyou）

适用范围：`ModeForm == 0x2D && KikakuSeries == -1`（0x1F9D23 之前的判断）。

```
cost  = HardKaihatuhi[KikakuHard]                                    // 0x1F9A93 → 0x1F9B02
cost += ZyanruHiyou[KikakuZyanru] * (HardHiyouKeisu[KikakuHard]/100) // 0x1F9B05 → 0x1F9C11
cost += (NaiyoHiyou[KikakuNaiyo] + 5*NaiyoNinkiNow[KikakuNaiyo])
        * (HardHiyouKeisu[KikakuHard]/100)                           // 0x1F9C14 → 0x1F9E44
cost  = cost * (100 + HousinHiyou[KikakuHousin]) / 100                // 0x1F9E44 附近
```

付款：

```
if (Shikin < cost) {                       // 0x1FA001–0x1FA034
    ModeForm = 0xF; ModeCaption = 0x34;    // 0x1FA090–0x1FA0D6
    return;                                // 不扣钱、不进入开发
}
set_KikakuHiyou(cost);                     // 0x1FA130
Shikin = Shikin - cost;                    // 0x1FA146–0x1FA187
```

- `HardHiyouKeisu`（0x888）是百分比系数（如 100/120…），`/100` 为截断。
- 每一项都先截断再相加；复刻时不要合并成浮点再一次性截断。
- `NaiyoNinkiNow` 的 `×5` 是固定项，加在 `NaiyoHiyou` 之内后再乘平台系数。
- 制作費记录到 `KikakuHiyou`（0x568），同时现金 `Shikin`（0xA2C）扣减。
- 本节流程只覆盖**软件**新作/続編（`ModeForm==0x2D && KikakuSeries==-1`）。付款后进入 `ModeForm=0x33` 结算页：取消（`KeyFlag==6`）时 `Shikin += KikakuHiyou` 原额退回（0x238B59 起）；确认（`StatusY==8 && KeyFlag==7`）后 `SigotoNow=1`、`Mode=0` 直接开始开发，**不再调用 `CommonCode(0xD)`**。
- 有償ハード企画另走 `CommonCode(0xD)`：`Calcu(-KikakuHiyou, 2)`（0x1446A1–0x1446AF）后 `Mode=7`。两条入口互斥（软件 `ModeForm==0x2D`；硬件 `ModeCaption==0x9B` ← 菜单 0x1d），**软件/硬件两条发售入口之间不存在重复扣款**（配置页的工资扣款是另一条独立链路，见 §9.2）。
- 唯一未闭环点：有償ハード企画的 `KikakuHiyou` 在何处写入未追踪（软件成本块不覆盖该路径），见 §9。

---

## 3. 開発启动

### 3.1 初始化：软件新企画（UI 付款确认，0x2396D8）

```
KikakuSigotoNow = 1;
KikakuMode      = 0;
KikakuZyuchu    = 0;
KikakuStopTime  = 0;
KikakuPara[*]   = 0;      // 整个数组清零
```

进入条件 `StatusY == 8 && KeyFlag == 7`；制作費已在 §2 的 UI 付款块扣除并写入 `KikakuHiyou`。

### 3.2 初始化：硬件企画·有償（前半工程，case 0xD，0x144678）

```
Calcu(-KikakuHiyou, 2);          // 扣制作費：TMoney = -KikakuHiyou（64 位），TMode = 2
KikakuSigotoNow = 1;
KikakuSeries    = -1;
KikakuMode      = 7;
KikakuStopTime  = 0;
KikakuPara[*]   = 0;
KikakuNewHardPara[0..3] = 0;
KikakuNewHardPara[0] = CPUDevPoint + MediaDevPoint + KeitaiDevPoint;
KikakuNewHardPara[2] = 同上;      // [0] 与 [2] 同源
KikakuSigotoMax = 100;
KikakuItemTimeP[*] = 0;
KikakuStartDay  = TimeDay;
KikakuProject   = KaishaProjectMax;
InfoIndex       = 1;
AddKaiwa("いよいよハードの開発に着手します!!/ハードの開発は二段階で…");
```

（`KikakuHiyou` 是扣款额，来源为社員配置确认时累计的 `SyainHiyou`，全写入点见 §9.2。此路径不重置 `ModeForm`。）

### 3.3 初始化：硬件企画·無償（後半工程，case 0xE，0x14434D）

```
KikakuSigotoNow = 1;
KikakuSeries    = -1;
KikakuMode      = 8;
KikakuStopTime  = 0;
KikakuPara[*]   = 0;
KikakuNewHardPara[0..3] = 0;
KikakuNewHardPara[1] = CPUDevPoint + MediaDevPoint + KeitaiDevPoint;
KikakuNewHardPara[3] = 同上;      // [1] 与 [3] 同源
KikakuSigotoMax = 100;
KikakuItemTimeP[*] = 0;
InfoIndex       = 1;
ModeForm        = 0;
```

不扣費；全代码只有菜单/对话 NextAction `0x1e` 一个调用点（0x2041BC）。前半完成后由 `KaiwaNextAction=0x1e` 衔接（见 §6.3）。

（`CPUDevPoint` 0x534、`MediaDevPoint` 0x548、`KeitaiDevPoint` 0x55C；三者按当前选中的 `KikakuCPU`/`KikakuMedia`/`KikakuKeitai` 取值后相加。）

### 3.4 受注案件启动

```
ZyuchuEnabled = 2;          // 接单
KikakuMode    = 5;
KikakuSigotoMax = 5000;     // 固定 5000
KikakuStartDay  = TimeDay;
KikakuProject   = KaishaProjectMax;
```

索引字段 `KikakuZyuchu`（0x59C），案件参数表 `ZyuchuPara`（0x6F0），案件开关 `ZyuchuEnabled`（0x6D8）、
期限 `ZyuchuSimekiri`（0x6E4）、`ZyuchuAnken`（0x6DC）。

### 3.5 SigotoMax（開発量上限）

```
SigotoMax = (HardSigoto[KikakuHard] + ZyanruSigoto[KikakuZyanru]
             + NaiyoSigoto[KikakuNaiyo]) * 100
if (KikakuHousin == 1) SigotoMax = SigotoMax * 75 / 100;    // 0x23A45C
if (KikakuHousin == 2) SigotoMax = SigotoMax * 115 / 100;   // 0x23A53D
if (KikakuHousin == 4) {                                    // 0x23A5A0
    // 不改 SigotoMax，改为预先占用空闲职员
    repeat up to KaishaZisyaMax / 2 times:
        List = [ 1 <= i < KaishaZisyaMax, ZisyaSyain[i] > 0 且 ZisyaYoyakuHonou[i] == 0 ]
        if (List 为空) break;
        idx = List[Rndm(0, List.length)];
        ZisyaYoyakuHonou[idx] = 1;
}
```

- `HardSigoto`（0x898）、`ZyanruSigoto`（0x7EC）、`NaiyoSigoto`（0x82C），单位是「点数×100」。
- `KikakuHousin`（0x5A4）：0/3 无系数，1 降为 75%，2 升为 115%；4 **不乘 `SigotoMax`**，而是把闲置职员标记为「予約本業」，为后续本業分配预留人手（最多尝试 `KaishaZisyaMax/2` 次）。

---

## 4. 開発进度 tick

由 `MainProcess` 调用的开发推进段（RVA 约 0x1A62xx 起）执行。

### 4.1 闸门

```
if (KikakuSigotoNow <= 0) return;          // 0x1A628B
if (KikakuDevelop   <= 0) return;          // 0x1A62EE
```

`KikakuDevelop`（0x5B8）是当前参与开发的职员数/开发等级计数，必须在推进前 > 0。它由职员分配循环每登记一名职员 `+1`（0x19189F），并在硬件发售尾部被清零（0x185994，见 §9）。

### 4.2 每 tick 增量 per

| `KikakuDevelop` | per |
|---|---|
| ≤ 2 | 10（0xA） |
| ≤ 4 | 15（0xF） |
| ≤ 6 | 20（0x14） |
| ≥ 7 | 25（0x19） |

（0x1A635E–0x1A6461；折半分段，人数越多单 tick 越快。）

```
if (KikakuStopTime != 0) skip 增量;        // 0x1A64B3–0x1A64CC，暂停中不推进
KikakuSigotoNow += per * 100 / 100;        // 0x1A651E–0x1A657D，实际等于 += per
pct = KikakuSigotoNow * 100 / KikakuSigotoMax;   // 0x1A65CA–0x1A6609
```

### 4.3 里程碑

`StopTime` 兼作「暂停计时器」：触发里程碑后先置 1 暂停推进，累计到 30 后清零并抛出事件（人事/会议演出）。

| 进度 | 守卫字段 | 动作 | RVA |
|---|---|---|---|
| `pct >= 40` | `KikakuEventTime[2] == 0` | `StopTime 0→1`；`StopTime >= 30 → 0`，`EventTime[2]=1`，`AddEvent(0xC,0,0)` | 0x1A6609 / 0x1A6854 |
| `pct >= 80` | `KikakuEventTime[3] == 0` | 同上，`EventTime[3]=1`，`AddEvent(0xD,0,0)` | 0x1A68E0 / 0x1A6B26 |
| `SigotoNow >= SigotoMax` | （100%） | `SigotoNow = SigotoMax` 夹取；`StopTime 0→1`；`StopTime >= 30 → 0`，`AddEvent(1,0,0)` | 0x1A6BA0 / 0x1A6C1A / 0x1A6D52 |

- `KikakuEventTime`（0x5B0），下标 2/3 分别对应 40%/80% 已触发标记，防止重复。
- 100% 完成后 `SigotoNow` 被夹到 `SigotoMax`，不会溢出。
- `KikakuStopTime`（0x5A8）非 0 期间，`SigotoNow` 不增长；30 tick 的停顿就是原版的 milestone 演出等待。

---

## 5. 开发中的随机事件

位于 `MainProcess` 的开发事件段（RVA 约 0x185E00–0x1868xx）。

### 5.1 计时器

`KikakuZenkaiTime`（0x5B4）是一个 4 槽计数器，每 tick 各自自增，承担不同随机事件/周期：

```
ZenkaiTime[0] += 1;
if (ZenkaiTime[0] > TimeDayWidth * 0x30)
    ZenkaiTime[0] = TimeDayWidth * 0x30;      // 0x185D8C / 0x185EF9，封顶 48 天宽

ZenkaiTime[1] += 1;                           // 0x185F63
ZenkaiTime[2] += 1;                           // 0x185FC7
ZenkaiTime[3] += 1;                           // 0x18602B
if (ZenkaiTime[3] >= TimeDayWidth * 7) {      // 0x1860DD
    ZenkaiTime[3] = -Rndm(0, 5);              // 0x186176，0..-4 的随机负偏移
    ...开发随机事件抽签（§5.2）...
}
```

各槽用途（按读取点归纳）：

| 槽 | 用途 | 证据 |
|---|---|---|
| 0 | 职员会议事件计时：`> TimeDayWidth*8` 后每 tick 4% 触发（0x190B8F）；事件处理后清零（0x190E57） | 0x190B8F / 0x190E57 |
| 1 | 本業予約清除：`>= 400` 无条件清除、`< 400` 仅清值为 1 的条目（0x193C03 / 0x193DCD）；`HumanBallMode==2` 时计数归 0（0x196043） | 0x193C03 / 0x196043 |
| 2 | 只自增，已解出代码内未见读取点（疑似废弃或未走到的分支） | 0x185FC7 |
| 3 | 开发随机事件倒计时：`>= TimeDayWidth*7` 触发一次，然后重置为负随机量 | 0x1860DD / 0x186176 |

### 5.2 抽签闸门（0x18609F–0x1861F5）

```
if (KikakuZenkaiTime[3] < TimeDayWidth * 7) return;          // 未到间隔
if (SigotoNow*100/SigotoMax < 20) return;                    // 进度不足 20%
r = Rndm(0, 100);                                            // 0..99，存 [ebp-8]
```

`Rndm(0,2) == 0` → **Section A**（坏事件/事件编号 7）；否则 → **Section B**（好事件/事件编号 8）。

### 5.3 Section A（`EventTime[7]`）

先判 `KikakuEventTime[7] != 0` 则跳过（该局已触发过）。

| 条件 | 结果 |
|---|---|
| `r <= 15 && KikakuMode <= 2 && GameMax >= 5` | `EventTime[7]=1`，`KikakuPara[5] = max(0, Para[5]-10)` |
| `r <= 25 && GameMax >= 10` | `EventTime[7]=2`，`KikakuPara[0..3] *= (70-Rndm(0,10))/100` |

即坏事件会削参数（第 5 项 -10，或四项按 60%–70% 缩水）。

### 5.4 Section B（`EventTime[8]`）

先判 `KikakuEventTime[8] == 0`。

| 条件 | 结果 |
|---|---|
| `r <= 15`，且 `Para[0] > 80`、`GameMax >= 5`、`HardDevelop[KikakuHard] >= 3`、`Rndm(0,100) <= 90` | `EventTime[8]=1` |
| `r <= 25`，且 `GameMax >= 8`、`Para[0] > 50` | `EventTime[8]=2`，`Para[5] += 20`（上限 100），`Para[6] += 10`（上限 100） |
| `r <= 33`，且 `Para[0] > 30`、`KikakuMode <= 0`、`GameMax >= 5` | `EventTime[8]=3`；`Para[i] < 30 ? += 10+Rndm(0,5) : *= (115+Rndm(0,30))/100` |

### 5.5 事件回写

```
if (KikakuEventTime[7] > 0) AddEvent(7, EventTime[7], 0x1F);   // 0x1868B3
```

- `KikakuZenkaiTime`（0x5B4）、`KikakuEventTime`（0x5B0）。
- `GameMax`（0x724）在这里当作「已发售作品数」阈值使用，与销量段的畅销榜条件同字段。

### 5.6 KikakuZenkaiTime 补充（种子与人类事件）

- 新游戏初始化（0x1B50F3）：`[0] = TimeDayWidth * 2`，`[1..3] = 0`。
- **四个槽每 tick 各自 +1**（MainProcess：`[0]` 0x185D8C、`[1]` 0x185F49、`[2]` 0x185FAD、`[3]` 0x186011）。
- `[0]` 人类来访：`> TimeDayWidth*8` 且 `Rndm(0,100) < 4`（`Housin == 3` 时再加 `Rndm(0,10) <= 3`）触发，触发后归 0（0x190B38）。未触发时另有饱和上限：`> TimeDayWidth*0x30` 则钳到 `TimeDayWidth*0x30`（0x185E58–0x185EFF），防止无限增长。
- `[1]`：每 tick 检查本業予約：`>= 400` 时无条件清零 `ZisyaYoyakuHonou[HumanZisya[idx]]`；`< 400` 时仅当该值 `== 1` 才清零（0x193C03 / 0x193C19 / 0x193DCD）。`HumanBallMode[i] == 2` 时 `[1]` 归 0 并播放音效（0x195F6E–0x196043）。
- `[3]`：`>= TimeDayWidth*7` 时归 `-Rndm(0,5)`（0x186075–0x186176）；再要求进度 `SigotoNow*100/SigotoMax >= 20`，然后 50% 抽签进入事件链（§5.2）。
- `[2]`：每 tick 自增并写入存档，但全代码无任何比较/读取点（getter 调用点已穷举），**写多读零**，复刻可视为无效槽位。

> 更正：旧版把 `0x30` 当作 `[0]` 的种子；实际它是 `[0]` 的自增上限，真正的新游戏种子是 `TimeDayWidth * 2`。

### 5.7 KikakuPara 语义表（0x5C0）

| idx | 名称 | 来源 / 用途 |
|---|---|---|
| 0 | おもしろさ | 开发参数，评审与人气核心（§7） |
| 1 | 独創性 | 同上；组合修正（§7.2） |
| 2 | グラフィック | 同上 |
| 3 | サウンド | 同上 |
| 4 | バグ | バグ残数；`> 0` 不能完成，进入バグ取り（Mode 1）；case 0xC 收尾封顶 ≤80 |
| 5 | 期待度（推定） | 企画确定：`Para[5]=0`，`KaishaDendou>0` 时 `+= min(KaishaDendou+10, 20)`；宣伝处理中按 `Δ=(ZyanruNinkiNow+NaiyoNinkiNow)/10` 增长（闸门见下），上限 100；case 0xC 收尾封顶 ≤80 |
| 6 | 知名度 | 已发售硬件普及台数 `GameZinko` 前 10 格求和分档（见下）+ `Rndm(0,3)`；宣伝企画 `SendenKikakuTimeiUp` 追加，封顶 100 |

`Para[5]` 的宣伝增长闸门（0x2084A8–0x2085BC）：仅当 `Para[5] + Δ < SendenKikakuTimeiMax[SendenIndex] / 2` 时累加，随后钳到 100。

`Para[6]` 的分档（case 0xC，0x144B40–0x144D8B）：

| `sum = Σ GameZinko[前10格]` | `Para[6]` 基数 |
|---|---|
| < 100 | `sum / 10` |
| 100–499 | `10 + (sum-100)/20` |
| 500–1499 | `30 + (sum-500)/50` |
| 1500–2999 | `40 + (sum-1500)/150` |
| ≥ 3000 | `50` |

最后 `Para[6] += Rndm(0,3)`（即 +0–2）。

- `Para[0..3]` 的日文名有 UI 字面量直接确认；`Para[4] = バグ` 由「バグ取り作業」台词与调试菜单置 999 确认。
- `Para[5]/[6]` **不进入** GameNinki 计算与销量公式，只用于界面展示与事件修正。
- `Para[6]` 由字段名 `SendenKikakuTimeiUp`（知名度アップ）直接确认；`Para[5]` 名称由并列字面量「期待度/知名度」与来源推断，未与 UI 槽位直接对上（见 §9）。

---

## 6. 完成判定

### 6.1 自社企画（Mode 0 / 1，0x1A6B63–0x1A6E75）

开发量满后的完成与バグ取り：

```
// 0x1A6B63：进度达到上限
if (KikakuSigotoNow >= KikakuSigotoMax) {
    KikakuSigotoNow = KikakuSigotoMax;          // 钳到上限
    if (KikakuStopTime == 0) KikakuStopTime = 1;
    if (KikakuStopTime >= 30) {                 // 停 30 tick 后抛完成
        KikakuStopTime = 0;
        AddEvent(1, 0, 0);
    }
}

// 0x1A6D64：Mode 1（バグ取り待ち）
if (KikakuMode == 1) {
    if (KikakuPara[4] > 0) return;              // 还有バグ → 不完成
    AddEvent(1, 0, 0);                          // バグ清零 → 完成
}
```

配套的 `DoEvent(1)`（0x14C3C4 起）分支：

- `Para[4] == 0 && Mode == 0` → `Mode = 1`，随后进入完成对话，末段 `Mode = 2`（0x14CC43）。
- `Para[4] > 0 && Mode == 0` → 走标题/続編对话，并在 `Para[4] >= 1` 时 `Mode = 1`（0x14CD92），即转入バグ取り。
- `Para[4]` 就是バグ残数（§5.7）；归零后 Mode 1 的 tick 才会抛完成事件。
- `Mode 2` 是**発売待ち**：UI 在 `KikakuMode == 2` 下由 `KeyFlag 0x6B` 显示発売菜单、`StatusX == 1` 确认后调 `CommonCode(9)`（0x20AA3F / 0x20AB07 / 0x20ACB7）。発売处理的收尾把 `SigotoNow=0、Mode=0`，回到可新企画状态。レビュー（`CommonCode(0xA)`）不在完成时执行，而是在 `CommonCode(9)` 内部（0x148846）。

### 6.2 受注案件交付（`KikakuMode == 5`，0x1A6FFC–0x1A73C1）

```
for (k = 0; k <= 3; k++) {
    if (ZyuchuPara[KikakuZyuchu][k] > KikakuPara[k]) {  // 未达标
        abort;                                          // 不抛完成事件
    }
}
AddEvent(1, 0, 0);                                      // 全部达标 → 交付
```

- 只比较前 4 项参数（`k=0..3`），逐项要求 `KikakuPara >= ZyuchuPara`，任意一项不足即失败/延期。
- 完成事件统一是 `EventMode=1`，之后进入与自社企画相同的完成流程：完成对话 → `Mode=2`（発売待ち）→ 発売确认 → `CommonCode(9)`。

### 6.3 硬件企画（`KikakuMode == 7 / 8`）

自社ハード开发分两阶段，共用同一套被动完成判定（0x1A7419–0x1A7846）：

```
if (KikakuMode == 7 || KikakuMode == 8) {
    for (k = 0; k <= 3; k++) {
        if (KikakuNewHardPara[k] > KikakuPara[k]) return;   // 未达标
    }
    AddEvent(1, 0, 0);                                      // 两阶段都抛完成事件
}
```

- Mode 7 = **前半工程（有償）**：case 0xD 初始化，目标 `NewHardPara[0]/[2]`，`Para` 从 0 成长。完成后 `DoEvent(1)` 走 Mode 7 分支（0x14CEDC），显示「自社ハード開発の前半工程が完了しました!!／これから後半工程に入ります。」并设 `KaiwaNextAction = 0x1e`。
- Mode 8 = **後半工程（無償）**：由 `KaiwaNextAction = 0x1e` → `CommonCode(0xE)` 启动，目标 `NewHardPara[1]/[3]`。完成后 `DoEvent(1)` 走 Mode 8 分支（0x14CE70），显示「ついに自社ハードが完成しました!!…」并设 `KaiwaNextAction = 0x1b`，进入命名/出荷。
- 两阶段各自清空 `Para`（case 0xD / 0xE），所以每阶段只考核本阶段写入的两项目标；另一阶段的目标为 0，恒满足。
- 进度 tick 与软件开发共用 `SigotoNow/SigotoMax`（初始 `SigotoMax = 100`）。
- 入口：菜单 0x1d + Yes/No 确认（`ModeCaption = 0x9B`）→ `CommonCode(0xD)`；后续由对话 NextAction 0x1e → `CommonCode(0xE)`（全代码唯一调用点）。

---

## 7. レビューと発売（CommonCode 0xA / 0x9）

### 7.1 レビュー（CommonCode case 0xA，0x143C90 由 0x148846 调用）

4 位评审依次评分，每位基于开发参数 `KikakuPara[0..3]`（`GamePara` 已在発売开头复制）。

| k | 加权系数（Para0,Para1,Para2,Para3） | 额外修正 |
|---|---|---|
| 0 | 300, 200, 100, 100（整体 /100） | ×(90+Rndm(21))/100（90%–110%） |
| 1 | 200, 300, 100, 100（整体 /100） | `Rndm(10) <= 6` 时 ×112/100 |
| 2 | 100, 100, 250, 250（整体 /100） | 无 |
| 3 | 200, 170, 160, Para3×250 或 ×170（整体 /100） | 见下 |

评审 3 有一处共用抽签：

```
if (Rndm(10) > 1) { Para3 项 = Para3*250; score = score * 90 / 100; }   // 80%
else              { Para3 项 = Para3*170; score = score * 130 / 100; }  // 20%
```

每位评审计分后、映射点数前，统一检查：

```
if (GameMax == 2) score = score * 110 / 100;    // 0x146234–0x146251
```

#### 分数 → 点数映射（升序 jle，0x1462xx–0x1465xx）

| score | point |
|---|---|
| ≤ 40 | 1 |
| ≤ 100 | `Rndm(2) + 2`（2–3） |
| ≤ 250 | `Rndm(3) + 3`（3–5） |
| ≤ 300 | `Rndm(3) + 4`（4–6） |
| ≤ 400 | `Rndm(2) + 5`（5–6） |
| ≤ 500 | `Rndm(2) + 6`（6–7） |
| ≤ 650 | `Rndm(2) + 7`（7–8） |
| ≤ 1100 | `Rndm(2) + 8`（8–9） |
| ≤ 1300 | `9 + Rndm(4)/3`（9–10） |
| > 1300 | `Rndm(2) + 9`（9–10） |

#### 汇总与调试

```
CrossTen[k] = point;                                   // k = 0..3
GameCrossTen[GameIndex] = CrossTen[0]+CrossTen[1]+CrossTen[2]+CrossTen[3];   // 0x1466FF–0x146779
if (DebugNextDendo == 1) { CrossTen[0..3] = 9; DebugNextDendo = 0; }   // 0x146607–0x146635
```

- `Rndm(n)` 返回 `[0, n-1]`；`Rndm(4)/3` 的整数除法只会得到 0 或 1。
- 总分 `GameCrossTen` 上限 40，是销售寿命阶梯（§7.3）的唯一输入。
- `DebugNextDendo`（静态 0x128）是调试作弊位：当调试菜单 `DebugZougakuX`（0x124）==3 时被置 1（0x2441B5），下一次レビュー强制 9/9/9/9 后清零。正常流程恒为 0，复刻时可忽略。

### 7.2 発売时的初始人气 GameNinki（case 0x9）

#### 参数字段复制与槽位

```
GamePara[GameIndex][0..4] = KikakuPara[0..4];     // 0x146790–0x146802
slot = 扫描 HanbaiGame，取值为 999(0x3E7) 或 -1 的第一个空位
```

#### 基础人气累加（0x146EBF–0x147B15）

```
GameNinki[GameIndex] = 0;                                   // 0x146EBF
GameNinki += ZyanruNinkiNow[KikakuZyanru];                  // 0x146F3C，×50/50 为编译恒等
GameNinki += NaiyoNinkiNow[KikakuNaiyo];                    // 0x146F71，同上
GameNinki += ZyanruLevel[KikakuZyanru] * 30 / 50;           // 0x146FAD
GameNinki += NaiyoLevel[KikakuNaiyo] * 30 / 50;             // 0x146FD7
GameNinki += KaishaNinki;                                   // 0x14717F
GameNinki += statBonus(Para0) + statBonus(Para1)
           + statBonus(Para2) + statBonus(Para3);            // 0x147B15 一次性累加
```

`statBonus` 按阈值 100 / 200 / 500 分段线性，各参数权重不同。Para0、Para1 共用一个完整阶梯（0x1472DA 起）：

| Para 值 | bonus |
|---|---|
| < 100 | `Para * 45 / 100` |
| 100–199 | `45 + (Para-100)/4` |
| 200–499 | `70 + (Para-200)/15` |
| ≥ 500 | `90 + (Para-500)/50` |

Para2、Para3 共用同一组较低阶梯（0x1476E3 起 / 0x1478FF 起）：

| Para 值 | bonus |
|---|---|
| < 100 | `Para * 25 / 100` |
| 100–199 | `25 + (Para-100)/10` |
| 200–499 | `35 + (Para-200)/30` |
| ≥ 500 | `45 + (Para-500)/100` |

> 0x146F25–0x1472B8 之间还有两段只用于调试 `Print` 的计算（`KikakuEventTime[0]` 与 `Para[5]/[6]` 的展示值），**不累加进 `GameNinki`**，复刻时忽略。

#### 阈值乘算（0x147B93–0x147E49）

在基础人气累加完成后，再按 `Para0`、`Para1` 的相互关系乘三道系数（依次乘算，未达条件跳过）：

```
if (Para0 > 50)  GameNinki = GameNinki * 120 / 100;            // 0x147B93
if (Para0 > 100) GameNinki = GameNinki * 108 / 100;           // 0x147Cxx
if (Para1 > 60 && Para0 < Para1 * 75 / 100)
                 GameNinki = GameNinki * 65 / 100;            // 0x147Dxx
```

末条表示「内容（Para1）高、但画面（Para0）明显拖后腿」时打折：`Para0 < Para1 * 3/4` 触发。

#### 组合（KumiZyanruNaiyo）修正（0x147F31–0x148217）

combo 是発売开头算出的有符号字节（0–5），随后按值套加数（`ebx`、`esi`）：

```
rowIdx = ZyanruPoint[ GameZyanru[GameIndex] ];       // 0x146E0C–0x146E3C
colIdx = NaiyoPoint [ GameNaiyo [GameIndex] ];       // 0x146E5C–0x146E86
combo  = KumiZyanruNaiyo[rowIdx][colIdx];            // sbyte，0x146E96 取符号扩展
GameNinki[GameIndex] = 0;                            // 0x146EBF
```

即 `KumiZyanruNaiyo` 是「ジャンル系统点数 × 内容点数」的二维表：行 = 类型点数档（`ZyanruPoint`），列 = 内容点数档（`NaiyoPoint`），不是直接用原始索引。

| combo | ebx | esi | 合计追加 |
|---|---|---|---|
| 0 | 0 | 0 | 0 |
| 1 | 15 | 25 | +40 |
| 2 | 20 | 50 | +70 |
| 3 | 0 | `Rndm(0,4) <= 2 ? -20 : 0`（3/4 概率 -20） | 0 / −20 |
| 4 | 0 | `Rndm(0,4) == 0 ? -60 : -40`（1/4 概率 -60） | −60 / −40 |
| 5 | `GamePara[1] < 30 ? 10 : 0` | 见下 | — |

combo 5 的 `esi` 分档：

```
if (GamePara[1] < 30)      esi = (Rndm(0,3) == 0) ? +25 : -10;   // 1/3 +25
else if (GamePara[1] < 80) esi = (Rndm(0,3) == 0) ? +30 : -15;   // 1/3 +30
else                       esi = Rndm(0,3)==0 ? +35
                               : Rndm(0,3)==0 ? +10 : -15;       // 各 1/3
```

应用点：`GameNinki += ebx`（0x1481E6）、`GameNinki += esi`（0x148217）。`combo` 取自二维表 `KumiZyanruNaiyo[ZyanruPoint[GameZyanru]][NaiyoPoint[GameNaiyo]]`（有符号字节，0–5），即「ジャンル系统点数档 × 内容点数档」的组合值。

#### 発売修正（0x148224–0x1484xx）

```
if (KikakuEventTime[7] == 1) GameNinki = GameNinki * 50 / 100;    // 0x14827F
if (KikakuEventTime[8] == 1) GameNinki = GameNinki * 130 / 100;   // 0x1483C8
if (KikakuEventTime[8] == 2) GameNinki = GameNinki * 118 / 100;   // 0x148344
if (KikakuEventTime[8] == 3) 无变化
if (KikakuHousin == 1) {
    GameNinki = (Rndm(0,3) == 0) ? GameNinki * 50 / 100
                                 : GameNinki * 70 / 100;          // 0x14848F
}
```

#### レビュー调用与事后人气

```
CommonCode(0xA);                      // 0x148846，生成 GameCrossTen（见 §7.1）

HardUpNinki[KikakuHard]          += GameCrossTen / 6;   cap 50;   // 0x1488B4 起
ZyanruNinkiNow[KikakuZyanru]     += GameCrossTen / 15;  cap 80;   // 0x1489xx
NaiyoNinkiNow[KikakuNaiyo]       += GameCrossTen / 15;  cap 80;   // 0x148Axx

cross = GameCrossTen;
k = (cross >= 36) ? 4 : (cross >= 32) ? 3 : 2;                     // 0x148Bxx
GameNinki += cross * k;                                            // 0x148BEA
```

- 上限（50 / 80 / 80）为 `min(现值, cap)` 语义，超过即夹紧。
- 最后一步把总分再按档位乘 2/3/4 追加进 `GameNinki`，是発売初期人气的最后一笔加成。

#### GameMax 修正（0x148C69–0x149024）

`GameMax`（0x724）是**累计已发售作品数**：软件发售在 `CommonCode(9)` 返回后 `GameMax = GameMax + 1`（0x248981）；发售处理期间它等于「此前作品数」（首作为 0）。硬件/受注发售另有 UI 侧自增（0x21DE47，`ModeForm == 0x16 && KeyFlag == 7` 时），语义相同。

発売后按 `GameMax` 再做一轮调整：

```
if      (GameMax == 0) GameNinki = GameNinki * 70  / 100;   // 0x148D58，首作
else if (GameMax == 1) GameNinki = GameNinki * 90  / 100;   // 0x148D16
else if (GameMax == 2) GameNinki = GameNinki * 110 / 100;   // 0x148CD1
// GameMax >= 3 不乘

if (GameMax < 5) GameNinki += GameMax * 5;                  // 0x148DD9–0x148E30

if (GameNinki < 300 && Rndm(0,4) == 0)                       // 0x148E73
    GameNinki = GameNinki * 133 / 100;                       // 1/4 概率
```

- 早期作品吃人气折扣、第 3 作有小幅加成；`GameMax >= 3` 后不再乘系。
- 同一字段还驱动：レビュー第 3 作的 `GameMax == 2 → ×110`（§7.1）、`GameMax >= 3` 的解锁判定（0x17A553）、`GameMax == 0x20` 的成就/提示（0x2489A1）。
- `GameNinki < 300` 时才有 1/4 概率吃到 ×133，属于「低人气尾盘补正」。

#### 销售槽位注册（0x14904C–0x149568）

```
GameHanbai[GameIndex] = slot;
HanbaiGame[slot]      = GameIndex;
HanbaiTime[slot]      = 0;
HanbaiWeekly[slot][0] = 0;
EventCall[0]          = 0;            // 0x149568
```

`HanbaiLong/Bonus/NinkiLong` 的赋值见 §7.3；之后按 `sales_formula.md` 每 tick 结算。

### 7.3 销售寿命阶梯（GameCrossTen → HanbaiLong）

`GameCrossTen` 总分（0–40）决定 `HanbaiLong[slot]`（0x149910–0x149BD4，升序 jle 链）：

| `GameCrossTen` | 系数 K | 分支 RVA |
|---|---|---|
| ≤ 8（含 ≤ 4） | 6 | 0x149B99 |
| ≤ 12 | 6.5 | 0x149B59 |
| ≤ 16 | 7 | 0x149B16 |
| ≤ 20 | 7.5 | 0x149ADC |
| ≤ 24 | 8 | 0x149AA0 |
| ≤ 28 | 8.5 | 0x149A66 |
| ≤ 30 | 9 | 0x149A2A |
| ≤ 32 | 10 | 0x1499EE |
| ≤ 34 | 10.5 | 0x1499B4 |
| ≤ 36 | 11 | 0x14997A |
| ≤ 37 | 11.5 | 0x14992F |
| ≤ 40 | 12 | 0x149910 |
| > 40 | 不设置（不可达） | — |

```
HanbaiLong[slot]      = TimeWeekHanbai * K;     // 0x149BD4
HanbaiBonus[slot]     = HanbaiLong[slot] * 7 / 10;          // 0x149C20–0x149C3E
HanbaiNinkiLong[slot] = max(0, HanbaiLong[slot] - 30);      // 0x149C6D–0x149CCF
```

- 小数档（6.5/7.5/8.5/10.5/11.5）以 `×CONST/10` 的整数截断实现；复刻时按 `trunc(TimeWeekHanbai*K)`。
- `TimeWeekHanbai`（0x1A8）`cctor` 初值 10；即满分游戏寿命 120 tick、人气寿命下限约 90。
- 之后进入 `sales_formula.md` 的每 tick 结算；`HanbaiLong/Bonus/NinkiLong` 的衰减也由那边处理。

---

## 8. 地址 / 字段速查

getter 形态：`mov eax,[ecx+disp]; ret`；setter：`mov [ecx+disp],eax; ret 4`。
静态对象：`call 0x3D80(TypeInfo)` 得 `[TypeInfo+0x5C]`。

### 8.1 企画 / 开发字段

| 字段 | disp | 备注 |
|---|---|---|
| KikakuHiyou | 0x568 | 制作費（case 0xD 扣除） |
| KikakuHard | 0x56C | 平台索引 |
| KikakuZyanru | 0x570 | 类型索引 |
| KikakuNaiyo | 0x574 | 内容索引 |
| KikakuCPU | 0x578 | |
| KikakuMedia | 0x57C | |
| KikakuKeitai | 0x580 | |
| KikakuSigotoNow | 0x584 | 当前开发量 |
| KikakuSigotoMax | 0x588 | 开发量上限 |
| KikakuProject | 0x58C | |
| KikakuStartDay | 0x590 | |
| KikakuMode | 0x594 | 8 ハード後半(無償) / 7 ハード前半(有償) / 0 ソフト開発 / 5 受注 / 1 バグ取り / 2 発売待ち |
| KikakuSeries | 0x598 | -1 = 自社新企画 |
| KikakuZyuchu | 0x59C | 受注索引 |
| KikakuHousin | 0x5A4 | 方針：0/3 无系数，1 ×75%，2 ×115%，4 预留空闲职员（不改 SigotoMax） |
| KikakuStopTime | 0x5A8 | 暂停计时器（里程碑） |
| KikakuNewHardPara | 0x5AC | 硬件企画参数 |
| KikakuEventTime | 0x5B0 | 下标 0/2/3/7/8 各有用途 |
| KikakuZenkaiTime | 0x5B4 | 随机事件计时 |
| KikakuDevelop | 0x5B8 | 开发职员/等级计数，决定 per |
| KikakuPara | 0x5C0 | 开发参数（0–4 主参数） |
| KikakuDevSyain | 0x5C4 | 开发职员表 |
| KikakuItemTimeP | 0x600 | |
| ParaName | 0x604 | 参数名 |

### 8.2 受注 / 游戏 / 销售字段

| 字段 | disp | 备注 |
|---|---|---|
| ZyuchuEnabled | 0x6D8 | 2 = 已接单 |
| ZyuchuAnken | 0x6DC | 案件种类 |
| ZyuchuSimekiri | 0x6E4 | 期限 |
| ZyuchuPara | 0x6F0 | 交付要求参数 |
| GameMax | 0x724 | 已发售作品累计数（発売处理期间=此前作品数）；レビュー/事件/解锁阈值 |
| GameIndex | 0x728 | 当前游戏索引 |
| GameTitle | 0x734 | |
| GameHanbai | 0x748 | 游戏→槽位 |
| GameCrossTen | 0x74C | レビュー总分（0–40） |
| GameNinki | 0x750 | 発売初始人气 |
| GamePara | 0x784 | 発売时从 KikakuPara 复制 |
| HanbaiGame | 0x788 | 槽位→游戏（空位 999/-1） |
| HanbaiTime | 0x78C | |
| HanbaiBonus | 0x790 | |
| HanbaiLong | 0x794 | 销售寿命 |
| HanbaiNinkiLong | 0x79C | 人气寿命 |
| HanbaiWeekly | 0x7A0 | [槽位][0] 累计 |
| EventCall | 0x9D8 | 里程碑开关，[0] 発売时清零 |

### 8.3 资源 / 公司字段

| 字段 | disp | 用途 |
|---|---|---|
| KaishaNinki | 0x4BC | 公司人气（直接加进 GameNinki） |
| HousinHiyou | 0x524 | 方針制作費系数（百分比） |
| CPUDevPoint | 0x534 | 新硬件参数种子 |
| MediaDevPoint | 0x548 | |
| KeitaiDevPoint | 0x55C | |
| KumiZyanruNaiyo | 0x7B4 | ジャンル×内容 组合表，值 0–5，驱动発売 combo 修正（§7.2） |
| ZyanruPoint | 0x7D8 | |
| ZyanruHiyou | 0x7E0 | 类型制作費 |
| ZyanruNinkiNow | 0x7E8 | 类型当前人气 |
| ZyanruSigoto | 0x7EC | 类型开发量 |
| ZyanruLevel | 0x7F0 | 类型等级 |
| NaiyoPoint | 0x818 | |
| NaiyoHiyou | 0x820 | 内容制作費 |
| NaiyoNinkiNow | 0x828 | 内容当前人气 |
| NaiyoSigoto | 0x82C | 内容开发量 |
| NaiyoLevel | 0x83C | 内容等级 |
| HardKaihatuhi | 0x884 | 平台开发費 |
| HardHiyouKeisu | 0x888 | 平台制作費系数（百分比） |
| HardSigoto | 0x898 | 平台开发量 |
| HardDevelop | 0x8A4 | 平台开发等级 |
| Shikin | 0xA2C | 现金 |
| TimeWeekHanbai | 0x1A8 | cctor = 10 |

### 8.4 getter / setter

| RVA | 访问器 | 字段 |
|---|---|---|
| 0x32B0 / 0x42A0 | get/set_KikakuMode | 0x594 |
| 0x3340 / 0x4310 | get/set_KikakuSigotoNow | 0x584 |
| 0x3330 / 0x4300 | get/set_KikakuSigotoMax | 0x588 |
| 0x3230 / 0x4240 | get/set_KikakuDevelop | 0x5B8 |
| 0x3350 / 0x4330 | get/set_KikakuStopTime | 0x5A8 |
| 0x3240 | get_KikakuEventTime | 0x5B0 |
| 0x32E0 | get_KikakuPara | 0x5C0 |
| 0x4260 | set_KikakuHiyou | 0x568 |
| 0x3810 / 0x4520 | get/set_Shikin | 0xA2C |
| 0x2A60 | get_HardKaihatuhi | 0x884 |
| 0x3BD0 | get_ZyanruHiyou | 0x7E0 |
| 0x3570 | get_NaiyoHiyou | 0x820 |
| 0x2A40 | get_HardHiyouKeisu | 0x888 |
| 0x2B80 | get_HousinHiyou | 0x524 |
| 0x35D0 | get_NaiyoNinkiNow | 0x828 |

### 8.5 辅助函数

| RVA | 作用 |
|---|---|
| 0x2000 / 0x2030 / 0x2060 | int add / mul / sub（后压入 − 先压入） |
| 0x2010 / 0x2040 / 0x2070 | 64 位 add / mul / sub |
| 0x1084F0 | 64 位 div |
| 0x2160 / 0x21C0 / 0x2190 | 元素地址 / 取值 / 取 byte |
| 0x2340 / 0x2380 | 空检查 / 赋元素值（先压 value 再压 index） |
| 0x3D80 | 静态字段基址 |
| 0x1BAB20 | `Rndm(min,max)` → `[min, max-1]` |
| 0x137E10 | `AddEvent(mode, temp, temp2)` |
| 0x13A2C0 | `AddKaiwa(string, modori)` |
| 0x1B9510 | `Print(string)` |
| 0x13DDC0 | `Calcu(long money, int mode)` |
| 0x143C90 / 0x143CD0 | `CommonCode`（1 参 / 3 参） |
| 0x1DB510 | `LT(string)` |

魔数除法：`0x51EB851F` sar5 = /100、sar4 = /50；`0x66666667` sar2 = /10；
`0x55555556` = /3；`0x88888889` = /15 或 /30（看后续移位）。

---

## 9. 未验证 / 保守结论

### 9.1 本轮已结案（原 §9 项）

- **付款双路径不重复**：软件在 UI 扣 `Shikin`（§2），有償ハード走 `CommonCode(0xD)` 的 `Calcu(-KikakuHiyou,2)`，入口互斥（§2、§3.2）。
- **`KumiZyanruNaiyo` 索引**：`[ZyanruPoint[GameZyanru]][NaiyoPoint[GameNaiyo]]`，有符号字节 0–5（§7.2）。
- **`KikakuZenkaiTime`**：4 槽「前回イベント経過」计时器，种子/闸门/重置见 §5.6。
- **Mode 7 / 8**：自社ハード的前半（有償）/ 後半（無償）两阶段，完成判定与对话衔接见 §6.3。
- **`GameMax`**：已发售作品累计数（软件发售 +1、硬件/受注发售 +1）；`+0x128`（DebugNextDendo）是调试用一键 9/9/9/9，不参与正常流程。
- **`Para` 名称**：`[0..4] = おもしろさ/独創性/グラフィック/サウンド/バグ`；`[4]` 为バグ残数；`[5]/[6]` 见 §5.7。
- **完成→発売→レビューの衔接**：完成事件 → `DoEvent(1)` → `Mode 1`（バグ取り，`Para[4]>0`）/ `Mode 2`（発売待ち，`Para[4]==0`）→ UI 発売确认（`Mode 2 && KeyFlag 0x6B` → `StatusX 1`）→ `CommonCode(9)` 内部调 `CommonCode(0xA)`（唯一调用点 0x148846）→ 発売收尾 `SigotoNow=0、Mode=0`（0x1469E6）。
- **截断除法**：全文统一 C# int 截断；JS 用 `trunc`，`Rndm` 用 `min + floor(rand()*(max-min))`。

### 9.2 本轮追踪结果（原 9.2 各项）

**有償ハード `KikakuHiyou` 来源（已结案）**

对 `set_KikakuHiyou`（thunk 0x4260）的调用点做了全扫描，写入点只有以下几处：

| 地址 | 场景 | 写入值 |
|---|---|---|
| 0x1FA130 | 软件付款/结算页 | 计算出的制作費 `[ebp-0x3c]` |
| 0x21A8F2 | `ModeForm==6` 社員配置确认 | `KikakuHiyou += SyainHiyou[SyainIndex]`，同处先 `Calcu(-SyainHiyou[…])` 扣现金 |
| 0x21B53A | `ModeForm==7` 社員配置确认 | 同上（第二套配置页/第二种企画） |
| 0x239751 | 项目收尾 | `KikakuHiyou = 0`（同时 `SigotoNow=1`、`Mode=0`、`StopTime=0`） |

- 读取点 0x23901B：取消时 `Shikin += KikakuHiyou` 原额退回。
- **结论**：不存在独立的硬件成本公式；有償ハード在 case 0xD 扣的 `KikakuHiyou` 就是社員配置阶段各员工 `SyainHiyou` 的累计和。
- **待游戏内验证**：配置确认时已用 `Calcu` 扣过一次现金，case 0xD 又 `Calcu(-KikakuHiyou)` 扣一次；静态无法判断二者是否为“先垫付后结算/取消可退”的同笔款项，复刻时按“仅 case 0xD 扣一次”处理并保留该差异说明。

**`KikakuZenkaiTime` 读取点（已结案）**

- 四槽每 tick 各自 +1；`[2]` 只写不读；`[0]/[1]/[3]` 的消费逻辑已全部定位，详见 §5.6。

**Mode 2 発売菜单（已结案）**

- 唯一入口 0x20AA3F：`KikakuMode==2 && KeyFlag==0x6B && StatusX==0` → 弹出确认对话；`StatusX==1 && KeyFlag==7` → `CommonCode(9)`（0x20ACB7）。该 handler 内没有其它可选菜单项。

**`KikakuDevelop`（已结案）**

- 写入只有两处：0x185994（硬件发售收尾归 0）、0x19189F（配置循环里每名职员 +1）。
- 读取点 0x191871、0x1A62EE / 0x1A635E / 0x1A63D0 / 0x1A643B 都是 `> n` 的 UI 判定（画工位职员）。
- 语义为“当前在岗开发人数”，不参与数值计算；软件完成不重置不影响玩法。

**`KikakuNewHardPara` 写入点（已结案）**

- 数组本身只在 `GameForm..cctor`（0x1CA6AF）分配一次：`new int[4]`（`0xACAB0`，count=4、int 类型 0x1109D2E4）。该字段没有 setter 属性，所有赋值都是元素写。
- 全代码元素写只有三组：

| 地址 | 场景 | 写入值 |
|---|---|---|
| 0x144468 / 0x144518 / 0x14459D | `CommonCode` case 0xE（無償・後半） | 先 `[0..3]=0`，再 `[1]=[3]=CPUDevPoint[KikakuCPU]+MediaDevPoint[KikakuMedia]+KeitaiDevPoint[KikakuKeitai]` |
| 0x1447A9 / 0x144859 / 0x1448DE | `CommonCode` case 0xD（有償・前半） | 先 `[0..3]=0`，再 `[0]=[2]=` 同一和 |
| 0x166D88 | `LoadGameData` | 从存档逐项读回 `[i]`（i<4） |

- 索引为 `KikakuCPU`(0x578)/`KikakuMedia`(0x57C)/`KikakuKeitai`(0x580)，数组为 `CPUDevPoint`(0x534)/`MediaDevPoint`(0x548)/`KeitaiDevPoint`(0x55C)。
- **结论**：目标数组不是由硬件规格 UI 填充。规格 UI（`SubKeyEvent` 0x22Axxx/0x230xxx 分支）只改上面三个索引，目标值在企画启动时一次算出，开发中不再变化（除非读档恢复）。原“硬件规格 UI 填充目标”的待办作废。
- 只读消费点（均不回写）：`MainProcess` 0x192569/0x192D6F/0x192F7B（目标>当前则推进 `KikakuPara`）、0x1A74DC/0x1A75C3/0x1A76A9/0x1A7791、0x21417C/0x21423F（以 `ChosenMode` 为下标比较）；`SubKeyEvent` 0x22A907/0x2302AA/0x23036D（规格页比较）；`CallBallEnd`、`DoEvent`、`_draw`、`SaveGameData` 见下。
- `CallBallEnd`（0x13E4C6–0x13E526）：Mode 7/8 时若 `Para[HumanBallIndex[t]] > NewHardPara[HumanBallIndex[t]]`，把 Para 钳回目标值；同一路径前段 `Para[HumanBallIndex[t]] += HumanBallNumber[t]` 并把上限钳到 999（0x13E33C）。
- `DoEvent`（0x1502A3–0x150338）：收集 `NewHardPara[i] > Para[i]` 的下标列表，再以 0..count−1 的随机下标取一项写入 `ChosenMode`(0x3B4)，同时 `ChosenData`(0x3B0)=20。
- `_draw`（0x1D3E15 / 0x1D62B5 附近）：画 4 项数值，阈值 10/100 决定显示档位。
- `SaveGameData`（0x1BBE87 / 0x1BBEBB）：序列化该数组。

**`Para[0..3]` 成长（已结案）**

- 硬件主路径：MainProcess 比较 `KikakuPara[i]` 与 `KikakuNewHardPara[i]`，目标大于当前时递增各自进度计数器（0x192569–0x1926D9）；case 0xD/0xE 把两数组的 `[0..3]` 清零。
- 来访者路径：`CallBallEnd(t, TMode)` 在 Mode 7/8 给 `Para[HumanBallIndex[t]]` 加 `HumanBallNumber[t]`（上限 999），超过硬件目标时钳回目标值。
- 事件路径：`KikakuEventTime[7]` → `Para[5]=max(0,Para[5]-10)`；`KikakuEventTime[8]` → `Para[5]+=20`、`Para[6]+=10`（§5.2）。
- 调试路径：0x244A87 起把 `Para[0..3]` 直接写 999。
**`KikakuUpPara` 方向性升级映射（已结案）**

- **结论先行**：`KikakuUpPara`(0x5D4) 本身就是 `Para` 的下标，**不存在映射/置换表**。取 `0..3` 时分别写入 `おもしろさ/独創性/グラフィック/サウンド`；取 `4` 表示本次判定失败（バグ），升级量不计入 `Para[0..3]`。
- **写入点**（`SubKeyEvent`，`ModeForm==0x2B` 分支，page1 确认键 `KeyFlag==7` 且 `FormTime≠0`、`FormUnload==1`，0x23080E 起）：
  - 0x2308E4 `set_FormPageNow(4)`；0x2308F9 读 `ChosenMode` → 0x23091C `set_KikakuUpPara(ChosenMode)`。
  - 0x230931 读 `ChosenSuccessOK`，若为 0 → 0x230991 `set_KikakuUpPara(4)`（覆盖为バグ）。
  - 0x230ADD 读 `ChosenPoint` → 0x230B00 `set_KikakuUpTime`；0x230B18 `set_KikakuUpRizumu(4)`（每 4 帧出一根条）。
- **第二入口**（道具页，0x231B28 `ItemPoint[ItemIndex] <= 3` 闸门）：0x231B9C `FormPageNow=4`、0x231BD5 `KikakuUpPara=ChosenMode`、0x231C0E `KikakuUpTime=ChosenPoint`、0x231C26 `Rizumu=4`，与主入口一致。
- **条生成**（`DoEvent` page4）：`KikakuUpTime--` 每 `Rizumu` 次生成一根条，条装载 0x15C949 `GaichuUpPara[slot]=KikakuUpPara`（0x15C90D `UpTime=0xF`、0x15C92E `UpMode=2`）。
- **升级量累积**：`_draw5` 每帧 `GaichuParaTime[KikakuUpPara]++`（0x274AB6），到 `4` 时 `0x274B16 GaichuParaPlus[KikakuUpPara]++`（数字闪烁提示），超过数组长 `8` 归零（0x274B9B）；条落地时若 `GaichuParaTime[para] ∈ [1,3]` 再 `GaichuParaPlus[para]++` 并置 `GaichuParaTime[para]=1`（page3 0x15C1FC–0x15C297，page4 0x15CC50–0x15CD80）。
- **结算**：page-3 提交（0x232837 `FormUnload==1`）末尾 0x232E66–0x232F98 循环 `i=0..4`：`KikakuPara[i] += GaichuParaPlus[i]`，随后 0x232FE5 `set_InfoLock(0)`。
- **清零时机**：`GaichuParaPlus[0..4]` 在每次开发/方向开始处全部清零（0x2126F7、0x21804B、0x22E9F0），故升级量是“本次开发一次性结算”。
- **同 handler 附带（Para[5]/[6] 补注）**：0x232981–0x232D58 里 `KikakuPara[5] += GaichuKitai[SyainKyuryo[SyainIndex]]`、`KikakuPara[6] += GaichuTimeido[SyainKyuryo[SyainIndex]]`，二者随后各自 clamp 到 ≤100（0x232C51 / 0x232D4E）。下标 `SyainKyuryo[SyainIndex]` 对来访者行（`SyainSyurui != 0`，`AddSyain` 行 41..60）即为 `AddGaichu.TPoint`（0..17），`GaichuKitai/GaichuTimeido` 数组长 96（cctor `new int[0x60]`），按该 TPoint 取值；普通员工行 `SyainSyurui == 0`，不进入加项分支。
- **复刻要点**：`GaichuParaTime/ParaPlus` 数组下界检查用 `0..4`；`ParaTime` 阈值写死为 4（加计数）和 8（回绕），与 `KikakuUpRizumu=4` 相互独立，两处都要照抄。

**`Para[5]` UI 名称（无法静态确认）**

- UI 文本位于 virtual-only 数据（0x1109xxxx），当前镜像无法静态解码，故「期待度/知名度」的槽位归属仍为推定；增长闸门 0x2084A8–0x2085BC 的代码逻辑已确认。



