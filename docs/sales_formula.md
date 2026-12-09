# ゲーム発展国++ 销量 / 收入公式（本地分析，仅供自用）

> 本文件由本地 Steam 正版构建的 IL2CPP 代码反汇编得出，仅用于本机/离线个人使用，不公开分发、不绕过 Steam DRM。
>
> 主要依据：`GameForm::MainProcess`（RVA 0x16BBD0）中的销量结算段 0x17F931–0x185A80；
> 以及 `GameForm..cctor`（RVA 0x1C6410）里的初始常量。
> 反汇编与标注脚本：`.tools/extend_weekly.py`（输出 `.tools/extend_weekly.txt`）。

## 0. 速览

设某个正在销售的游戏 i，槽位 `slot = GameHanbai[i]`：

```
U0 = (NL*NL/10) * (2*B + NL) + 10            // NL = max(1, HanbaiNinkiLong[slot])
U0 += GameNinki[i]/10
U0  = U0 * GameNinki[i] / 200
U0  = U0 * (150 + HardSyukka[GameHard[i]]/10000) / 100
U1  = U0 * FanRateGame(KaishaFanMax) / 100
if HanbaiLong[slot] < 25: U1 = U1 / (25 - HanbaiLong[slot])
U2  = U1 * KoubaiMonth[(TimeDay/4) % 12] / 100;  U2 = max(1, U2)
if MyConfig.DEBUG: U2 *= MyConfig+0x144
GameSyukka[i] += U2
money = GameSyukka[i] * GamePrice() / 10000     // 累计金额（64 位）
Calcu(money - GameUriage[i]); GameUriage[i] = money
```

自社硬件（`MyHardEnabled == 2`）同构，但使用 `MyHard*` 字段、另一张粉丝倍率表、单价 120。

---

## 1. 结算时机

`MainProcess` 进入销量段前有闸门（0x17F8B8–0x17F914）：

```
if (TimeHour % (TimeDayWidth / TimeWeekHanbai) != 0) skip;
```

- `GameForm..cctor` 初始值：`TimeDay = 12`、`TimeHour = 0`、`TimeDayWidth = 140`、`TimeWeekHanbai = 10`。
- 即 `TimeHour % 14 == 0` 时结算；一天（`TimeHour` 0..139）结算 10 次。
  时钟绘制 `_draw` 里同样按 `TimeDayWidth/10` 把一天分成 10 格（0x1D183A–0x1D1861）。
- 下文的「tick」指一次这样的结算。

`TimeDay` 的月/周语义（用于粉丝增长与季节系数）：`月 = TimeDay/48`，`周段 = TimeDay/4 − 12*(TimeDay/48)`，取值 0..11。

游戏状态 `GameEnabled[i]`：`2 = 销售中`、`3 = 已结束（冷却）`、`4 = 已移出列表`。
硬件 `MyHardEnabled`：`2 = 销售中`（其余状态本段不处理）。

---

## 2. 游戏销量（对每个 `GameEnabled[i] == 2` 的游戏，按 i 升序）

### 2.1 基础销量 U0（0x17FA20–0x17FE25）

```
NL = HanbaiNinkiLong[slot]; if (NL < 1) NL = 1;     // 仅公式内夹到 1
B  = HanbaiBonus[slot];                              // 不夹取，可为 0
U0 = (NL*NL/10) * (2*B + NL) + 10
U0 += GameNinki[i]/10
U0  = U0 * GameNinki[i] / 200
U0  = U0 * (150 + HardSyukka[GameHard[i]]/10000) / 100
```

- 全部为 C# int 运算（除法向零截断）。
- `HardSyukka[GameHard[i]]` 是该游戏所属平台的累计销量（不是本作销量）。

### 2.2 粉丝增长（全局；每个在售游戏各触发一次，0x17FE28–0x180227）

