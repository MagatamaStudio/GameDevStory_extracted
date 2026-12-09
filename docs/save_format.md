# ゲーム発展国++ 存档格式（本地分析，仅供自用）

> 本文件由本地 Steam 正版构建的 IL2CPP 代码反汇编得出，仅用于本机/离线个人使用，不公开分发、不绕过 Steam DRM。

## 1. 文件位置与命名

- 存档目录：`<游戏根目录>/saves/<SteamID64>/`
  - Steam 版 `Storage.GetFolder(4)` 被重写为 `Path.GetDirectoryName(Application.dataPath) + "/saves/" + SteamID64`。
- 文件名：`GetFileName(rsId, rcId)`
  - `rsId == 1`（资源模式）：`resourceFiles_[rcId]`，若不以 `.dat` 结尾则补 `.dat`。
  - 其他：`rsId.ToString()` + `rcId` 左补零到 3 位（例如 `0001`）。AppData 使用 `rsId = 0`，因此实际存档文件名为 3 位数字。
- 槽位映射（`AppData.SaveGame`）：
  - `rcId = AppData.currentSaveSlot_ (+0x64) + auto_arg + 1`
  - 手动槽 k → `rcId = k + 1`；自动存档 → 额外 `+1`。

## 2. 容器格式

```
文件 = XOR( [ CRC64(payload) 大端 8 字节 ] + payload )
```

- CRC 在**加密前**对原始 payload 计算，写在整个缓冲最前面。
- 加密对「CRC + payload」整段进行（重复密钥 XOR）。
- 读取路径（`RecordStore.ReadRecord`）：先 XOR 解码 → 用 `EncodeUtil.ByteAryToLong(bytes, endian=true)` 读取前 8 字节得到存储的 CRC → 复制 `bytes[8..]` 作为 payload → 重算 `CRC64.GetValue(payload)` → 不匹配则抛 `IllegalFileException`。

## 3. XOR 密钥

`Encrypter` 使用重复密钥异或：`src[i] ^= key[i % key.Length]`。

| 场景 | 密钥 |
|---|---|
| Steam 版（`USE_STEAM = 1`） | `BitConverter.GetBytes(SteamUser.GetSteamID())`，即 SteamID64 的 8 字节小端 |
| 非 Steam 回退 | 全局 16 字节：`00 11 22 33 44 55 66 77 88 99 AA BB CC DD EE FF` |

> Steam 判定依据：`MyConfig..cctor` 设 `USE_STEAM = 1`，且该字段不在 `Config.Create` 的 `SKIP_OVERRIDE_STATIC_FIELD_NAMES` 中，故运行期 `Config.USE_STEAM = 1`。两个 `RecordStore` 构造函数都会用 SteamID 覆盖 `encryptionKey_`。

## 4. CRC-64（Kairosoft 自定义变体）

表生成（反相 LSB 形式）：

```c
for (i = 0; i < 256; i++) {
    uint64_t crc = i;                       // 64 位
    for (int j = 0; j < 8; j++) {
        if ((crc & 1) == 0) crc ^= 0x00000001DB710640ULL;
        crc >>= 1;
    }
    table[i] = crc;
}
```

取值：

```c
uint64_t GetValue(const uint8_t* buf, int len) {
    uint64_t crc = 0xFFFFFFFFULL;
    for (int i = 0; i < len; i++)
        crc = (crc >> 8) ^ table[(buf[i] ^ (crc & 0xFF)) & 0xFF];
    return crc ^ 0xFFFFFFFFULL;
}
```

注意事项：
- 表生成里 `(crc & 1) == 0` 时异或多项式（注意是「无进位则异或」）。
- 初值与终值均为 32 位宽的 `0xFFFFFFFF`，按 64 位寄存器运算。
- 存储为大端 8 字节。

## 5. 数据原语（DataOutputStream）

| 方法 | 编码 |
|---|---|
| `WriteInt(v)` | 4 字节，`IPAddress.HostToNetworkOrder` → **大端** |
| `WriteShort(v)` | 2 字节，**大端** |
| `WriteLong(v)` | 8 字节，**大端** |
| `WriteByte(v)` | 1 字节原样 |
| `WriteUTF(s)` | `Encoding.UTF8.GetBytes(s)`，前置 2 字节**大端**长度；即标准 UTF-8，非 Java modified UTF-8 |

> `Config +0x3F`（`StreamUtil.WriteTranslate` 调试钩子）初始为 0，不参与数据。

## 6. Payload 完整字段顺序

下表按 `GameForm.SaveGameData` 的实际写入顺序排列（`seq` 为 `save_writes.txt` 序号）。`i` 循环边界为「×前标量」，未标则使用数组固定容量。

### 6.1 头部

| seq | 字段 | 类型 |
|---|---|---|
| 0 | SaveVersion | int |
| 1 | GameSpeed | int |
| 2 | TimeDay | int |
| 3 | TimeHour | int |
| 4 | ObjecMax | int |

### 6.2 物件（地图对象）

