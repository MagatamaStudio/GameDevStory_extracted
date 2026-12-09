# ゲーム発展国++ 复刻实现规格（静态网页版，本地自用）

> 依据：本机 Steam 正版构建的 IL2CPP 静态分析（Unity 2019.4.33f1 / x86 / metadata v24.4）。
> 仅用于本机/离线个人使用，不公开分发、不绕过 Steam DRM。
> 本文是“施工图”；公式来源与地址证据见 [development_loop.md](development_loop.md)、
> [sales_formula.md](sales_formula.md)、[save_format.md](save_format.md)。
>
> **所有除法均为 C# int 截断（向零取整）；JS 统一 `Math.trunc(a / b)`，禁止 `floor`。**
> `Rndm(min, max)` 返回 `[min, max−1]`；JS：`min + Math.floor(rand() * (max - min))`。

## 0. 范围与约定

- 目标：纯静态 HTML/JS，无后端、无联网；原版玩法逻辑 1:1，表现层可重写。
- 坐标：`RVA = VA − 0x10000000`；`disp` 为 `GameForm` 静态对象内偏移，仅作溯源。
- 数值：C# `int` 为 32 位有符号；金额累计（`money`）用 64 位（JS `Number` 安全范围内可用）。
- 每项公式“先截断再相加/相乘”，不要合并成浮点后一次取整。
- 原版未验证处用 `⚠` 标注，复刻按保守口径实现并写注释。

## 1. 运行时骨架

原版 `MainProcess` 的调用频率未静态确认；复刻把逻辑统一为**固定逻辑步进**（建议 10Hz，可调）。

```
step():                              // 一次逻辑 tick
  1. 推进时钟 Clock.tick()
  2. if (Clock.hour % (TimeDayWidth / TimeWeekHanbai) == 0)   // 140/10 = 14
          Sales.settleAll()
  3. if (kikaku.sigotoNow > 0 && kikaku.develop > 0)
          Develop.tick()
  4. RandomEvents.tick()             // KikakuZenkaiTime
  5. EventQueue.process()            // EventMode / EventTemp / EventTemp2
  6. Completion.check()              // 自社 / 受注 / 硬件
  7. UI.animationTick()              // 方向升级计数等
```

- 每个 tick 都推进 `TimeHour`；`TimeHour` 到达 `TimeDayWidth` 归零并 `TimeDay++`。
- 一天 10 次销售结算（`TimeHour % 14 == 0`），见 §13。
- `EventQueue` 只在 `MainMode == 0`（非菜单/对话阻塞）时处理。
- 建议把“开发 tick”的 `per` 值按 §7 表执行，步频只影响观感速度，不改公式。

## 2. 游戏状态对象

按原版字段建一个可序列化对象（名字可直接用原版字段名，便于对照文档）：

```
state = {
  clock:  { day: 12, hour: 0, dayWidth: 140, weekHanbai: 10 },
  company:{ shikin, kaishaNinki, kaishaFanMax, gameMax, kaishaDendou,
            kaishaZisyaMax, kaishaProjectMax, ... },
  kikaku: { mode, sigotoNow, sigotoMax, develop, stopTime,
            hard, zyanru, naiyo, cpu, media, keitai,
            housin, series, hiyou, startDay, project,
            para: [], newHardPara: [0,0,0,0],
            eventTime: [], zenkaiTime: [],
            upPara, upTime, upRizumu, upKaisu, upEnd,   // 方向性升级
            ... },
  syain: [{ enabled, zisya, kyuryo, jobType, jobLevel: [], para: [], ... }],
  zyanru: { enabled: [], level: [], ninkiNow: [], sigoto: [], hiyou: [],
            point: [], listNinki: [] },
  naiyo:  { ...同上... },
  hard:   { enabled: [], syukka: [], ninki: [], upNinki: [], develop: [],
            kaihatuhi: [], hiyouKeisu: [], sigoto: [], graph: [], ... },
  games:  [{ enabled, title, para: [], syukka, uriage, ninki, crossTen,
             hanbai, hard, zyanru, naiyo, ... }],
  hanbai: { slotGame: [], time: [], bonus: [], long: [], maxLong: [],
            ninkiLong: [], weekly: [], chart: [], event: [] },   // 8 槽
  myHard: { enabled, hanbai, ninki, ninkiLong, bonus, long,
            kingaku, maxSyukka, point },
  zyuchu: { enabled, anken, housyu, simekiri, para, ... },
  events: { mode: [], temp: [], temp2: [], call: [] },            // 32 / 200
  rng: seed
}
```

- 数组容量见 [save_format.md](save_format.md) §7（Zyanru 24 / Naiyo 96 / Hard 30 / Syain 96 / 槽位 8 / 游戏 32）。
- `kikaku.para` 长度为 7（0–6），见 §4.1。
- 复刻自带存档可直接 `JSON.stringify(state)`；要读原版存档见 §16。

## 3. 数据表

数据来自 `extracted/data/game_data.json`（23 张表、531 行、29 条字面量数组）：

```
game_data.json
├─ meta            // 构建信息/校验，加载时忽略
├─ tables          // Add* 表：AddZyanru, AddNaiyo, AddHard, AddItem, AddHousin,
│                  //   AddCPU/AddMedia/AddKeitai, AddGaichu, AddAnken, AddSyain,
│                  //   AddMaker, AddSenden, AddSdKouka, AddEdu, AddFuki,
│                  //   AddObjec, AddBodyFace, AddJobType, AddJobLevel,
│                  //   AddTaisyoCorp, AddTarget, AddBosyu
├─ literal_arrays  // cctor 初始常量（如 KoubaiMonth、TimeDayWidth 等来源）
└─ legacy_named_tables  // 早期命名的 3 张表（可忽略）
```

- 表行号即原版索引（`KikakuHard`/`KikakuZyanru`/`KikakuNaiyo` 等直接作下标）。
- 关键表：`AddHard`（HardKaihatuhi/HardHiyouKeisu/HardSigoto…）、`AddZyanru`、`AddNaiyo`、
  `AddHousin`（方針系数）、`AddItem`、`AddSenden`。