```
week = 1 + (TimeDay/4 - 12*(TimeDay/48));     // 1..12
if (7 <= week <= 12) {
    f = GameDexHuman (field 0x2BC);
    if      (f <= 10000) gain = f*100/10000;
    else if (f <= 50000) gain = (f-10000)*50/40000 + 100;
    else                 gain = (f-50000)*50/50000 + 150;
    KaishaFanMax += gain;
}
```

- 只有一个在售游戏时每月按一次；多个游戏同时在售时，每个游戏都会加一次。
- 增长源是 `GameDexHuman`（累计玩家基数），结果累加到 `KaishaFanMax`（公司粉丝数）。

### 2.3 粉丝倍率 R（0x180227–0x180442）

按 `f = KaishaFanMax`（含本 tick 刚加的增量）查表，`U1 = U0 * R / 100`：

| f 区间 | R |
|---|---|
| f < 300 | 100 + f*20/300 |
| 300 ≤ f < 1000 | 120 + (f-300)*40/700 |
| 1000 ≤ f < 2000 | 140 + (f-1000)*40/1000 |
| 2000 ≤ f < 3000 | 180 + (f-2000)*50/1000 |
| 3000 ≤ f < 5000 | 230 + (f-3000)*40/2000 |
| f ≥ 5000 | 270 + (f-5000)*40/5000 |

### 2.4 末期加速（0x180442–0x180666）

```
if (HanbaiLong[slot] < 25) U1 = U1 / (25 - HanbaiLong[slot]);
```

销售寿命小于 25 tick 时，销量逐步放大（越接近结束放大越多）。注意分母为 0 的情况被 `< 25` 排除（Long ≥ 1 时才会走到这里）。

### 2.5 季节系数（0x180666–0x18077A）

```
idx = TimeDay/4 - 12*(TimeDay/48);      // 0..11
U2  = U1 * KoubaiMonth[idx] / 100;
```

`KoubaiMonth`（field 0x268）是 12 个月度购买系数，数值来自 `game_data.json`。

### 2.6 最低值与调试倍率

```
U2 = max(1, U2);                        // 0x180780
if (MyConfig.DEBUG) U2 *= MyConfig+0x144;   // 0x180794–0x180865（getter 0x2530 / 0x25D0）
```

### 2.7 记账（0x180880–0x182E31）

```
GameSyukka[i] += U2;                    // 累计销量
SyukkaList[0] += U2; SyukkaList[1] += U2; SyukkaList[2] += U2;   // 0x182C00–0x182D34
HanbaiWeekly[slot][0] += U2;            // 0x182D45–0x182E2F
```

---

## 3. 价格与收入（0x182E31–0x1831DA）

### 3.1 单价

看的是**平台**累计销量 `HardSyukka[GameHard[i]]`：

| 平台累计销量 | 单价（日元） |
|---|---|
| ≤ 5,000,000（0x4C4B40） | 700（0x2BC） |
| 5,000,000 < x ≤ 8,500,000（0x81B320） | 500（0x1F4） |
| > 8,500,000 | 300（0x12C） |

（严格大于才降价；恰好 5,000,000 → 700，恰好 8,500,000 → 500。）

### 3.2 收入结算（64 位）

```
money = (long)GameSyukka[i] * price / 10000;   // 累计应得金额
Calcu(money - GameUriage[i]);                  // 只把本 tick 增量入账
GameUriage[i] = money;
```

- `GameSyukka` / `GameUriage` 都是**累计量**，所以每 tick 只增加增量，不会重复计账。
- 平台销量跨过阈值导致单价下调时，`money` 会变小，`Calcu` 收到的是负增量（会扣钱）。这是原版行为。

---

## 4. 衰减与下架（0x1831DA–0x1843D0）

### 4.1 每 tick 衰减

| 字段 | 规则 |
|---|---|
| `HanbaiBonus[slot]` | `> 0` 时 `--`（无条件） |
| `HanbaiNinkiLong[slot]` | `> 0` 时，若 `Rndm(42) != 0`（概率 41/42）则 `--`；之后若 `< 10` 则设为 10（下限 10） |
| `HanbaiLong[slot]` | `> 0` 时 `--` |