| seq | 字段 | 类型 | 说明 |
|---|---|---|---|
| 5 | ObjecEnabled | int[] | 每 i 必写 |
| 6-14 | ObjecX/Y/CX/CY/WX/WY/ZX/ZY/SY | int[] | **仅当 ObjecEnabled[i] != 0** |
| 15 | ObjecEnabled | int[] | 再写一次（启用块内） |
| 16-20 | ObjecVisible/UpDown/Syurui/Anime/Point | int[] | 同上，仅启用块内 |

> 规则：`for i in 0..ObjecMax-1: WriteInt(ObjecEnabled[i]); if (ObjecEnabled[i] == 0) continue; 写其余 15 项（含 Enabled 重复）。`

### 6.3 办公室 / 方向点

| seq | 字段 | 类型 |
|---|---|---|
| 21 | OfficeObjecMax | int |
| 22 | OfficeObjecList | int[]（循环 OfficeObjecMax） |
| 23 | HoukouPointMax | int |
| 24 | HoukouPoint | int[]（容量 8） |
| 25-29 | DeskSyain / DeskObjec / ChairMainObjec / ChairSubObjec / PCObjec | int[50]（循环 `.Length`） |

### 6.4 员工（循环 SyainMax）

| seq | 字段 | 类型 |
|---|---|---|
| 30-36 | GameDexHuman, GameDexSaiko, InfoIndex, BosyuMax, BosyuKetteiIndex, BosyuKetteiDay, SyainMax | int |
| 37-43 | SyainEnabled, SyainZisya, SyainKyuryo, SyainSuperMax, SyainJobType, SyainHuman, SyainMyDesk | int[] |
| 44 | SyainJobLevel | int[][] |
| 45 | SyainGoalHome | int[] |
| 46 | SyainPara | int[][] |
| 47 | SyainEduPara | int[][] |
| 48-49 | ZisyaSyain, ZisyaYoyakuHonou | int[] |
| 50-52 | VisitorHuman, VisitorMode, VisitorTime | int[] |

### 6.5 公司

| seq | 字段 | 类型 |
|---|---|---|
| 53 | GameKakoZinko | int |
| 54 | GameZinko | int[][] |
| 55 | KaishaName | string |
| 56-64 | KaishaZisyaMax, KaishaProjectMax, KaishaNinki, KaishaOffice, KaishaPC, KaishaDesk, KaishaChair, KaishaData, KaishaHardMax | int |
| 65 | KaishaUriage | long |
| 66 | KaishaHoukouData | int[8] |
| 67-68 | KaishaHatubai, KaishaDendou | int |
| 69 | KaishaBestGameName | string |
| 70 | KaishaBestGameHonsu | int |
| 71-74 | KaishaBestName / BestHonsu / BestProject / ParaBest | string[10] / int[10]×3 |

### 6.6 企划（Kikaku）

| seq | 字段 | 类型 |
|---|---|---|
| 75-91 | KikakuHiyou, KikakuHard, KikakuZyanru, KikakuNaiyo, KikakuCPU, KikakuMedia, KikakuKeitai, KikakuSigotoNow, KikakuSigotoMax, KikakuProject, KikakuStartDay, KikakuMode, KikakuSeries, KikakuZyuchu, KikakuNobitaZyuchu, KikakuHousin, KikakuStopTime | int |
| 92-95 | KikakuNewHardPara, KikakuEventTime, KikakuZenkaiTime, KikakuPara | int[] |
| 96-98 | KikakuDevSyain | int[][]（写三遍） |
| 99-100 | KikakuRenzokuZyanru, KikakuRenzokuNaiyo | int |
| 101 | KikakuItemTimeP | int[] |

### 6.7 委托 / 项目（Anken / Zyuchu）/ 我方硬件

| seq | 字段 | 类型 |
|---|---|---|
| 102-103 | AnkenMax, AnkenKaisu | int / int[] |
| 104-105 | ItemMax, ItemHave | int / int[] |
| 106-116 | ZyuchuMax, ZyuchuEnabled, ZyuchuAnken, ZyuchuHousyu, ZyuchuSimekiri, ZyuchuSimeNobi, ZyuchuNokoriDay, ZyuchuPara(int[][]), TaisyoZyusyoName(string[][]), TaisyoZyusyoYear(int[][]), TaisyoZyusyoMax | 见类型 |
| 117-124 | MyHardEnabled, MyHardHanbai, MyHardNinkiLong, MyHardBonus, MyHardNinki, MyHardLong, MyHardKingaku, MyHardMaxSyukka | int |

### 6.8 游戏（循环 GameMax）

| seq | 字段 | 类型 |
|---|---|---|
| 125 | GameMax | int |
| 126-145 | GameEnabled, GameTitle(string), GameSyukka, GameSeisaku, GameUriage, GameHanbai, GameCrossTen, GameNinki, GameHard, GameZyanru, GameNaiyo, GameHardName(string), GameHardGraph, GameDay, GameTopChart, GameSeriesTime, GameSeriesMoto(string), GameSeriesGame, GameSeriesEnd, GameProject | 逐项 |
| 146 | GamePara | int[][] |

### 6.9 贩卖（循环 8）