- `AddGaichu` 对应方向性升级的提示/参数相关表（见 §10）。
- 若某表缺失字段，回退到 `literal_arrays.json` 中的 cctor 数组。

## 4. 企画与开发状态机

### 4.1 `Para` 语义

| idx | 名称 | 作用 |
|---|---|---|
| 0 | おもしろさ | 评审/人气核心 |
| 1 | 独創性 | 评审/人气，与 Para0 联动修正 |
| 2 | グラフィック | 评审中权重 |
| 3 | サウンド | 评审中权重 |
| 4 | バグ | 残数；`>0` 不能完成，Mode 1 バグ取り |
| 5 | 期待度（推定）⚠ | 展示/事件修正，不进 GameNinki |
| 6 | 知名度 | 展示/事件修正，不进 GameNinki |

### 4.2 `KikakuMode` 分支

| mode | 含义 | 启动动作 | 完成条件 |
|---|---|---|---|
| 0 | ソフト开发中 | UI 付款后 `sigotoNow=1` | `sigotoNow>=max` 且 バグ==0（§9.1） |
| 1 | バグ取り | 完成事件时 `para[4]>0` | `para[4]==0` 后抛完成事件 |
| 2 | 発売待ち | 完成对话后置 2 | UI 発売确认 → `CommonCode(9)` |
| 5 | 受注开发中 | `sigotoMax=5000` | 逐项 `para[k] >= zyuchuPara[k]` |
| 7 | ハード前半（有償） | case 0xD，扣 `KikakuHiyou` | `newHardPara[0/2] <= para[0/2]` |
| 8 | ハード後半（無償） | case 0xE，不扣費 | `newHardPara[1/3] <= para[1/3]` |

- `mode` 的 setter 只见 0/5/7/8；1/2 为直接字段写入。
- 制作費不足：不切模式，`ModeForm=0xF`、`ModeCaption=0x34` 跳出（§5）。
- `KikakuSeries == -1` 表示自社企画；制作費只处理 `-1`。

### 4.3 主要入口

```
新規ソフト   : ModeForm 0x2D 付款 → Shikin -= cost → ModeForm 0x33 结算页
              确认(StatusY==8 && KeyFlag==7) → sigotoNow=1, mode=0
受注         : 接单 → mode=5, sigotoMax=5000, startDay=TimeDay, project=KaishaProjectMax
ハード有償   : 菜单 0x1d + 确认 → CommonCode(0xD) → Calcu(-hiyou,2) → mode=7
ハード無償   : 对话 NextAction 0x1e → CommonCode(0xE) → mode=8
発売         : mode==2 && KeyFlag==0x6B 显示项；StatusX==1 && KeyFlag==7 → CommonCode(9)
```

- 方向选择 UI 在 `ModeForm == 0x2B`，分 4 页（page1 方向确认 / page2 道具 / page3 结算 / page4 动画）。
- ⚠ `ModeForm` 各页编号语义只对已追踪分支确认，未逐一反编译全部页面。

## 5. 制作費 `KikakuHiyou`

适用：`ModeForm==0x2D && KikakuSeries==-1`。

```
cost  = HardKaihatuhi[kikaku.hard]
cost += trunc( ZyanruHiyou[kikaku.zyanru] * trunc(HardHiyouKeisu[kikaku.hard] / 100) )
cost += trunc( (NaiyoHiyou[kikaku.naiyo] + 5 * NaiyoNinkiNow[kikaku.naiyo])
               * trunc(HardHiyouKeisu[kikaku.hard] / 100) )
cost  = trunc( cost * (100 + HousinHiyou[kikaku.housin]) / 100 )
```

付款：

```
if (shikin < cost) { ModeForm = 0xF; ModeCaption = 0x34; return; }  // 不扣钱
kikaku.hiyou = cost;
shikin -= cost;                       // 0x1FA146
```

- 每项先截断再相加；`HardHiyouKeisu` 是百分比（如 100/120）。
- `NaiyoNinkiNow×5` 固定项，包含在“内容制作費”内后再乘平台系数。
- 取消（ModeForm 0x33 的 `KeyFlag==6`）：`shikin += kikaku.hiyou` 原额退回。
- 有償ハード：`CommonCode(0xD)` 里 `Calcu(-kikaku.hiyou, 2)` 扣款，`hiyou` 来源为社員配置累计 `SyainHiyou`（§9.2）。软件与硬件入口互斥，不重复扣。

## 6. `SigotoMax`

```
sigotoMax = (HardSigoto[kikaku.hard]
           + ZyanruSigoto[kikaku.zyanru]
           + NaiyoSigoto[kikaku.naiyo]) * 100

if (housin == 1) sigotoMax = trunc(sigotoMax * 75 / 100);
if (housin == 2) sigotoMax = trunc(sigotoMax * 115 / 100);
if (housin == 4) {
    // 不改 sigotoMax，改预留空闲职员
    for (n = 0; n < trunc(KaishaZisyaMax / 2); n++) {
        list = 满足 1<=i<KaishaZisyaMax 且 ZisyaSyain[i]>0 且 ZisyaYoyakuHonou[i]==0 的 i
        if (list.length == 0) break;
        ZisyaYoyakuHonou[ list[Rndm(0, list.length)] ] = 1;
    }
}
```

- 方針 0/3 无系数；4 不乘系数，只做“予約本業”标记。
- 受注案件不走此公式，固定 `sigotoMax = 5000`。

## 7. 开发 tick

```
if (kikaku.sigotoNow <= 0) return;
if (kikaku.develop  <= 0) return;        // 无人不推进

per = develop <= 2 ? 10 : develop <= 4 ? 15 : develop <= 6 ? 20 : 25;

if (kikaku.stopTime == 0)
    kikaku.sigotoNow += per;

pct = trunc(kikaku.sigotoNow * 100 / kikaku.sigotoMax);
```

里程碑（`stopTime` 兼作暂停计时器，触发后先置 1，累计到 30 再抛事件）：