> `Rndm(n)`（0x1BAB20）返回 `[0, n-1]` 的整数，所以「`!= 0`」是 41/42 的概率。
> 人气寿命几乎每 tick 都掉 1，直到下限 10。

### 4.2 销售结束（`HanbaiLong[slot]` 降到 0 时，0x1839EC–0x183D79）

```
AddMessage(LT("<0>の販売終了").Replace(GameTitle[i]));
AddMessage(LT("売上は <0>本でした").Replace(UNI(GameSyukka[i])));
if (GameSyukka[i] >= 1000000) Trophy.Unlock(3, true);   // 0xF4240
HanbaiTime[slot] = 0;
GameEnabled[i] = 3;
```

### 4.3 冷却清理（对 `GameEnabled[i] == 3`，0x183D83–0x1843D0）

```
HanbaiTime[slot]++;
if (HanbaiTime[slot] > 10) {          // 0xA
    HanbaiTime[slot] = 0;
    if (InfoMode[InfoIndex] == 1 && HanbaiGame[InfoList[InfoIndex]] == i)
        InfoIndex = 0;                // setter 0x4090
    HanbaiGame[slot] = -1;
    GameHanbai[i] = -1;
    GameEnabled[i] = 4;
}
```

即结束后再撑 11 tick，之后彻底从在售列表移除并释放槽位。

---

## 5. 销量里程碑事件（0x18091A–0x1817xx）

每次 `GameSyukka[i] += U2` 后按顺序检查，条件 `GameSyukka[i] >= 阈值 && EventCall[k] == 0`：

```
EventCall[k] = 1;
AddEvent(0x11, i, k);     // (mode=0x11, gameIndex=i, eventCallIndex=k)
```

| k | 阈值 |
|---|---|
| 4 | 100,000（0x186A0） |
| 5 | 250,000（0x3D090） |
| 6 | 500,000（0x7A120） |
| 7 | 1,000,000（0xF4240） |
| 8 | 2,000,000（0x1E8480） |
| 9 | 5,000,000（0x4C4B40） |
| 10 | 10,000,000（0x989680） |
| 11 | 20,000,000（0x1312D00） |

---

## 6. 畅销榜更新（0x181900–0x182BA7）

```
if (KaishaBestGameHonsu < GameSyukka[i]) {
    KaishaBestName[?]   = GameTitle[i];          // setter 0x4100
    KaishaBestGameHonsu = GameSyukka[i];         // setter 0x40F0
    if (GameMax > 1) {
        // 按类型/内容维度更新 KaishaBestHonsu[] / KaishaBestProject[] / KaishaBestName[]
    }
}
```

（`GameMax` 为类型数量类字段，0x724；具体索引维度来自 GameZyanru / GameNaiyo。）

---

## 7. 自社硬件销售（`MyHardEnabled == 2`，0x1844CF–0x185A80）

索引 `idx = HardPointIndex`（field 0x87C）；`N = MyHardNinki(0x710)`、`NL = MyHardNinkiLong(0x708)`、`B = MyHardBonus(0x70C)`、`L = MyHardLong(0x714)`。

### 7.1 基础台数（0x18451E–0x18471C）

```
if (NL < 1) NL = 1;                         // 公式内夹取
U = (N*NL/10) * (2*B + NL) + 10
U += N
U  = U * N / 200
U += 100
if (L < 25) U = U / (25 - L);
```

### 7.2 粉丝倍率（0x184769–0x184C7E，另一张表）

`f = KaishaFanMax`，`U = U * R / 100`：