| seq | 字段 | 类型 |
|---|---|---|
| 147-152 | HanbaiGame, HanbaiTime, HanbaiBonus, HanbaiLong, HanbaiMaxLong, HanbaiNinkiLong | int[] |
| 153 | HanbaiWeekly | int[][] |
| 154 | HanbaiChart | int[][] |
| 155 | HanbaiEvent | int[][] |

### 6.10 类型/内容熟知度矩阵

| seq | 字段 | 类型 | 说明 |
|---|---|---|---|
| 156 | KumiKakoZyanruNaiyo | sbyte[][] | 嵌套 `WriteByte`，`ZyanruMax × NaiyoMax`（容量推断 24×96；两个 Max **不写入**） |

### 6.11 类型 / 内容 / 硬件

| seq | 字段 | 类型 | 容量 |
|---|---|---|---|
| 157-160 | ZyanruEnabled, ZyanruLevel, ZyanruHaveHoukou, ZyanruNinkiNow | int[] | 24 |
| 161-164 | NaiyoEnabled, NaiyoLevel, NaiyoHaveHoukou, NaiyoNinkiNow | int[] | 96 |
| 165 | ZyanruListNinki | int[] | — |
| 166 | NaiyoListNinki | int[] | — |
| 167-175 | HardEnabled, HardLicenseHave, HardSyukka, HardNinki, HardUpNinki, HardDevelop, HardDay, HardName(string), HardGraph | — | 30 |

### 6.12 人物（循环 HumanMax）

| seq | 字段 | 类型 |
|---|---|---|
| 176-177 | HumanMax, HumanKaburanai | int |
| 178-213 | HumanEnabled, Degree, Objec, Zisya, Syain, Syurui, Visitor, FukiTime, FukiIndex, Mode, Time, Stop, WalkLong, SitChair, Reaction, Wait, NowPoint, GoalPoint, Tairyoku, GoHome, MeetMode, RequestMax, MeetSyain, BallTime, BallMode, BallIndex, BallNumber, DevProcess, X, Y, PX, PY, FaceG, BodyG, Anime, State | 逐项 |
| 214-215 | HumanAverageX, HumanAverageY | int[][] |

### 6.13 帮助 / 新闻 / 事件

| seq | 字段 | 类型 | 说明 |
|---|---|---|---|
| 216 | HelpTalk | short[30] | WriteShort |
| 217 | NewsTalk | short[80] | WriteShort |
| 218 | EventCall | int[200] | **在 EventMax 之前**，循环 `.Length` |
| 219 | EventMax | int | |
| 220-222 | EventMode, EventTemp, EventTemp2 | int[32] | 同一循环 |
| 223 | Shikin | int | |
| 224 | SyusiList | int[][][] | 三层嵌套，外层 3 |
| 225 | SyukkaList | int[3] | |

### 6.14 访问者尾部（i = 0..1）

对每个访问者 `i`：

```
WriteUTF( SyainName[ HumanSyain[ VisitorHuman[i] ] ] )
WriteByte( SyainFaceG[ HumanSyain[ VisitorHuman[i] ] ] )
WriteByte( SyainBodyG[ HumanSyain[ VisitorHuman[i] ] ] )
```

## 7. 固定容量表（来自 GameForm..cctor）

| 字段 | 容量 / 维度 |
|---|---|
| ObjecX 等物件数组 | 128 |
| HoukouPoint | 8 |
| DeskSyain / DeskObjec / ChairMainObjec / ChairSubObjec / PCObjec | 50 |
| SyainName / SyainFaceG / SyainBodyG | 96 |
| Syain* | 96 |
| ZisyaSyain | 12 |
| KaishaHoukouData | 8 |
| KaishaBestName / Honsu / Project / ParaBest | 10 |
| AnkenName | 64 |
| ItemHave | 16 |
| ZyuchuAnken 等 | 32 |
| Game 各数组 | 32 |
| GamePara | 2 维 |
| Zyanru* | 24 |
| Naiyo* | 96 |
| Hard* | 30 |
| HumanMax 数组 | 20 |
| HumanX 等 | 20 |
| EventCall | 200 |
| EventMode / Temp / Temp2 | 32 |
| HelpTalk | 30 |
| NewsTalk | 80 |
| SyusiList | 外层 3 |
| SyukkaList | 3 |
| Hanbai* 1D | 8 |
| HanbaiWeekly / Chart / Event | 外层 2 |
| KumiKakoZyanruNaiyo | `sbyte[ZyanruMax][NaiyoMax]` ≈ 24×96 |

## 8. 尚未验证 / 待确认

- 本机当前没有真实的 `saves/<SteamID64>/` 文件，CRC 与 XOR 尚无对照样本；需首次进游戏存一次档后复验。
- `ZyanruMax` / `NaiyoMax` 的运行期取值（容量推断为 24 / 96）及部分二维数组的内层循环边界，需以实测存档长度/内容确认。
- `KikakuDevSyain` 连续写三遍的原因（可能是两重循环 + 外层）未完全确定，解析时按「读三次」处理即可。