| 条件 | 守卫 | 动作 |
|---|---|---|
| `pct >= 40` | `eventTime[2]==0` | `stopTime=1`；`stopTime>=30 → stopTime=0,eventTime[2]=1,AddEvent(0xC)` |
| `pct >= 80` | `eventTime[3]==0` | 同上，`eventTime[3]=1,AddEvent(0xD)` |
| `sigotoNow >= sigotoMax` | — | `sigotoNow=sigotoMax`；`stopTime=1`；`>=30 → 0,AddEvent(1)` |

- `develop` 由职员分配循环每登记一人 `+1`，硬件发售尾部清零。
- 里程碑后 `stopTime` 的 30 tick 停顿是演出等待；复刻可用对话/动画替代，但计时语义保留。

## 8. 开发随机事件

`KikakuZenkaiTime[4]`（前回イベント経過）每 tick 各自 +1：

```
zenkaiTime[0]++;  if (zenkaiTime[0] > dayWidth * 0x30) zenkaiTime[0] = dayWidth * 0x30;
zenkaiTime[1]++; zenkaiTime[2]++; zenkaiTime[3]++;

if (zenkaiTime[3] >= dayWidth * 7) {
    zenkaiTime[3] = -Rndm(0, 5);            // 0..-4
    if (trunc(sigotoNow*100/sigotoMax) < 20) skip;
    r = Rndm(0, 100);                       // 0..99
    rnd = Rndm(0, 2);                       // 0..1
    if (rnd == 0) SectionA(r); else SectionB(r);
}
```

- 槽 0：职员会议（`> dayWidth*8` 后每 tick 4%，处理完归 0；`housin==3` 额外 `Rndm(0,10)<=3`）。
- 槽 1：本業予約清除（`>=400` 全清；`<400` 仅清值==1；`HumanBallMode==2` 归 0）。
- 槽 2：只写不读，复刻可保留但不使用。

Section A（坏事件，`eventTime[7]` 已触发则跳过）：

| 条件 | 结果 |
|---|---|
| `r<=15 && mode<=2 && gameMax>=5` | `eventTime[7]=1`；`para[5]=max(0,para[5]-10)` |
| `r<=25 && gameMax>=10` | `eventTime[7]=2`；`para[0..3] *= trunc((70-Rndm(0,10))/100)` |

Section B（好事件，`eventTime[8]==0` 才触发）：

| 条件 | 结果 |
|---|---|
| `r<=15 && para[0]>80 && gameMax>=5 && HardDevelop[hard]>=3 && Rndm(0,100)<=90` | `eventTime[8]=1` |
| `r<=25 && gameMax>=8 && para[0]>50` | `eventTime[8]=2`；`para[5]=min(100,para[5]+20)`，`para[6]=min(100,para[6]+10)` |
| `r<=33 && para[0]>30 && mode<=0 && gameMax>=5` | `eventTime[8]=3`；`para[i]<30 ? +=10+Rndm(0,5) : *= trunc((115+Rndm(0,30))/100)` |

- 事件回写：`if (eventTime[7] > 0) AddEvent(7, eventTime[7], 0x1F)`；Section B 同理
  `if (eventTime[8] > 0) AddEvent(8, eventTime[8], 0x1F)`。
- 新游戏种子：`zenkaiTime[0]=dayWidth*2`，`[1..3]=0`。

### 8.1 实现状态（KairoGames）

- 已实现（`js/sim.js` `devEventTick`）：按企画保存 `zenkaiTime[4]`，每 tick 推进与 `[0]` 钳制、
  `[3]` 触发后先 `-Rndm(0,5)` 再判进度 ≥20%、抽签顺序与 Section A/B 全部分支/钳制；
  `devTick` 中先抽签后增长（对应 MainProcess 先于 sigoto 推进）。
- `HardDevelop[AddHard 行]`（cctor `int[30]`）在 `startProject` 时 +1（`0x23AB76`），
  供 B1 阈值使用；旧档由 `ensureHardDevelop` 补修。
- 事件回写以日志文本呈现（`AddEvent(7/8,…)` 的对白框未复刻）；`EventTime[7]/[8]`
  在発売时作用于人气倍率（`release.js`）。
- 槽 0（职员会议）与槽 1（本業予約清除，属 HumanBall 球処理）不在本事件系统内，仍待对应系统。
- `0x185B33` 的「Para[0..3]≥50 人数 → `AddEvent(0x19, Rndm(0,count), 0, 0)`」属剧情对白，
  无状态影响，未复刻。

## 9. 完成判定

### 9.1 自社（mode 0 / 1）

```
if (sigotoNow >= sigotoMax) {
    sigotoNow = sigotoMax;
    if (stopTime == 0) stopTime = 1;
    if (stopTime >= 30) { stopTime = 0; AddEvent(1,0,0); }
}
if (mode == 1) {
    if (para[4] > 0) return;          // 还有バグ
    AddEvent(1,0,0);                  // バグ清零 → 完成
}
```

`DoEvent(1)` 分支：`para[4]==0 && mode==0 → mode=1 → 完成对话 → mode=2`；
`para[4]>0 && mode==0 → 标题/続編对话 → mode=1`（バグ取り）。

### 9.2 受注（mode 5）

```
for (k = 0; k <= 3; k++)
    if (zyuchuPara[kikaku.zyuchu][k] > kikaku.para[k]) return;   // 未达标
AddEvent(1,0,0);
```

### 9.3 硬件（mode 7 / 8）

```
for (k = 0; k <= 3; k++)
    if (newHardPara[k] > para[k]) return;
AddEvent(1,0,0);
```

- mode 7 前半：`newHardPara[0]=newHardPara[2]=CPU+Media+Keitai 开发点`；
  mode 8 後半：`newHardPara[1]=newHardPara[3]=同上`。每阶段启动时 `para` 清零，另一阶段目标为 0 恒满足。
- mode 7 完成 → 对话“前半完成”→ `KaiwaNextAction=0x1e` → `CommonCode(0xE)` 进 mode 8。
- mode 8 完成 → 对话“ハード完成”→ `KaiwaNextAction=0x1b` → 命名/出荷。

## 10. 方向性升级（`KikakuUpPara`）

**结论**：`upPara` 就是 `para` 下标本身（0–3 对应 おもしろさ/独創性/グラフィック/サウンド，4=バグ），无映射表。