| f 区间 | R |
|---|---|
| f < 300 | 100 + f*20/300 |
| 300 ≤ f < 1000 | 120 + (f-300)*40/700 |
| 1000 ≤ f < 2000 | 140 + (f-1000)*100/1000 |
| 2000 ≤ f < 3000 | 200 + (f-2000)*150/1000 |
| 3000 ≤ f < 5000 | 250 + (f-3000)*200/2000 |
| f ≥ 5000 | 300 + (f-5000)*250/5000 |

### 7.3 上限帽（0x184CF7–0x1851A0）

设 `cur = HardSyukka[idx]`、`cap110 = MyHardMaxSyukka*110/100`、`cap80 = MyHardMaxSyukka*80/100`：

```
if (cap110 < cur) { U = 0; }                          // 超过预定销量的 110%：停卖
else if (MyHardMaxSyukka < cur)                        // 超过 100%：改为随机小量
    U = Rndm(30) + 2*(B + NL);
else if (cap80 < cur)                                  // 80%..100% 之间：砍半
    U = U * 50 / 100;
```

### 7.4 季节系数与最低值（0x1851EE–0x1852CE）

与游戏相同的 `idx = TimeDay/4 − 12*(TimeDay/48)`：

```
U = U * KoubaiMonth[idx] / 100;
U = max(1, U);
```

### 7.5 记账与收入（0x185303–0x185628）

```
HardSyukka[idx] += U;                       // 累计台数
HanbaiWeekly[MyHardHanbai][0] += U;         // MyHardHanbai(0x704) 为槽位
money = (long)HardSyukka[idx] * 120 / 10000;   // 单价固定 ¥120
Calcu(money - MyHardKingaku);               // MyHardKingaku = field 0x718
MyHardKingaku = money;
```

> 注意这里用的是 `MyHardKingaku`（0x718），**不是** `GameUriage` 类似命名的 `MyHardUriage`（不存在）。

### 7.6 衰减与结束（0x185638–0x18597E）

| 字段 | 规则 |
|---|---|
| `MyHardBonus` | `> 0` 时 `--`（无条件） |
| `MyHardNinkiLong` | `> 20` 时，若 `Rndm(42) != 0`（41/42）则 `--`；之后若 `< 20` 则设为 20（下限 20） |
| `MyHardLong` | `> 10` 时每 tick `--` |

`MyHardLong ≤ 10` 时进入结束处理（0x18594D 起）：

```
KikakuDevelop = 0;                       // field 0x5B8，setter 0x4240
if (KikakuSigotoNow (0x584) > 0 && KikakuEventTime[6] != 0)
    → 跳转 0x185D47（企划事件分支，本文件未展开）；
否则回到 MainProcess 尾部 0x1877CD。
```

> `MyHardEnabled` 状态切换（2 → 3）不在本段，位于 MainProcess 后续分支（0x185A80 之后），需另段确认。

---

## 8. 地址 / 字段速查

getter 形态：`mov eax,[ecx+disp]; ret`；setter：`mov [ecx+disp],eax; ret 4`。
静态对象：`call 0x3D80(TypeInfo)` 得 `[TypeInfo+0x5C]`。

