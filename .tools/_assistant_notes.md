我先看一下工作区里这个项目的实际结构和类型，再给方案。

=====

看了下目录，这是 **Unity 2019.4.33f1 + IL2CPP 的 Windows x86 构建**（苔纸厂 Steam 版《ゲーム発展国++》，即 Game Dev Story）：`GameAssembly.dll`、`steam_api.dll`、Steam DRM 都在（[KairoGames_Data/app.info](file:///D:/Gemes/Game.Dev.Story/KairoGames_Data/app.info) 里写着 Kairosoft）。

## 结论：不能"原封不动"

WebGL 不是把 exe 包一层就能跑的格式，它是 Unity 编辑器用 **WebGL 模块从工程源码重新编译**出来的另一套产物。现在这个目录里只有编译后的原生机器码，没有工程、没有 C# 源码，所以：

- `GameAssembly.dll` 是 x86 原生代码，没有任何"转 wasm"的通道；逆向（AssetRipper + Il2CppDumper/Cpp2IL）最多还原资源清单和类型结构，**业务逻辑无法还原成可编译的 C#**，工作量等于重写；
- `steam_api.dll` + Steam DRM 是 Win32 插件，WebGL 里不存在这个运行环境，去掉 DRM 本身也属于规避技术措施；
- 就算硬做出来，GitHub Pages 免费账户只能发布**公开仓库**——把这套商业游戏的资源公开分发是侵权。

## 可行的三条路

**A. 浏览器里玩（零改造，推荐）**
不移植，自建串流：家里 PC 跑 Sunshine，浏览器端用 Moonlight Web / Wolf，或者直接 Steam 远程畅玩到平板。网页里只是视频流，游戏原封不动。代价：需要家里机器开机。

**B. 拿到 Unity 工程源码后重编 WebGL（唯一"真网页版"的路）**
需要原作者工程的副本，然后：Unity 2019.4 + WebGL 模块 → 移除/打桩 `steam_api.dll` → 存档从本地文件改走 IndexedDB（PlayerPrefs 天然支持）→ 输入和分辨率适配 → Build 出 WebGL 包 → 推 `gh-pages`。目录里现在这些文件不够。

**C. Clean-room 重制（合法、可开源、可 Pages）**
玩法机制不受版权保护，美术/文本/数值受保护。用 TypeScript + PixiJS/Canvas 按原玩法重写（开罗这套是数据驱动的，适合拆表），自己画素材。能公开部署，但工作量是月级。

网上的"开罗游戏网页版"基本都是模拟器套壳或盗版资源站，不建议走那条路，我也不做。

---

你想选哪条？如果只是"人在外面用浏览器玩"，我建议 A，我可以直接给你一套 Sunshine + Moonlight Web 的配置清单；如果你要的是真正可部署的网页游戏，那就得按 C 来做，我可以先出玩法拆解和数据表结构。

=====

可以，只限你本地自用、不对外分发的话，解包资源和文本是可行的（这一步只是读 assets，不涉及动 Steam DRM）。数值能不能拿全要看它们是存在资源里还是硬编码在 IL2CPP 代码里，我先扫一遍这个包再告诉你结论。

=====

UnityPy 装好了（放在工作区 `.tools` 下，不污染系统环境）。现在开始扫描资源清单。

=====

扫描结果很关键：资源包里有 15 个 `TextAsset`，其中 `language_pack_template_en/ja` 是明文 CSV，其余 `game / office / system / language / com / xls` 都是加密或压缩过的数据块。我先看看它们到底是什么格式。

=====

贴图和明文 CSV 没问题。完整文本/数值在这些数据块里，我先确认它们用的是压缩还是加密，同时从 564 个 MonoScript 里挖出类名线索。

=====

找到关键了：这些块用的是 **16 字节循环 XOR**（key = `00 11 22 33 … FF`），解出来是开罗自有的归档格式，头部后面直接跟着 `img.inf`、`seb.inf` 这类文件名。我继续解密并拆归档。

=====

XOR 解密成功，解出来是开罗的归档包，里面能看到 PNG、CSV、`*.lproj` 本地化目录。现在把归档目录完整拆出来，统计素材/文本/数值文件分布。

=====

归档结构基本清楚了：`language` 里是 12 种语言的 CSV，`xls` 里是英/日文文本，美术全是 PNG。现在写抽取器验证偏移表，并把 `filelist`/`applist` 全文读出来找数值表的线索。

=====

继续接上一步。归档布局已经确认：名字表之后是偏移/大小表，再后面是 `[12 字节头][u32 长度][数据]…`。现在按这个格式批量解出内层文件（美术 + 文本），并验证。

=====

内层文件全部解出（美术 PNG 为主，语言 CSV 12 份，xls 文本 17 份）。现在做内容校验，并看看 `.seb`、类名清单里有没有数值表的线索。

=====

文本解出来了（12 种语言 CSV + 英/日文本），但 PNG 只有 12/367 有效——说明图片数据段的顺序和文件名顺序不一致，配对错了。我先验证偏移表的真实对应关系，再重新配对导出。

=====

图片的配对确实错位了。我直接看 `game`/`office` 数据段的原始布局（PNG 签名和长度字段附近的字节），把记录格式定下来。

=====

布局破解了：名字表后面是偏移表、大小表，再跟一张 **n 字节的标志表**（数据起点 = 表尾 + n），之后是 `[u32 长度][数据]` 记录；`img.inf` 和 `seb.inf` 在数据区里顺序对调。按这个重新导出并全量校验 PNG。

=====

367 张 PNG 现在全部通过签名校验（151+146+20+37+12+1）。文本也已按正确顺序导出。接下来盘点产物，并检查 `xls` 文本里有没有带数值的配置项、以及 `.seb` 和 `KairoLibrary.dll-resources.dat` 是什么。

=====

美术和文本已经完整解出。我先清理掉上一步配错对的临时导出目录，把正确版本放到 `extracted`，然后确认数值到底在资源里还是在代码里。

=====

数值的结论也清楚了：`xls` 里是配置表（办公室/奖励 145 行、任务、成就），但核心平衡数值不在资源包内。我把明文模板补进导出目录，然后给你完整结论。

=====

可以，而且已经把能直接从资源包拿到的部分全部解出来了。结论分三类：

## ✅ 美术：完整解出

`D:\Gemes\Game.Dev.Story\extracted\`（480 个文件，约 13MB）

- **367 张 PNG**：角色、办公室家具、楼层、UI，全部通过 PNG 签名校验
- **70 个 `.seb`**：精灵帧/切图元数据
- **10 个 `.inf`**：图片索引表（编号 ↔ 文件名）
- 目录分布：`game`（151 张）、`office`（146 张）、`com`（37 张）、`kairolib`（20 张）、`system`（12 张）

例：[office/chair_000.png](file:///D:/Gemes/Game.Dev.Story/extracted/office/chair_000.png)

## ✅ 文本：完整解出

- **12 种语言 CSV**（德/西/法/印地/意/韩/葡/俄/简中/繁中/泰/土），各约 2400 行：
  [language/GameDevStory_SC.csv](file:///D:/Gemes/Game.Dev.Story/extracted/language/GameDevStory_SC.csv)
- **英文 + 日文**在 `xls` 的 `.lproj` 里：
  [xls/English.lproj/text.txt](file:///D:/Gemes/Game.Dev.Story/extracted/xls/English.lproj/text.txt)（1716 行）
  [xls/Japanese.lproj/text.txt](file:///D:/Gemes/Game.Dev.Story/extracted/xls/Japanese.lproj/text.txt)
- 另含 bonus/mission/achievement/leaderboard/news/talk 等分类文本
- 明文翻译模板也单独放到了 `extracted/_plaintext/`

## ⚠️ 数值：一部分能拿，核心平衡不在资源里

已解出的配置表（带数值列）：
- [bonus.txt](file:///D:/Gemes/Game.Dev.Story/extracted/xls/English.lproj/bonus.txt)：146 行，办公室/奖励表（含价格、解锁等字段）
- [mission.txt](file:///D:/Gemes/Game.Dev.Story/extracted/xls/English.lproj/mission.txt)、achievement.txt、leaderboard.txt：任务/成就/排行配置

但**核心平衡数值**（员工工资、属性成长、硬件参数、类型组合收益等）不在任何资源包里——它们被编译进了 IL2CPP 原生代码（Unity 2019.4.33f1）。这部分不是"解包"能直接拿到的，需要 Cpp2IL/Il2CppDumper 把类和静态数组 dump 出来，或者靠实机数据反推。

## 技术备注

数据格式已完全破解：16 字节循环 XOR（`00 11 22 … FF`）+ 开罗自有归档格式，解包脚本都在 `.tools/`（UnityPy venv 也在里面）。仅供你本地自用，不要对外分发。

下一步如果你要做本地网页版，美术和文本已经齐了；**要不要我继续做 IL2CPP 的类/数组 dump，把核心数值也挖出来？** 这是重制能不能"原汁原味"的最后一块。

=====

开始挖数值。先确认 .NET/网络环境，同时检查 `KairoLibrary.dll-resources.dat` 里嵌的两个资源，再上 Il2CppDumper 导出完整类结构。

=====

GitHub 直连被挡了。先看本机有没有现成的逆向工具，同时试试 PyPI/镜像能不能拿到 Il2CppDumper 或 Cpp2IL。

=====

API 能读到，但下载要走镜像。我试几个常用 GitHub 代理。

=====

`gh-proxy.com` 可用。下载 Il2CppDumper 并解压。

=====

Dump 成功了（只是最后“按任意键”在重定向下报错）。看输出文件。

=====

Dump 出来了：2045 个类。`GameDataRecord` 这个类名很关键，我看看它所在命名空间和周边类。

=====

`KairoLibrary` 是开罗的通用框架，游戏本体在 `Assembly-CSharp`（TypeDefIndex ≥ 3742）。我把它下面的类全列出来找数据表。

=====

Assembly-CSharp 只有 155 个类，核心逻辑很可能在 KairoLibrary 的通用引擎里。我用脚本解析 dump.cs 的类/静态字段，先定位“静态数组/表”在哪个类。

=====

有戏：`Anim` 里已经有 `TZyanruPointMax`（类型点数上限）、`TNaiyoPointMax`（内容点数）这类罗马字日语变量。开罗内部变量用日语罗马字命名，我按这个规律搜核心表。

=====

找到核心数据类了：`Zyanru*`（类型）、`Naiyo*`（内容）、`Hard*`（硬件）、`HumanZisya`（员工）这些静态数组，还有 `AddZyanru/AddNaiyo/AddHard` 初始化方法。我看下类名和初始化入口。

=====

核心表在 `GameForm` 这个巨型类里（`ZyanruName`/`ZyanruHiyou`/`HardKaihatuhi`/`HumanZisya`…）。现在找初始化这些数组的方法及其 RVA。

=====

`GameForm` 里有 `AddZyanru/AddNaiyo/AddHard` 和初始化入口。下一步：扫描二进制里对这些函数的调用点，确认表是硬编码还是从文件加载。

=====

代码在 `il2cpp` 段里，重新扫。

=====

数据是代码里硬编码的：21 条类型、82 条内容、27 条硬件。现在反汇编这些调用点，看参数怎么压栈。

=====

调用约定确认了：IL2CPP 方法 = `this + 参数 + MethodInfo`，参数都是立即数，类型名通过前面一次字符串查表得到。现在批量解析 21/82/27 条调用的数值参数，并查一下那个取名字的函数。

=====

槽位是运行时初始化的，名字稍后再追。先把 21/82/27 条调用的参数完整解出来（栈上都是立即数，最后一个是隐藏 MethodInfo）。

=====

数值表拿到了：20 个类型、82 个内容、27 个硬件。现在解决名字：`LT()` 的入参是静态槽里的日文字符串，先看 stringliteral 里有没有日文，再追槽的初始化。

=====

槽位映射已经可用：`0x109AACC` 对应字面量 **"RPG"**，说明名字以英文字面量为键、由 `LT()` 本地化。现在提取每条初始化调用前的 `LT()` 参数槽位。

=====

名字全部解出来了（日文半角假名）。继续看完整列表。

=====

补解一条漏掉的硬件行（0x1b242b，因窗口从指令中间开始导致解码失败），然后合并成表。

=====

英文对照表就在 `English.lproj/text.txt` 里（`RPG→RPG`、`ｼﾐｭﾚｰｼｮﾝ→Simulation` 等）。把整段抽出来校对。

=====

名字和英文对照都齐了。现在把参数与名字合并成结构化数据文件。

=====

数据文件已生成。再核对一下 `AddHard` 各参数落入的字段，给表头一个更可靠的语义标注。

=====

名字已追溯并合并完成：槽位地址通过 `stringliteral.json` 反查，英文名从 `English.lproj/text.txt` 的对照段匹配。

**核心数值表（已落地）**

| 文件 | 条数 | 说明 |
|---|---|---|
| [AddZyanru.csv](file:///D:/Gemes/Game.Dev.Story/extracted/data/AddZyanru.csv) | 20 | 类型/题材 |
| [AddNaiyo.csv](file:///D:/Gemes/Game.Dev.Story/extracted/data/AddNaiyo.csv) | 81 | 内容 |
| [AddHard.csv](file:///D:/Gemes/Game.Dev.Story/extracted/data/AddHard.csv) | 26 | 硬件/主机 |
| [game_tables.json](file:///D:/Gemes/Game.Dev.Story/extracted/data/game_tables.json) | 127 | 三表合并，含日文/英文名 |

**字段即 `GameForm` 方法签名顺序**：
- 类型：`TPoint, TEnabled, THiyou(费用), TNinki(人气), TSigoto, TJobIndex, TJobLevel, THoukou0-2`
- 内容：`TPoint, TEnabled, THiyou, TNinki, TSigoto, TPara0-2, THoukou0-2`
- 硬件：`TPoint, TEnabled, TMaker, TGraph, TYear/Month, TEndYear/Month, TNinki, TSigoto, TSyukka, TLicenseNedan, TKaihatuhi, THiyouKeisu, TLSaiko, TLHatubai, TLShikin`

样例：RPG 费用 1300 / 人气 40；内容 Sports 费用 150 / 人气 10；Super IES 发售年 7 月 8 / 出货 4,000,000 / 授权费 50,000。

**可信度说明**
- 126/127 条由 `NewGamePara()` 的压栈序列直接解出；Super Famicom（TPoint=4）那条因窗口从指令中间起解失败，已换对齐偏移重解并手工补入，数值与相邻行规律一致。
- 名称是运行时槽位，已用 `stringliteral.json` 的地址表精确对上（如 `0x109AACC → "RPG"`），不是猜的。
- `TEnabled`、`THoukou`、`TPara` 目前只有原始值，代码里没有注释，语义需要再逆 `AddZyanru/AddNaiyo` 函数体才能确定。

下一步可以继续挖员工属性/工资、等级经验曲线等其余数值，或直接基于这份 JSON 搭本地网页数据层。

=====

继续挖。先盘点 `GameForm` 的全部数组字段和初始化函数，找出其余核心数值表。

=====

`NewGamePara` 里还有一大批表：员工(66)、职业(8)、职业等级(32)、培训(16)、商品(8)、广告(12)、委托(16)、外包(18)、招聘(6)、方针(5)、主机商(7)、媒体(5)……现在把这些 `Add*` 调用全部解出来。

=====

先确认几个高频底层辅助函数（0x20B0/0x21C0/0x2380）的用途，避免参数栈解析错位。

=====

架构清楚了：`push` 全部累积，`add esp` 按字节清理，`LT` 返回放在 eax/esi/edi。按这个模型批量解参数。

=====

主要表已对齐。现在确认 `AddJobLevel`/`AddJobType` 等写入的字段，给每张表正确命名。

=====

静态字段偏移与 `dump.cs` 对上了（`[class+0x5C]` 是静态字段块）。现在全局扫描 `InitializeArray` 和数组元素写入，定位其余字面量数组（等级曲线、人口表等）。

=====

`GameForm..cctor` 里有 25 个 `InitializeArray`，字面量数组都在那里。先看 Il2CppDumper 能否导出 metadata usage 表来定位这些数据。

=====

`<PrivateImplementationDetails>` 的数组字面量带有 “Metadata offset”，可直接从 `global-metadata.dat` 取原始字节。先验证一个 blob 并反汇编 `GameForm..cctor`。

=====

All static-array slots are mapped now; the JSON just needs the post-pass. I'll add jagged-array (vector) tracking so the five orphan rows get their parents, then re-save.

=====

The parents are now correct in the saved JSON. Now I'll locate the remaining 5 orphan rows by dumping the instructions around their `InitializeArray` calls.

=====

Confirmed: those five are `JTool.MakeArray<int[][][]>(int[] counts)` dimension specs — [8,4,4]→JobLevelPoint, [32,5,2]→FanHenkaPlus, [16,5,2]→SendenZinkoMax/Plus, [7,2,3]→SyusiList. Annotating and exporting.

=====

挖完了，全部落盘并交叉校验过。

**新增数据表（23 个 Add\* 方法，共 531 行）**
目录：[extracted/data/add_tables](file:///D:/Gemes/Game.Dev.Story/extracted/data/add_tables)
- 每个表一份 `AddXxx.csv`（UTF-8-SIG，Excel 直接开），外加合并版 [add_tables.json](file:///D:/Gemes/Game.Dev.Story/extracted/data/add_tables/add_tables.json)
- 列名按 dump.cs 里的真实参数名；字符串列带 `_ja`（原文）和 `_en`（English.lproj 映射）
- 覆盖：员工 66、职业 8、升级曲线 32、培训 16、道具 8、广告 12、委托 16、外包 18、招聘 6、方针 5、对手 CPU 4、媒体 5、手机平台 2、硬件厂商 7、对手公司 54、目标 17、布景 29、身体/脸 42、台词气泡 45、SD 效果 12、类型 20、内容 81、硬件 26
- 校验：`AddZyanru`(20)/`AddNaiyo`(81)/`AddHard`(26) 与此前导出的 127 行逐字段对比 **0 差异**，说明新管线（含 Super Famicom 那种跨行参数）没有错位

**字面量数组（29 条）**
文件：[literal_arrays.json](file:///D:/Gemes/Game.Dev.Story/extracted/data/literal_arrays.json) / [literal_arrays.csv](file:///D:/Gemes/Game.Dev.Story/extracted/data/literal_arrays.csv)
- `GameForm..cctor` 24 条：`sintbl`/`costbl`(各 240)、`KoubaiMonth`(12)、`DexHiyou`、`TaisyoSyokin`、`OfficeZisyaMax`、`ZyanruHoukouLevel`/`NaiyoHoukouLevel`、`COVER_POSTION` 2 行、PC/桌/椅贴图数据 9 行
- 5 条是真·维度参数：`JTool.MakeArray<int[][][]>` 的 counts —— JobLevelPoint 8×4×4、FanHenkaPlus 32×5×2、SendenZinkoMax/Plus 16×5×2、SyusiList 7×2×3
- `GameForm..ctor` 5 条：`imgHardware_list`(5)、`BodyFaceUke`(2×14)、`TEv`(25/34)

**唯一无法静态定值的**：`AddObjec` 有 8 行的 TX/TY 来自运行期 `DeskZahyou[KaishaOffice][1][0/1]`（当前办公室的桌子坐标），已标注为表达式而非当常量。

下一步可以合并成单一 `game_data.json`，或者继续挖存档结构/销量公式，你说了算。

=====

合并完成。现在解析存档写入序列——`SaveGameData` 用的是 Kairo 的 `DataOutputStream::WriteInt/WriteUTF/WriteLong/...`，字段顺序可直接还原。

=====

RecordStore 文件格式已基本还原。接下来确认写入路径与加密算法，同时开始定位销量公式。

=====

关键发现：存档确实用 AppData.Init 里生成的 16 字节 XOR 密钥加密。现在提取该密钥常量。

=====

现在扫描所有方法体里对 HanbaiWeekly/Chart/Event 静态数组的访问，定位销量计算函数。

=====

现在我来完整反汇编 HanbaiLong 计算块（0x149850–0x14A100），查看其控制流与判定阈值，并检查 DoEvent 中每周销量的处理路径。

=====

因为 DoEvent 只读取第 0 周的值，所以写出每周销量的位置一定在别处。我来列出 GameForm 的方法，找到每周结算逻辑。

=====

上一轮的扫描漏掉了 SIB 编码的内存访问，这解释了为什么写者缺失。现在我来正确扫描整个代码段。

=====

Config.Create runs 0x35BA00..0x35BE90. Let me find the Encrypter/CRC64/EncodeUtil RVAs, then re-dump everything needed.

=====

Config.Create confirmed: it reflects over the MyConfig type's fields, skips names in the skip-list (via 0x543c10), otherwise copies the static value onto the matching Config static field. Now I need the full skip-list contents. Let me extract every string literal referenced inside Config.cctor in order.

=====

Literal keys are RVAs; I compared against absolute VAs. Fixing the lookup.

=====

Skip list confirmed — **USE_STEAM is not in it**, so `Config.Create(typeof(MyConfig))` copies `MyConfig.USE_STEAM=1` into `Config.USE_STEAM`. Now the global Encrypter key literal. Let me locate that metadata handle.

=====

The key is built as 4 ints (InitializeArray) then byte-expanded little-endian. I need the raw 16 bytes at that FieldRVA/metadata offset. Let me locate `global-metadata.dat` and test both interpretations.

=====

The global key is a clean pattern: `00 11 22 33 44 55 66 77 88 99 AA BB CC DD EE FF`. Now I need to confirm which key actually XORs the save payload — the record-store per-SteamID key or this global one. Let me disassemble RecordStore write/read paths.

=====

Write path decoded: CRC64(payload) written big-endian in the first 8 bytes, payload after, then the **whole buffer** (CRC included) is XOR-encrypted with either the per-store key or the global key. Now let me verify the CRC64 algorithm, byte-order, XOR routine, filename rule, and the Steam key assignment.

=====

CRC64 details captured (init 0xFFFFFFFF, poly 0x1DB710640, final XOR 0xFFFFFFFF). Now the decisive check: decrypt a real save file with each candidate key and verify the CRC. Let me find the actual saves.

=====

No local saves yet. Let me read the remaining dumps (LongToByteAry, XOR, filename, ctor) to finish the spec, then look for any sample save under Steam userdata to validate.

=====

Now the key question: does the save path open the store with the Steam key or the global key? Let me read AppData.SaveGame plus the static Open/ReadRecord paths and finish the Steam ctor.

=====

OpenRecordStore → keyed ctor with null key, but the ctor then overwrites `encryptionKey_` with the SteamID bytes when `USE_STEAM=1`. So on Steam the save is XORed with the 8-byte SteamID. Let me confirm the read path mirrors it.

=====

Read path mirrors write exactly (decode with same key, verify CRC64 over payload). Now I need the primitive encoding used in the payload (DataOutputStream endianness and WriteUTF format). Let me inspect that class.

=====

Payload primitives confirmed: big-endian int/short/long, raw byte, UTF-8 string with 2-byte BE length. Now let me review the ordered field list to finalize the payload layout.

=====

The ordered write list is solid. Let me check the JSON for call-site/condition metadata to document the conditional blocks precisely.

=====

The duplicate `ObjecEnabled` and uneven call spacing suggest the loop structure needs direct confirmation. Let me read the object-block disassembly.

=====

Object loop confirmed exactly: `WriteInt(Enabled[i])` always, skip if 0, then X,Y,CX,CY,WX,WY,ZX,ZY,SY, Enabled again, Visible,UpDown,Syurui,Anime,Point. Let me confirm the three odd spots (byte at 0x1bcff3, two shorts, visitor tail).

=====

The two shorts are `HelpTalk[]` and `NewsTalk[]` (short arrays). Now the visitor tail.

=====

All save-structure pieces are confirmed. Let me check the extracted output layout, then write the save-format document.

=====

The structure uses a mix of `*Max` bounds and fixed array capacities. Let me extract the fixed capacities from GameForm's constructor (newarr sizes) so the spec is complete.

=====

GameForm's `.cctor` at 0x1C6410 allocates the static arrays. Let me build the field-offset map and automatically pair each `newarr(size)` with its field.

=====

Fixed capacities extracted for most arrays. Let me pull the remaining ones (HelpTalk/NewsTalk, KaishaBest*, Hanbai*, Para matrices) directly.

=====

The cctor allocates interleaved, so I need a precise associator (size push immediately precedes typeinfo push). Let me fix and rerun.

=====

HelpTalk is `short[30]` (the 0x1e push), NewsTalk `short[80]`. One last nuance — EventCall is written *before* EventMax, so let me confirm its loop bound.

=====

Let me verify the Zyanru/Naiyo matrix dimensions (they're written as a byte[][] using ZyanruMax×NaiyoMax, neither stored in the save).

=====

存档格式文档已写完。现在开始挖销量公式，先定位 `GameForm.DoEvent` 及相关的贩卖函数。

=====

销量公式不在独立方法里，应该内嵌在时间推进/事件处理中。我写个扫描器，找出所有引用 `HanbaiWeekly` 等字段偏移的函数。

=====

主逻辑在 `GameForm.CommonCode`（时间推进）里。我把它和 `DoEvent` 的销售段反汇编出来。

=====

核心销售逻辑找到了：`HanbaiLong` 由 `GameCrossTen` 与 `TimeWeekHanbai` 决定。继续补齐后续字段与销售主循环。

=====

CommonCode 尾部是评论/排行。周销量主体应在 `DoEvent` 的某事件分支里，重新反汇编该段。

=====

字段已映射：0x49C=GameZinko、0x4A4=ZinkoHenka、0xA00=EventNextShikin、0x9E0=EventSuzi2。先看已有的命中扫描结果。

=====

主销量块在 CommonCode 的 0x1490D5 附近。我先反汇编这一段。

=====

这段是发售时初始化销量状态。真正每周结算应在 DoEvent 的周循环里，我先定位 0x73C/0x4E0 的所有写入点。

=====

写入点可能缓存了数组引用，最可能是 0x146C34 处。反汇编那一段。

=====

这段是发售初始化（清空销量数组）。周销量循环在 DoEvent 0x151375 附近，我反汇编看看。

=====

第一周速报只是读取 HanbaiWeekly[g][0]，但找不到写入点，说明周结算可能在别的方法。我列出 GameForm 里与销量相关的方法。

=====

TimeWeekHanbai 在 CommonCode 0x149910 段被使用，那段才是周结算。反汇编完整看。

=====

这就是每周销量计算，按 CrossTen 和 TimeWeekHanbai 算 HanbaiLong。继续读后半段。

=====

这段是周销量主体：按 CrossTen 分档乘 TimeWeekHanbai 得到 HanbaiLong。分档跳转我需要精确核对，重新干净地反汇编分支入口。

=====

分档确认。继续读 0x149F00 之后的交叉宣传加成和写入位置。

=====

周销量数组实际按「销售槽位(0..4)」索引。现在看 DoEvent 第一周速报块的后半段，确认是否有写入。

=====

查 `_draw` 对 HanbaiWeekly 的使用方式，确认它是不是唯一的数据来源。

=====

让我检查字段扫描是否因反汇编中断而漏掉了后半段代码。

=====

扫描器在 0x2CCE7C 处因无法解码而中断，漏掉了后面的代码。用 skipdata 重扫。

=====

GameDay 在 CommonCode 0x14AF8E 处被使用，那里应是每周推进。反汇编看看。

=====

The earlier field scan stopped at 0x2CCE7C because it lacked skipdata, so high-address methods were invisible. I'll re-scan the full section for the sales-related fields with a complete hit list.

=====

DoEvent clearly touches the chart array heavily. Let me find DoEvent's boundaries and dump the whole method.

=====

DoEvent only reads the chart for the report text. Now I'll scan the per-game sales fields to locate the weekly update routine.

=====

The field-level scan shows almost no writes, which suggests some code regions may be mis-decoded by the linear sweep. Let me byte-scan the raw section for the 0x7A0 displacement to find any undecoded references.

=====

Several raw displacement hits were missed by the linear sweep. Let me disassemble around those addresses and identify their owning methods.

=====

The extra hits are mostly false positives from misaligned decode, but 0x1795B6 sits inside `GameForm::MainProcess` in a region where the linear sweep desynced. Let me map method boundaries and examine that region properly.

=====

MainProcess (0x16BBD0–0x1AC650) shows no raw 0x7A0 reference at all. Let me verify whether all executable code is inside the `il2cpp` section, and rescan every executable section.

=====

Let me find what sets EventMode (0x9E8) to 11, since that routine should be the weekly-sales producer.

=====

Let me verify the actual field declarations in dump.cs around these offsets, and check whether the sales rows might be aliased through another structure.

=====

AddEvent is at 0x137E10. Let me find its call sites and see which passes mode 11 (weekly sales report).

=====

Let me read AddEvent itself to learn its exact parameter layout and what it stores.

=====

The push order resolves: `this` is the first stack slot, so the mode-11 weekly report is queued at MainProcess 0x17F7CC. Let me examine the DoEvent block that touches GameSyukka/GameHanbai (0x153900+) — likely the weekly sales computation.

=====

Let me check the `.text` section hits for 0x7A0/0x7A4 — game logic might live there too.

=====

Found accessor thunks in `.text` (`mov eax,[ecx+0x7a0]; ret`). These are the missing accessors — likely with setter variants. Let me dump that stub table.

=====

These are native getter thunks for GameForm static fields — callers in il2cpp reference the thunk address, not the offset, which explains the missing writers. Let me map the whole thunk table and find all callers of the sales-array getters.

=====

Getter thunks for the arrays exist and callers use them. Let me find all call sites to the array/thunk getters.

=====

Now the real weekly sales code is visible in MainProcess. Let me dump the 0x182C00–0x185500 region where the sales math lives.

=====

Now let me read the weekly sales region in full, starting from the top.

=====

This is the weekly sales core. Let me identify the small helper functions (0x2000/0x2040/0x2060/0x2070/0x2340/0x39c0/0x3d80) to decode the arithmetic precisely.

=====

`SyukkaList` (0xA34) gets the totals. Now let me read the later section around 0x185200–0x185500, where HanbaiWeekly is called again.

=====

Let me map every getter/setter thunk to its field name and annotate the sales disassembly.

=====

Now I have field names for the thunks. Let me read the annotated core weekly-sales math (0x183000–0x184600).

=====

Now let me read the main continuation at 0x1843D0 where weekly unit counts are computed.

=====

All formulas are now verified against the disassembly (including two corrections to earlier notes: games also divide by `25 − HanbaiLong`, and popularity decays on 41/42 of ticks, not 1/42). Writing the deliverable doc.

=====

销量公式挖完，文档已写入 [sales_formula.md](file:///D:/Gemes/Game.Dev.Story/extracted/docs/sales_formula.md)。

核心结论（均已对照反汇编逐条核实）：

- **结算节奏**：`TimeHour % (TimeDayWidth/TimeWeekHanbai) == 0` 才结算；cctor 里 `TimeDayWidth=140`、`TimeWeekHanbai=10`，即每 14 个时间单位一次、一天 10 次（[sales_formula.md](file:///D:/Gemes/Game.Dev.Story/extracted/docs/sales_formula.md#L33)）。
- **游戏销量管线**：基础量 `(NL²/10)*(2B+NL)+10` → `+GameNinki/10` → `×GameNinki/200` → `×(150+平台累计/10000)/100` → 粉丝倍率（KaishaFanMax 六段表）→ `Long<25` 时除以 `25−Long` → 乘 `KoubaiMonth` 月度系数 → 最低 1 → 调试倍率 → 累加（[L62](file:///D:/Gemes/Game.Dev.Story/extracted/docs/sales_formula.md#L62)）。
- **两处旧笔记修正**：游戏和硬件都有「销售末期 `/ (25 − Long)` 加速」；人气寿命衰减是 `Rndm(42) != 0` 即 **41/42** 概率掉 1（不是 1/42），游戏下限 10、硬件下限 20。
- **收入**：`money = 累计销量 × 单价 / 10000`，只把 `money − GameUriage` 的差值 `Calcu` 入账；单价按平台累计销量 700/500/300 三档（[L175](file:///D:/Gemes/Game.Dev.Story/extracted/docs/sales_formula.md#L175)）。
- **硬件**：单价固定 120，另有 110%/100%/80% 三道上限帽（超 110% 停卖、超 100% 改随机小量、80%–100% 砍半）。
- 另含：里程碑阈值表（10 万…2000 万 → EventCall[4..11]）、畅销榜更新条件、下架冷却流程、全部 getter/setter RVA 速查。

三项任务（数据合并、存档结构、销量公式）至此全部完成。

=====

按你选的方向：继续逆向「研发核心链路」。先建任务，再从 `dump.cs` 里列出 GameForm 的开发/企划相关方法。

=====

关键突破：之前的 setter xref 扫描把 thunk 的 store 指令地址当成了入口（真实入口在 -6 字节处），所以误判“进度从不增长”。`set_KikakuSigotoNow` 入口 0x4310 有 10 个调用点，其中 MainProcess 0x1A657D 正是增量写入。修正注释脚本。

=====

Now I'll build a stronger annotator that resolves direct static-field accesses (the current dumps only label thunk calls), then regenerate the key method dumps.

=====

Recovered prior analysis from the transcript. Now I'll pin down the remaining pieces: where development progress is accumulated and where the release stats are initialized.

=====

The existing annotator misses the inline `[GameForm_typeinfo+0x5C]` access pattern used in DoEvent. I'll write a better one.

=====

I'll resume Task #4 by checking the current state of the docs and the annotation outputs I was working from.

=====

No `development_loop.md` yet; annotation outputs are all present. Let me pull the pieces I hadn't finished decoding: the AddEvent handler, the mode 7/8 tail, and the release/quality blocks.

=====

AddEvent is a 3-slot event queue writer (static `+0x9e8/+0x9ec/+0x9f0`), with two more queue writers at 0x137F30 (`+0x190/194/198`, counter `+0x18c`) and 0x138020 (`+0x464..+0x478`, counter `+0x460`). Let me identify those field names and find the review/quality logic.

=====

Field names confirmed: `EventMode/EventTemp/EventTemp2` (0x9E8/9EC/9F0) are the AddEvent queue; `Fuki*` is speech bubbles; `Gaichu*` is outsourcing. The dump also exposes `review_Frame_`/`reviewStep_`, so a review system exists. Let me find the review/quality methods.

=====

Let me decode the release branch in CommonCode (KikakuMode 7/8) and search for the review computation there.

=====

Let me re-read the core dev-tick increment block precisely so the documented formula is exact.

=====

The dev tick is now exact: `gain = per (10/15/20/25)`, pct gates at 40/80, plus a shared 30-tick `StopTime` delay before each event. Let me finish the mode 5/7/8 branches.

=====

Let me read the existing `sales_formula.md` to match style and avoid duplicating the release/sales material.

=====

Let me map `KikakuMode` state values from all writes, and inspect `NewGamePara` and the release/review block.

=====

DoEvent (0x14B930) is called right after the dev tick and consumes the `EventMode[]` queue. Let me decode its event dispatch table.

=====

Now let me check the KikakuMode dispatch in MainProcess to see how the record transitions to on-sale.

=====

I'm resuming the development-chain write-up. Let me re-read the template and the key annotated regions to write the document with precise formulas.

=====

Now let me re-read the key annotated regions: review (case 0xA), release (case 0x9), and the 企画 init cases.

=====

Review case confirmed. Now the release case, which begins right after.

=====

Now the remaining release logic up to the recursive review call.

=====

I have the release core. Let me locate the recursive review call and the tail of case 0x9.

=====

The recursive review call is `CommonCode(0xA)` via wrapper 0x143C90 at 0x148846. Let me read the release tail and re-read the 企画 init cases.

=====

Let me map all KikakuMode assignments and the sequel/0xB cases to pin down the state machine.

=====

Now let me re-read the DoEvent dispatch and completion handling precisely.

=====

Let me re-verify the mode-completion checks in the dev tick.