### 10.1 方向确认

`ModeForm==0x2B`，page1 `KeyFlag==7 && FormTime≠0 && FormUnload==1`：

```
formPageNow   = 4;
upPara        = chosenMode;          // 玩家所选方向 0..3
if (chosenSuccessOK == 0) upPara = 4;   // 判定失败 → バグ
upTime        = chosenPoint;         // 可用次数
upRizumu      = 4;                   // 每 4 tick 生成一根条
```

- 道具页入口（`ItemPoint[itemIndex] <= 3`）同样设置上述四项。
- 每次开发/方向开始时 `gaichuParaPlus[0..4]` 清零。

### 10.2 条生成与升级累积

```
// DoEvent page4：每 upRizumu tick 生成一根条
if (wait > 0) wait--;
else {
    upTime--;
    slot = 空闲条槽;
    gaichuUpPara[slot] = upPara;
    gaichuUpTime[slot] = 15;
    gaichuUpMode[slot] = 2;
    wait = upRizumu;
}

// _draw5：每渲染帧推进目标 para 的计数
t = gaichuParaTime[upPara];
if (t > 0) {
    t++;
    if (t == 4) gaichuParaPlus[upPara]++;
    if (t > 8)  t = 0;
    gaichuParaTime[upPara] = t;
}

// 条落地（page3/page4）
onBarLand(para):
    if (1 <= gaichuParaTime[para] && gaichuParaTime[para] <= 3)
        gaichuParaPlus[para]++;
    gaichuParaTime[para] = 1;
```

### 10.3 结算

在 page3 提交（`FormUnload==1`、`KeyFlag==7`）执行：

```
formUnload = 0; gaichuUpEnd = 0;

para[5] = min(100, para[5] + GaichuKitai[ SyainKyuryo[syainIndex] ]);
para[6] = min(100, para[6] + GaichuTimeido[ SyainKyuryo[syainIndex] ]);
modeForm = 0;

for (i = 0; i <= 4; i++)
    para[i] += gaichuParaPlus[i];      // 方向升级真正写入 Para

infoLock = 0;
```

- `para[5]/[6]` 的数组下标是 `SyainKyuryo[syainIndex]`。已解出：来访者行（`SyainSyurui != 0`）
  的 `SyainKyuryo` 值是 `AddGaichu.TPoint`（0..17，`AddSyain` 行 41..60），`GaichuKitai/GaichuTimeido`
  按该 TPoint 取值；普通员工行走不到这里（`SyainSyurui == 0` 时不进入加项分支）。
- ⚠ 入口置 `formPageNow=4`（动画页），而提交逻辑挂在 page3 键分支；两页之间的切换未逐条验证。
  复刻可合并为一个状态：**动画播完 → 提交**，不必复刻页号跳转。
- ⚠ `gaichuParaTime` 的 +1 时机（`_draw5` 每渲染帧 vs 逻辑 tick）原版依赖绘制帧；
  复刻建议改为逻辑 tick，保持“每 4 tick +1、8 tick 归零、落地再 +1”的节奏。

### 10.4 实现状态（KairoGames）

- 已实现：映射/失败→4、条生成（4 tick/根）、条寿命 16 tick（`UpTime=15` 后 `Y>0` 落地）、
  `ParaTime` 的“>0 才推进 / 4 加计 / 超过 8 归零”、落地奖励 `[1,3]`、结算 `Para[0..4] += Plus`。
- 以逻辑 tick 代替渲染帧；会话 `done` 后不再推进计数（等待确认），与原版表单停留语义一致。
- 已实现：`Para[5]/[6]` 的 `GaichuKitai/GaichuTimeido` 加项（`js/upgrade.js` `visitorBonus`）——
  仅 `SyainSyurui != 0` 的来访者生效，索引取该行 `SyainKyuryo` 即 `AddGaichu.TPoint`，
  两项各钳 100。`EventTime[7]/[8]` 来源已実装（§8 开发随机事件）；仅剩宣伝增长的来源待宣伝系统实装。
- 触发入口：原版为 `ModeForm==0x2B`（来访者/道具页），事件系统未实装前用开发面板的デモ按钮。

## 11. レビュー（`CommonCode(0xA)`）

発売处理内调用（唯一调用点 0x148846），4 位评审基于 `para[0..3]` 计分：

```
score_k = trunc( (a*para0 + b*para1 + c*para2 + d*para3) / 100 )
```

| k | a,b,c,d | 额外修正 |
|---|---|---|
| 0 | 300, 200, 100, 100 | `score = trunc(score * (90 + Rndm(21)) / 100)` |
| 1 | 200, 300, 100, 100 | `Rndm(10) <= 6` 时 `score = trunc(score * 112 / 100)` |
| 2 | 100, 100, 250, 250 | 无 |
| 3 | 200, 170, 160, d·para3 | 见下 |

评审 3：**两次独立的** `Rndm(0,10)`，先定 `d`，再定乘数：

```
score = trunc( (200*para0 + 170*para1 + 160*para2 + d*para3) / 100 )
d     = Rndm(10) > 1 ? 250 : 170;                              // 第 1 次独立掷骰（250:80% / 170:20%）
score = trunc( score * (Rndm(10) > 1 ? 90 : 130) / 100 );      // 第 2 次独立掷骰（×90:80% / ×130:20%）
```