| RVA | 字段 | disp | 备注 |
|---|---|---|---|
| 0x2820 | GameEnabled[] | 0x738 | 2 销售 / 3 结束 / 4 移除 |
| 0x2840 | GameHanbai[] | 0x748 | 游戏→槽位 |
| 0x2850 | GameHard[] | 0x754 | 游戏→平台 |
| 0x28B0 | GameNinki[] | 0x750 | |
| 0x2910 | GameSyukka[] | 0x73C | 累计销量 |
| 0x2920 | GameTitle[] | 0x734 | |
| 0x2940 | GameUriage[] | 0x744 | 累计金额 |
| 0x2970 | HanbaiBonus[] | 0x790 | |
| 0x2990 | （未知） | 0x7?? | 畅销榜分支使用 |
| 0x29A0 | HanbaiGame[] | 0x788 | 槽位→游戏 |
| 0x29B0 | HanbaiLong[] | 0x794 | |
| 0x29C0 | HanbaiNinkiLong[] | 0x79C | |
| 0x29D0 | HanbaiTime[] | 0x78C | |
| 0x29E0 | HanbaiWeekly[][] | 0x7A0 | [槽位][0] 累计 |
| 0x2AF0 | HardPointIndex | 0x87C | |
| 0x2B20 | HardSyukka[] | 0x894 | 平台累计台数 |
| 0x2F30 | InfoIndex | 0x348 | |
| 0x2F40 | InfoList[] | 0x350 | |
| 0x2F60 | InfoMode[] | 0x34C | |
| 0x3040 | KaishaBestGameHonsu | 0x4F8 | |
| 0x3050 | KaishaBestHonsu[] | 0x508 | |
| 0x3060 | KaishaBestName[] | 0x504 | |
| 0x3070 | KaishaBestProject[] | 0x50C | |
| 0x30A0 | KaishaFanMax | 0x4D8 | |
| 0x33B0 | KoubaiMonth[] | 0x268 | 12 个月度系数 |
| 0x34C0 | MyHardBonus | 0x70C | |
| 0x34D0 | MyHardEnabled | 0x700 | 2 = 销售中 |
| 0x34E0 | MyHardHanbai | 0x704 | 槽位 |
| 0x34F0 | MyHardKingaku | 0x718 | 累计金额 |
| 0x3500 | MyHardLong | 0x714 | |
| 0x3510 | MyHardMaxSyukka | 0x71C | 预定销量上限 |
| 0x3520 | MyHardNinkiLong | 0x708 | |
| 0x3530 | MyHardNinki | 0x710 | |
| 0x3540 | MyHardPoint | 0x720 | |
| 0x39C0 | SyukkaList[] | 0xA34 | 3 项累计 |
| 0x3B00 | TimeDay | 0x19C | 月 = /48，段 = /4%12 |
| 0x3B10 | TimeHour | 0x1A0 | 0..TimeDayWidth |
| 0x3AF0 | TimeDayWidth | 0x1A4 | cctor = 140 |
| 0x3B20 | TimeWeekHanbai | 0x1A8 | cctor = 10 |
| 0x27C0 | GameDexHuman | 0x2BC | 粉丝增长源 |
| 0x2890 | GameMax | 0x724 | 畅销榜分维度条件 |
| 0x2530 | MyConfig.DEBUG | +5(byte) | |
| 0x25D0 | MyConfig+0x144 | 0x144 | 调试销量倍率 |

setter：0x4090 InfoIndex(0x348)、0x40F0 KaishaBestGameHonsu、0x4100 KaishaBestName、0x4240 KikakuDevelop(0x5B8)、0x4480 MyHardBonus、0x44B0 MyHardKingaku、0x44C0 MyHardLong、0x44E0 MyHardNinkiLong。

辅助函数：0x2000 add、0x2030 imul、0x2060 sub（后压入 − 先压入）、0x2040 64 位 mul、0x2070 64 位 sub、0x1084F0 64 位 div、0x2010 64 位 add、0x2160 元素地址、0x21C0 取值、0x2340 空检查、0x2380 赋元素值（先压 value 再压 index）。

---

## 9. 未验证 / 保守结论

- `Calcu(long, int)` 内部如何计入现金流/会计科目未展开（本文件只确认传入「累计金额差」）。
- 畅销榜 `GameMax > 1` 分支的数组索引维度（GameZyanru / GameNaiyo）未逐条核对。
- `MyHardEnabled` 从 2 切到其它状态的代码在 0x185A80 之后，未展开。
- `TimeDay` 与 `TimeHour` 的日历含义（一天多少 tick、一个月多少天）只按公式字面描述，未做 UI 对照。
- 负数增量（降价导致）在 `Calcu` 内的表现（是否能扣成负现金）未验证。
- 所有除法均为 C# int 截断除法；Java/JS 复刻时需显式 `trunc` 而非 `floor`。