- 两次掷骰互不影响：`d=250` 也可能配 `×130`，`d=170` 也可能配 `×90`。
- 注：旧版本曾误记为单次掷骰同时决定 `d` 与乘数；反汇编 `0x145E39`（d）与 `0x145EDB`（乘数）为两次独立 `Rndm` 调用，以反汇编为准。
- 对应实现：[KairoGames/js/release.js](file:///D:/Gemes/Game.Dev.Story/KairoGames/js/release.js) `reviewScore()` reviewer 分支。

每位评审固定修正：`if (gameMax == 2) score = trunc(score * 110 / 100)`。

分数 → 点数：

| score | point |
|---|---|
| ≤40 | 1 |
| ≤100 | `Rndm(2)+2`（2–3） |
| ≤250 | `Rndm(3)+3`（3–5） |
| ≤300 | `Rndm(3)+4`（4–6） |
| ≤400 | `Rndm(2)+5`（5–6） |
| ≤500 | `Rndm(2)+6`（6–7） |
| ≤650 | `Rndm(2)+7`（7–8） |
| ≤1100 | `Rndm(2)+8`（8–9） |
| ≤1300 | `9 + trunc(Rndm(4)/3)`（9–10） |
| >1300 | `Rndm(2)+9`（9–10） |

```
crossTen = point0 + point1 + point2 + point3;     // 0–40
game.crossTen = crossTen;
```

- 升序 `jle` 链，按上表第一个满足的区间取点。
- 调试位 `DebugNextDendo` 正常恒 0，复刻忽略（可直接去掉 9/9/9/9 作弊）。
- 实现状态：已实装于 [KairoGames/js/release.js](file:///D:/Gemes/Game.Dev.Story/KairoGames/js/release.js)
  （`reviewScore` / `scoreToPoint` / `review`），評審3 按上方双掷骰注记实现。

## 12. 発売初始人气 `GameNinki`

### 12.1 复制与基础累加

```
game.para[0..4] = kikaku.para[0..4];
slot = 空槽选择（见 12.6）;

game.ninki  = ZyanruNinkiNow[kikaku.zyanru]
            + NaiyoNinkiNow[kikaku.naiyo]
            + trunc( ZyanruLevel[kikaku.zyanru] * 30 / 50 )
            + trunc( NaiyoLevel [kikaku.naiyo ] * 30 / 50 )
            + KaishaNinki
            + statBonus0123(para);
```

`statBonus`（Para0/1 一档，Para2/3 另一档）：

| Para 值 | Para0/1 bonus | Para2/3 bonus |
|---|---|---|
| <100 | `P*45/100` | `P*25/100` |
| 100–199 | `45 + (P-100)/4` | `25 + (P-100)/10` |
| 200–499 | `70 + (P-200)/15` | `35 + (P-200)/30` |
| ≥500 | `90 + (P-500)/50` | `45 + (P-500)/100` |

### 12.2 阈值乘算

```
if (para0 > 50)  ninki = trunc(ninki * 120 / 100);
if (para0 > 100) ninki = trunc(ninki * 108 / 100);
if (para1 > 60 && para0 < trunc(para1 * 75 / 100))
                 ninki = trunc(ninki * 65 / 100);
```

### 12.3 组合修正 `KumiZyanruNaiyo`

```
row = ZyanruPoint[game.zyanru];
col = NaiyoPoint[game.naiyo];
combo = KumiZyanruNaiyo[row][col];     // 有符号字节 0..5
```

| combo | 追加 |
|---|---|
| 0 | 0 |
| 1 | +40 |
| 2 | +70 |
| 3 | `Rndm(0,4)<=2 ? -20 : 0`（3/4 概率 −20） |
| 4 | `Rndm(0,4)==0 ? -60 : -40` |
| 5 | `ebx = para1<30 ? 10 : 0`；`esi` 见下 |
| 5 的 esi | `P1<30`：`Rndm(0,3)==0 ? +25 : -10`；`30≤P1<80`：`Rndm(0,3)==0 ? +30 : -15`；`P1≥80`：`Rndm(0,3)==0 ? +35 : (Rndm(0,3)==0 ? +10 : -15)` |

```
ninki += ebx;  ninki += esi;
```

### 12.4 発売修正

```
if (eventTime[7] == 1) ninki = trunc(ninki * 50  / 100);
if (eventTime[8] == 1) ninki = trunc(ninki * 130 / 100);
if (eventTime[8] == 2) ninki = trunc(ninki * 118 / 100);
if (housin == 1) ninki = trunc(ninki * (Rndm(0,3)==0 ? 50 : 70) / 100);
```

### 12.5 レビュー后加成与 GameMax 修正

```
HardUpNinki[kikaku.hard]      = min(50, HardUpNinki[...]      + trunc(crossTen / 6));
ZyanruNinkiNow[kikaku.zyanru] = min(80, ZyanruNinkiNow[...]   + trunc(crossTen / 15));
NaiyoNinkiNow[kikaku.naiyo]   = min(80, NaiyoNinkiNow[...]    + trunc(crossTen / 15));

k = crossTen >= 36 ? 4 : crossTen >= 32 ? 3 : 2;
ninki += crossTen * k;

// GameMax = 发售处理前的累计作品数（首作为 0）
if (gameMax == 0) ninki = trunc(ninki * 70  / 100);
if (gameMax == 1) ninki = trunc(ninki * 90  / 100);
if (gameMax == 2) ninki = trunc(ninki * 110 / 100);
if (gameMax < 5)  ninki += gameMax * 5;
if (ninki < 300 && Rndm(0,4) == 0) ninki = trunc(ninki * 133 / 100);
```

### 12.6 槽位注册

```
// 预扫：999 → −1，但 MyHardHanbai 指定的自社硬件保留槽保持 999
for (i = 0; i < 8; i++)
  if (slotGame[i] == 999 && i != MyHardHanbai) slotGame[i] = -1;

slot = 第一个 slotGame[i] == -1 的 i;    // 满槽返回 −1（発売失败）

game.hanbai = slot;
hanbai.slotGame[slot] = gameIndex;
hanbai.time[slot] = 0;
hanbai.weekly[slot][0] = 0;
events.call[0] = 0;
gameMax += 1;                 // 发售收尾
```

### 12.7 实现状态

- 已实装于 [KairoGames/js/release.js](file:///D:/Gemes/Game.Dev.Story/KairoGames/js/release.js)：
  `init()`（从表映射 Zyanru/Naiyo 的 Ninki/Point，等级与组合表置 0）、`ninkiBeforeReview`、
  `applyAftermath`、`applyGameMax`、`slotOf`、`longFor`、`release`。
  寿命阶梯（§13.1）在発売时同点写入 `long/maxLong/bonus/ninkiLong`。
- 占位：`KaishaNinki` 初始值未确认，暂取 0（`js/state.js`）。
- 占位：`KumiZyanruNaiyo` 32×128 内容位于外部系统字符串，未提取；默认全 0，
  可用 `window.GAME_DATA.kumiZyanruNaiyo` 覆盖（`buildKumi()`）。

## 13. 销售结算

### 13.1 寿命阶梯（`crossTen` → `HanbaiLong`）

```
HanbaiLong = trunc(TimeWeekHanbai * K);     // TimeWeekHanbai=10
HanbaiBonus    = trunc(HanbaiLong * 7 / 10);
HanbaiNinkiLong = max(0, HanbaiLong - 30);
```

| crossTen | K | crossTen | K |
|---|---|---|---|
| ≤8 | 6 | ≤32 | 10 |
| ≤12 | 6.5 | ≤34 | 10.5 |
| ≤16 | 7 | ≤36 | 11 |
| ≤20 | 7.5 | ≤37 | 11.5 |
| ≤24 | 8 | ≤40 | 12 |
| ≤28 | 8.5 | >40 | 不可达 |
| ≤30 | 9 | | |

### 13.2 每 tick 销量（`GameEnabled[i]==2`，按 i 升序）

```
NL = max(1, HanbaiNinkiLong[slot]);
B  = HanbaiBonus[slot];

U0 = trunc(NL*NL / 10) * (2*B + NL) + 10;
U0 += trunc(game.ninki / 10);
U0  = trunc(U0 * game.ninki / 200);
U0  = trunc(U0 * (150 + trunc(HardSyukka[game.hard] / 10000)) / 100);
```

粉丝增长（每个在售游戏各触发一次）：

```
week = 1 + (trunc(day/4) - 12 * trunc(day/48));       // 1..12
if (week >= 7 && week <= 12) {
    f = GameDexHuman;
    gain = f <= 10000 ? trunc(f*100/10000)
         : f <= 50000 ? trunc((f-10000)*50/40000) + 100
         :              trunc((f-50000)*50/50000) + 150;
    KaishaFanMax += gain;
}
```

粉丝倍率：

| KaishaFanMax | R |
|---|---|
| <300 | `100 + f*20/300` |
| 300–999 | `120 + (f-300)*40/700` |
| 1000–1999 | `140 + (f-1000)*40/1000` |
| 2000–2999 | `180 + (f-2000)*50/1000` |
| 3000–4999 | `230 + (f-3000)*40/2000` |
| ≥5000 | `270 + (f-5000)*40/5000` |

```
U1 = trunc(U0 * R / 100);
if (HanbaiLong[slot] < 25) U1 = trunc(U1 / (25 - HanbaiLong[slot]));

season = trunc(day/4) - 12 * trunc(day/48);            // 0..11
U2 = trunc(U1 * KoubaiMonth[season] / 100);
U2 = max(1, U2);
```

记账与收入（单价看**平台**累计销量）：

| HardSyukka[game.hard] | 单价 |
|---|---|
| ≤5,000,000 | 700 |
| ≤8,500,000 | 500 |
| >8,500,000 | 300 |

```
game.syukka += U2;
SyukkaList[0..2] += U2;
HanbaiWeekly[slot][0] += U2;

money = trunc(game.syukka * price / 10000);   // 累计额（64 位）
Calcu(money - game.uriage);                   // 只入账本 tick 增量
game.uriage = money;
```

### 13.3 衰减与下架

```
if (HanbaiBonus > 0) HanbaiBonus--;
if (HanbaiNinkiLong > 0) {
    if (Rndm(0,42) != 0) HanbaiNinkiLong--;      // 41/42
    if (HanbaiNinkiLong < 10) HanbaiNinkiLong = 10;
}
if (HanbaiLong > 0) HanbaiLong--;
```

- `HanbaiLong` 到 0：提示“販売終了”，`HanbaiTime=0`，`GameEnabled=3`（累计 ≥1,000,000 解锁成就）。
- `GameEnabled==3` 冷却：`HanbaiTime++`，`>10` 后释放槽位（`slotGame=-1`、`game.hanbai=-1`、`GameEnabled=4`）。

### 13.4 里程碑

每次 `syukka += U2` 后检查 `syukka >= 阈值 && EventCall[k]==0`：置 1 并 `AddEvent(0x11, i, k)`。

| k | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|---|---|---|
| 阈值 | 10万 | 25万 | 50万 | 100万 | 200万 | 500万 | 1000万 | 2000万 |

畅销榜：`syukka > KaishaBestGameHonsu` 时更新最高销量与名称（`gameMax>1` 再更新分维度）。

### 13.5 宣伝（`AddSenden` / `AddSdKouka`）

- 表：`AddSenden` 12 行（`TPoint` 0..11、名称、`THiyou`、`TBonusUpPer`、`TKikakuTimeiUp`、
  `TKikakuTimeiMax`、`TEnabled` 即 `SendenOffice` 0/1/2）；`AddSdKouka` 12 行，按 `TIndex`
  对应宣伝项，含 `TPlus[5][2]` / `TMax[5][2]`。数组：`Senden*` 12 项，
  `HanbaiEvent int[8][16]`、`GameZinko` / `ZinkoHenka` 5×2。
- 列表（`ModeForm 0x10`，`0x223BE5`）：`SendenOffice[i] <= KaishaOffice` 才列出，
  故事务所 0/1/2 对应 5/9/12 项。
- 购买（页 7 入口 `0x2079D0`）：

```
if GameMax == 0      -> 拒绝（LT 0x11097ff0）
if Shikin < THiyou   -> 拒绝（ModeForm 0xF）
Calcu(-THiyou, TMode=4);                 // 仅扣一次
if SendenPoint[idx]==2 && EventCall[1]==0: EventCall[1]=1;   // ラジオ広告
if Para[6] < TKikakuTimeiMax: Para[6] += TKikakuTimeiUp;
if Para[6] > 100: Para[6] = 100;
if KikakuMode <= 1:
    delta = trunc((ZyanruNinkiNow[k.zyanru] + NaiyoNinkiNow[k.naiyo]) / 10);
    if Para[5] + delta < trunc(TKikakuTimeiMax/2):
        Para[5] += delta;
    if Para[5] > 100: Para[5] = 100;
for slot in 0..7:
    if HanbaiGame[slot] >= 0: AddHanbaiSendenNinki(slot, TBonusUpPer);
AddSdKouka(idx);
```

- `AddHanbaiSendenNinki`（`0x138210`）：

```
old = HanbaiEvent[slot][2];
HanbaiEvent[slot][2] = old + plus;
if HanbaiEvent[slot][2] >= 20: HanbaiEvent[slot][2] = 20;
HanbaiBonus[slot] = trunc(HanbaiBonus[slot] * (HanbaiEvent[slot][2] - old + 100) / 100);
```

  （同族 `0x138620` 用 `[3]`、上限 30，未发现调用者，未実装。）
- `AddSdKouka`（`0x208914`–`0x209F3A`）：对 5×2 格逐格：

```
plus = TPlus[a][b];
if plus <= 0: ZinkoHenka[a][b] = plus;  continue;
pct = trunc(GameZinko[a][b] * 100 / TMax[a][b]);
if pct < 70:   ZinkoHenka = plus < 5 ? plus + Rndm(0,2)
                                     : (plus-1) + Rndm(0, trunc(plus/5));
else if pct < 95:  ZinkoHenka = plus < 5 ? trunc(plus/2) + Rndm(0,2)
                                        : (trunc(plus/2)-1) + Rndm(0,3);
else if pct < 105: if Rndm(0,2)==0: ZinkoHenka = Rndm(0,plus);   // 否则保留旧值
else:              // >=105% 不写入
```

- 实表 `TMax >= 20`；`TKikakuTimeiMax <= 80`、`TKikakuTimeiUp <= 20`，故 `Para[6] > 100`
  钳制不可达，保留为忠实死分支。
- 实装：`js/senden.js`、状态补修 `ensureSendenState`、UI 侧栏「宣伝」。
  **未実装**：`ZinkoHenka` 的下游消费（原版日次人気変化事件将其累加进 `GameZinko`），
  因此实机 `GameZinko` 恒 0，`AddSdKouka` 实际恒走 <70% 分支；测试直接置 `GameZinko` 覆盖其余分支。
  `Para[5]/[6]` 不进入発売人气公式（§18）。

## 14. 自社硬件销售（`MyHardEnabled==2`）

`N=MyHardNinki`、`NL=MyHardNinkiLong`、`B=MyHardBonus`、`L=MyHardLong`，索引 `idx=HardPointIndex[MyHardPoint]`（`HardPointIndex` 为 `int[]`）：

```
NL = max(1, NL);
U  = trunc(N*NL / 10) * (2*B + NL) + 10;
U += N;
U  = trunc(U * N / 200);
U += 100;
if (L < 25) U = trunc(U / (25 - L));
U  = trunc(U * R_hard / 100);          // 另一张粉丝表
```

硬件粉丝倍率：

| f | R |
|---|---|
| <300 | `100 + f*20/300` |
| 300–999 | `120 + (f-300)*40/700` |
| 1000–1999 | `140 + (f-1000)*100/1000` |
| 2000–2999 | `200 + (f-2000)*150/1000` |
| 3000–4999 | `250 + (f-3000)*200/2000` |
| ≥5000 | `300 + (f-5000)*250/5000` |

上限帽（`cur=HardSyukka[idx]`）：

```
cap110 = trunc(MyHardMaxSyukka*110/100);
cap80  = trunc(MyHardMaxSyukka*80/100);
if      (cap110 < cur)  U = 0;                        // 超 110%：本式置 0，但末尾 max(1,U) 仍售 1 台/周
else if (MyHardMaxSyukka < cur) U = Rndm(0,30) + 2*(B + NL);   // 超 100%
else if (cap80 < cur)   U = trunc(U * 50 / 100);      // 80%..100% 砍半
```

```
U = trunc(U * KoubaiMonth[season] / 100);
U = max(1, U);
HardSyukka[idx] += U;
HanbaiWeekly[MyHardHanbai][0] += U;
money = trunc(HardSyukka[idx] * 120 / 10000);         // 单价固定 ¥120
Calcu(money - MyHardKingaku);
MyHardKingaku = money;
```

衰减：`Bonus>0` 时 −1；`NinkiLong>20` 时经 `Rndm(0,42)!=0` 才 −1，随后统一钳制
`NL<20 → NL=20`（下限 20）；`Long>10` 时每 tick −1。
`Long≤10` 时跳过递减（停在 10）并执行 `set_KikakuDevelop(0)`，随后进入硬件开发 tick 段。

### 14.1 生命周期（全二进制校验）

`set_MyHardEnabled` 在整个 `GameAssembly.dll` 中仅两处调用，`+0x700` 的直接写仅
setter 自身与存档读取；五个读取点只比较 `==1`、`==2`、`>=1`。**不存在 2→3 切换。**

| 值 | 含义 | 写入点 |
|---|---|---|
| 0 | 无自社硬件 | 初始值 / 读档 |
| 1 | 発売直後（销售参数已初始化） | SubKeyEvent `0x20366D` |
| 2 | 販売中 | MainProcess `0x171D5F` |

- 0→1（硬件开发完成，`0x20366D` 起）：`NinkiLong=100`、
  `Bonus=trunc(MyHardMaxSyukka/15000)`、`Ninki=trunc(MyHardMaxSyukka/15000)+200`、
  `Long=trunc(MyHardMaxSyukka/15000)+200`、`Kingaku=0`、`KaishaHardMax+=1`、
  `HardIndex=HardPointIndex[MyHardPoint]`、`HardEnabled[HardIndex]=2`。
- 1→2（MainProcess `0x171D5F`，扫描完 `GameEnabled` 全部槽位后）：直接置 2，
  并以 `HardName[HardIndex]` 播报発売；无其它门槛。
- 2：每周结算；`Long≤10` 后停在 10、`KikakuDevelop=0`，但状态仍为 2，
  销量按 `/(25-L)` 持续入账（`max(1,U)` 保证至少 1 台/周）。

## 15. 受注 / 硬件企画的差异

| 项 | 受注（mode 5） | 硬件前半（mode 7） | 硬件後半（mode 8） |
|---|---|---|---|
| 启动 | `sigotoMax=5000` | case 0xD + `Calcu(-hiyou,2)` | case 0xE，不扣費 |
| 目标 | `zyuchuPara[zyuchu][0..3]` | `newHardPara[0]=[2]=CPU+Media+Keitai` | `newHardPara[1]=[3]=同上` |
| `para` | 接单时清零（`0x22D4C3–0x22D5A1`，7 项全清） | 清零 | 清零 |
| 完成 | 逐项 `para>=目标` | 逐项 `newHardPara<=para` | 同左 |
| 后续 | 完成对话 → 发售 | 前半完成 → NextAction 0x1e | 完成 → 命名/出荷（NextAction 0x1b） |

- 硬件两阶段共用开发 tick 与 `SigotoNow/SigotoMax`（初始 `sigotoMax=100`）。
- 受注参数表 `ZyuchuPara` 为 `int[][]`，按 `kikaku.zyuchu` 行取。

## 16. 存档

### 16.1 复刻自带存档（建议）

直接 `JSON.stringify(state)` 存 `localStorage`/文件，无兼容负担。

### 16.2 读原版存档（可选）

容器：`XOR( [ CRC64(payload) 大端 8 字节 ] + payload )`。

- XOR 密钥：Steam 版为 SteamID64 的 8 字节小端重复；非 Steam 回退为
  `00 11 22 33 44 55 66 77 88 99 AA BB CC DD EE FF`。
- CRC-64：反相 LSB，多项式 `0x1DB710640`，初值/终值 `0xFFFFFFFF`，存大端。
- 原语：int/short/long 均大端（`HostToNetworkOrder`）；`WriteUTF` 为 UTF-8 + 2 字节大端长度。
- payload 字段顺序与容量见 [save_format.md](save_format.md) §6–7。
- ⚠ 本机暂无真实存档样本，CRC/XOR 尚未实测；做互通前先用一次游戏内存档对照。

## 17. 公式速查（全部 `trunc`）

| 公式 | 位置 |
|---|---|
| `cost = HardKaihatuhi + ZyanruHiyou*keisu/100 + (NaiyoHiyou+5*NaiyoNinki)*keisu/100`，再 `*(100+HousinHiyou)/100` | §5 |
| `sigotoMax = (Hard+Zyanru+Naiyo)*100`，×75/115%（housin 1/2） | §6 |
| `per = develop<=2?10:<=4?15:<=6?20:25` | §7 |
| `pct = sigotoNow*100/sigotoMax` | §7 |
| 方向升级：`paraPlus[upPara]`，4 tick +1、8 tick 回绕、落地再 +1 | §10 |
| `score = (a*P0+b*P1+c*P2+d*P3)/100` | §11 |
| `ninki` 基础+statBonus+组合+修正 | §12 |
| `HanbaiLong = TimeWeekHanbai*K`；`Bonus=Long*7/10`；`NinkiLong=max(0,Long-30)` | §13.1 |
| `U0=(NL*NL/10)*(2B+NL)+10 + ninki/10`，再 `*ninki/200`、`*(150+HardSyukka/10000)/100` | §13.2 |
| `U1=U0*R/100`，末期 `/(25-Long)`；`U2=U1*KoubaiMonth/100` | §13.2 |
| 宣伝：`HanbaiEvent[slot][2]+=BonusUpPer`（钳 20）、`HanbaiBonus*=1+(new-old)/100` | §13.5 |
| 硬件 `U=(N*NL/10)*(2B+NL)+10 +N`，×N/200，+100，末期除 | §14 |

## 18. 未验证与复刻取舍

- ⚠ `Para[5]` 名称/UI 槽位仍为推定；不进 GameNinki，可先按“期待度”展示。
  `Para[5]/[6]` 的来源（开发随机事件、宣伝）均已实装，但発売时只带 `Para[0..4]`。
- ⚠ 宣伝写入的 `ZinkoHenka` 尚无下游消费（日次人気変化事件 → `GameZinko`）；实机
  `GameZinko` 恒 0。其余宣伝规则已按二进制实装（§13.5）。
- ⚠ 有償ハード `KikakuHiyou` 与配置页工资是否同笔款项未定；复刻按“仅 `CommonCode(0xD)` 扣一次”。
- ⚠ `KikakuUpPara` 的 FormPageNow 3↔4 切换未逐条验证；按“动画结束即提交”实现。
- ⚠ `_draw5` 的升级计数依赖渲染帧；复刻改为逻辑 tick（§10.3）。
- ⚠ 直线榜分维度索引未展开，可先只做总分榜。`MyHardEnabled` 生命周期已全量验证
  （0/1/2，无 3；见 §14.1）。
- ⚠ 存档 CRC/XOR 未实测；互通前先做样本对照。
- 原版调试作弊（DebugNextDendo、调试倍率、直接写 999）一律不复刻。

## 19. 溯源索引

| 内容 | 详细文档 | 原始材料 |
|---|---|---|
| 开发循环、事件、完成 | development_loop §1–6 | `.tools/sk_full.txt`、`dv4.txt`、`case9_annot.txt` |
| 制作費、有償ハード | development_loop §2、§9.2 | `.tools/hiyou1.txt`、`.tools/disasm/sigoto_economy/` |
| 方向性升级 | development_loop §9.2 | `.tools/sk_full.txt`、`kc.txt`、`ke.txt`、`dr.txt`、`cm.txt` |
| レビュー、発売 | development_loop §7 | `.tools/casea_annot.txt`、`cc9b.txt` |
| 销量、硬件销售 | sales_formula 全文 | `.tools/extend_weekly.txt`、`.tools/disasm/review/` |
| 宣伝 | §13.5 | `.tools/sk4.txt`、`.tools/senden_block.txt`、`.tools/cctor_full.txt` |
| 存档 | save_format 全文 | `.tools/save_writes.txt`、`cctor_arrays.json` |

> 原始转储已归档到 `.tools/disasm/`（清单见 `_MANIFEST.md`）；活跃脚本与标注仍在 `.tools/` 根。
