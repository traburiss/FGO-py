# FGO-py 架构与排障笔记

> 由维护分支上的接手分析整理，代码基线 `v21.1.1`（`7b0cb32`）。

## 1. 总体结构

```
fgo.py（启动器：解析参数、切工作目录、加载配置、入口分发）
 ├─ fgoGui.py / fgoMainWindow.py（PySide6 桌面前端）
 ├─ fgoCli.py（cmd.Cmd 文本交互前端，默认入口）
 └─ fgoWebServer.py + fgoWebUI/（Flask 前端，端口 15000）
        │  三者都只做「前端 / 调度 / 展示」
        ▼
 fgoKernel.py（全部业务逻辑：Main / Battle / Turn / ClassicTurn / 各类脚本函数）
        │
        ├─ fgoDevice.py（设备外观：Device，输入输出可拆分，设备名魔术指令）
        │     └─ fgoAndroid.py（Android/Airtest 封装：adb、坐标映射、截图、点击）
        ├─ fgoDetect.py（识别层：模板匹配 + OCR，按服务器分成 CN/JP/NA/TW）
        │     ├─ fgoMetadata.py（从者数据/技能语义/任务矩阵/资源路径）
        │     ├─ fgoOcr.py（pponnxcr 包装）
        │     ├─ fgoFuse.py（连续识别失败保护）
        │     └─ fgoImage/（模板图，按地区分子目录）
        ├─ fgoReishift.py（从主界面进入指定关卡的各种路径）
        ├─ fgoSchedule.py（暂停/停止/变速/灵基保护等运行控制）
        ├─ fgoConfig.py + fgoConst.py（CONFIG 默认值、JSON 持久化）
        ├─ fgoLogging.py（控制台彩色日志 + fgoLog/Log_*.txt 全量 DEBUG 日志）
        ├─ fgoImageListener.py（助战/邮箱模板热加载，Windows 下用目录监控）
        ├─ fgoNotify.py（执行完成通知：Telegram Bot API + HTTP/SOCKS 代理，GUI/CLI 结束时调用）
        ├─ fgoStatus.py（运行状态快照：GUI runFunc / CLI do_continue 的 begin/end）
        ├─ fgoTelegramBot.py（Telegram getUpdates 长轮询，按 command 开关响应 /status 查询）
        ├─ fgoTeamupParser.py/IniParser、fgoGuiTeamup.py（Classic 战斗配置）
        └─ fgoFarming.py、fgoRunOnce.py（后台挂机入口、版本迁移）
```

几个关键约定：

- `fgo.py` 会把工作目录切到 `FGO-py/`，所以 `fgoImage/...`、`fgoLog/...` 都是相对该目录的路径；直接运行其它脚本时要先 `cd FGO-py`。
- 配置保存在工作目录的 `fgoConfig.json`，默认值在 `fgoConst.CONFIG`。`device` 字段就是上次连接用的设备名（可以是 `/mumu` 这类魔术指令）。
- 每次运行的完整日志在 `fgoLog/Log_年月日_时分秒.txt`，控制台只显示 INFO 及以上。排障先看这个文件。

### 线程模型

- 主线程：前端（GUI 事件循环 / CLI 输入 / Flask 请求）。
- `Guardian`（daemon）：检测到网络错误界面时自动按重连键。
- `Farming`（daemon）：仅在 `config.farming` 为真时由 `fgoFarming.farming()` 提供后台挂机；否则立即停止。
- 业务函数用 `fgoKernel.mutex` 串行化，避免多个入口同时操作设备。

## 2. 设备层

### fgoDevice.Device

- 把「输入（点击/滑动）」和「输出（截图/识别）」拆成 `I` / `O` 两个 `Android` 实例；设备名用 `a|b` 可以分别指定（例如 `win|`、`/gw` 等组合）。
- 设备名以 `/` 开头时交给 `convert()`，按 `_` 分段调用注册在 `helpers` 里的函数：
  - `/gw`：网关 IP:5555
  - `/bs4`、`/bs5_<实例名>`：BlueStacks（读注册表）
  - `/mumu`、`/mumu_<序号>`：本分支新增，自动发现本地 MuMu adb 端口
- `Device()` 的默认实例 `fgoDevice.device` 在连接时整体替换；`setup(self.O)` 把截图函数注入识别层。
- 注意：设备模块在 `import fgoDevice` 时就会创建一次默认设备，CLI 的 `connect` 命令、GUI 的连接对话框都是重新赋值这个全局对象。

### fgoAndroid.Android

- 继承 airtest 的 `Android`，强制 `cap_method=JAVACAP`，支持 `ADB_SERVER_SOCKET` 环境变量。
- 初始化时用 `dumpsys activity top` 找前台游戏包名（`com.aniplex...`），据此决定服务器地区（`PACKAGE_TO_REGION`）。
- `adjustOffset()`：根据实际渲染分辨率计算 16:9 缩放与黑边偏移，把 1280×720 逻辑坐标映射到真机坐标；`KEYMAP`（fgoConst）把 FGO-py 内部的按键字符映射到逻辑坐标。所有 `press(' ')`/`perform('MK', ...)` 都走这套映射。
- `touch / swipe / press / pinch` 带互斥锁，touch 默认使用 airtest 的 minitouch/maxtouch 代理；`screenshot()` 裁剪黑边后统一 resize 到 1280×720，识别层只处理这一种分辨率。
- adb 可执行文件选择：优先 PATH 里的 `adb`（覆盖 airtest 内置路径），否则用 airtest 自带（当前为 34.0.5，macOS 上是通用二进制）。启动时会在日志里打印实际使用的 adb。
- `enumDevices()`：列出 `adb devices` 中状态为 `device` 的序列号；本分支会再从 MuMu 自动发现结果里并入。

### 识别层 fgoDetect

- 模块加载时读入 `fgoImage/*.png`（含 `cn/ jp/ na/ tw/` 覆盖文件）为 `IMG*`；`classImg`（职阶图标）、`servantImg`（卡面/头像）、地图/任务/素材模板来自 `fgoMetadata`。
- OCR 使用 pponnxcr 的四个模型：`OCR.EN / ZHS / JA / ZHT`，首次 import 较慢。
- `XDetectBase`：所有识别 API，例如 `_compare`（模板是否出现）、`_find`（找位置）、`_select`（多选一）、`isTurnBegin`、`isSkillReady`、`isSkillNone`、`getCardColor`、`getFieldServant`（从者识别）、`getEnemyHp/Np` 等；每个 API 默认按 1280×720 坐标写死。
- `XDetectCN/JP/NA/TW`：按地区覆盖模板、OCR、部分区域阈值（如 `isSkillReady`、`isHouguReady`）。
- `Detect`：带 `fuse` 计数（连续识别失败会中断并保存最近 10 张截图到 `fgoLog/`）和前后延迟（`Detect(anteLatency, postLatency)`），识别结果缓存在 `XDetect.cache`。`setup(device)` 根据设备包名确定 `XDetect.region`。
- `fgoImage/` 里的模板都对应游戏截图，游戏 UI 更新后可能需要替换；`Detect.cache.save()` / GUI 的「检查截图」用于导出当前截图。

## 3. 战斗与挂机（fgoKernel）

- `Main`：从主界面开始循环，进本（`goto` → `reishift`）、选助战（`chooseFriend`，模板在 `fgoImage/friend/`，文件名里可以带技能信息）、编队/自动编成、开战；处理苹果、AP 不足、风暴罐等。`Operation` 是带关卡队列的 `Main`。
- `Battle`：等待回合开始，处理羁绊礼装提示、彩虹箱、战斗结算/失败，累计掉落。
- `Turn`（默认，现代模式）：每回合靠 `getStage/getStageTotal` 判断第几面/第几回合，按职阶+头像识别场上从者，查 `servantData` 里每个技能的语义（充能/无敌/回血等触发条件）决定是否施放；`selectCard()` 用 NP、指令卡颜色、克制、暴击率、封印等计算最优出牌顺序与目标。
- `ClassicTurn`（`classic` 命令 / GUI「Classic」）：技能/宝具/御主技能完全由用户配置（`fgoTeamup.ini` 或 GUI 编队对话框），默认全 0 就是「什么技能都不放」。配置格式见 CLI `teamup` 帮助和 README「陈年老肝」一节。
- 施放技能时通过 `KEYMAP` 按 `ASD/FGH/JKL` 对应三名从者的三个技能，然后根据画面判断：技能不可用（`isSkillNone`）、施放失败（`isSkillCastFailed`）、需要选目标（`getSkillTargetCount`+方向键/数字键），最后按 `\x08` 关闭面板或加速动画，等待回到指令卡阶段（`isTurnBegin`）。
- 迦勒底之门每日任务：`fgoMetadata.quest` 里除 `(0,0,0)`（打开宝物库之门 初级）外，还有 `(0,0,g,d)`（g=0..6 为种火 7 组、7..13 为修炼场 7 职阶、14 为宝物库；d=0..4 为初/中/上/超/极）。`DAILY_AVAILABILITY` 按 JST 星期（0=周一…6=周日）记录开放日；`locateDailyQuest()` 在每日任务页面用 OCR（`getQuestTitles()`，区域 600,90-1240,720）匹配标题，并把目标卡片所在行（0..2）返回给 `Main` 当作 `questIndex` 按下。当前列表顺序为种火→修炼场→宝物库，组内初级→极级（每屏 3 张卡，标题 y≈150/337/525，步长约 188px）。
- 运行控制集中在 `fgoSchedule.schedule`：暂停、停止、定时停止、战斗失败/羁绊礼装/特殊掉落停止、变速；`fuse` 防止识别连续失败死循环。

## 4. 前端对应关系

- CLI（`python fgo.py cli`）：`connect / main / classic / battle / teamup / farming / call ...`，命令定义在 `fgoCli.py` 的 `Cmd.do_*`。
- GUI：`fgoGui.py` 主窗口 + `fgoMainWindow.py` 的按钮槽，连接设备对话框用 `Device.enumDevices()` 填充下拉；编队对话框编辑 `ClassicTurn` 配置。
- Web：`fgoWebServer.py` 的 `/api/connect`、`/api/run/main`、`/api/run/classic` 等直接调用 `fgoKernel` / `fgoDevice`；静态页在 `fgoWebUI/index.html`。

## 5. 问题一：扫不到 MuMu 的 adb 设备（本次修改）

原因分析：

1. `enumDevices()` 只读 `adb devices` 的当前结果。MuMu 的 adb 端口并不会自动注册到普通 adb server，必须 `adb connect 127.0.0.1:端口`；原项目只有 BlueStacks 的 `/bs4`、`/bs5` 魔术指令。
2. 端口规律：MuMu 12 本体 16384，多开每实例 +32（0 号 16384、1 号 16416……）；MuMu 6 为 7555；macOS 的 MuMu 模拟器（Pro）是动态端口（例如 16928），需要在 MuMu 的「工具 → 打开 ADB」查看，且可能监听在本机网卡 IP 上而不是 127.0.0.1。
3. airtest 的 `ADB(serial)` 只有在序列号带 `:` 且未连接时才自动执行 `adb connect`；`/` 魔术指令此前没有 MuMu 选项，GUI 设备列表又是空的时候，用户只能手动查端口。

本次修改（`fgoAndroid.py` / `fgoDevice.py`）：

- **启动时不做任何 MuMu 扫描**：`Android.enumDevices()` 恢复为只读 `adb devices`；adb 服务异常时记录警告并返回空列表，不再让 GUI/CLI 启动或补全崩溃。
- 保留一个手动入口 `/mumu`（第一个实例）与 `/mumu_1`（第二个，序号从 0 开始），仅在用户明确输入时才执行一次探测：`lsof`（macOS/Linux）/ `tasklist`+`netstat`（Windows）按进程名找 MuMu 监听端口，`adb connect` 带 2 秒超时并缓存 30 秒。**探测 16384+32n / 7555 的 127.0.0.1 端口扫描已删除**，避免误连无关服务、残留 offline 设备、启动卡顿。
- 也可完全不用探测：用环境变量 `FGO_MUMU_ADB=16928` 或 `FGO_MUMU_ADB=127.0.0.1:16928,10.0.0.2:17000` 手动指定（优先于进程探测），或直接在设备框填写 `adb connect` 得到的 `IP:端口`。

验证方式：

- 启动 FGO-py 时不应有任何额外的设备扫描/连接动作，设备列表只来自 `adb devices`；
- 需要 MuMu 时先确保已 `adb connect`（或在 GUI 设备框输入 `/mumu`、或设 `FGO_MUMU_ADB`），再连接即可；
- 日志里有 `MuMu connect ...` 与 `Using Adb: ...` 行，仅出现在手动 `/mumu` 时。

## 6. 问题二：自动运行时不点技能（本次修改）

已知的代码问题：

1. **固定 0.7 秒判定太脆**：原 `castServantSkill` 在按下技能键后只等 700ms，用一张截图判断「不可用 / 施放失败 / 需要选目标」。模拟器卡顿、adb 截图慢时，目标选择界面还没出现就被当作「无目标技能」，随后按 `\x08`，技能就被取消或跳过。这是「经常不点技能」最可能的直接原因。
2. **等待回合开始没有超时**：`while not Detect().isTurnBegin(): pass` 在 UI 异常时会永久卡住。
3. **ClassicTurn 的冷却数组下标写错**：`castServantSkill` 失败分支写成 `self.countDown[pos][skill] = 1`，会破坏数组结构（应为 `self.countDown[0][pos][skill]`），后续 `dispatchSkill` 做冷却递减时会抛异常。
4. **从者识别失败无提示**：`getFieldServant()` 返回 0（新从者没数据/头像识别失败）时，`Turn` 直接跳过该从者的所有技能和宝具，日志里只能看到一堆 0，不容易判断。

本次修改（`fgoKernel.py`）：

- 新增 `waitSkillResult()` 状态机：按下技能键后每 0.3 秒截图轮询，直到「不可用 / 施放失败 / 目标选择 / 回到指令卡阶段」之一出现（最多 10 秒）；识别为动画播放中时按一次 `\x08` 加速。目标选择出现得晚也能正确选中目标。
- 新增 `waitTurnBegin(timeout=15)` 替换所有无超时的 `while not isTurnBegin()`，超时会记录警告而不是卡死。
- 修正 Classic 冷却数组下标；失败/超时路径会明确记录日志。
- `Turn` 识别从者后若有未知从者，记录 `Unrecognized servants: [...]` 警告；每个技能在 DEBUG 日志（`fgoLog/Log_*.txt`）里记录类型、冷却、是否可用，方便定位「为什么这回合没放技能」。

排查提示：

- 游戏内「战斗菜单 → 技能使用确认」开启时，点击技能会先弹出确认窗口。`waitSkillResult()` 用 `isSkillConfirm()`（中部暗色面板 + 右下亮色确认按钮）识别该窗口并点击确认按钮 (840,422)，再继续选目标/等待动画；识别不到时仍会当成技能不可用。建议直接关闭该选项，速度更快。
- 助战从者的职阶图标可能识别不到。`getFieldServantClassRank()` 返回 None 时，`getFieldServant()` 会退化成全从者头像匹配（日志会记录 `Class rank not recognized at position x, fallback portrait match: servant n`），例如助战太公望（No.331，Rider）。
- 冠位职阶（戴冠后显示的星形图标）此前只适配了 1-3/3-3/7-3/10-3/13-3/14-3。现已补齐 0-3(盾)、2-3(弓)、4-3(骑)、5-3(术)、6-3(杀)、8-3(裁定)、9-3(复仇)、11-3(月癌)、12-3(降临)，素材取自 fgo.wiki 的「冠位×.png」(94×94)，按与现有 3-3 模板一致的变换（缩放到 93×93 后裁 `[7:62,7:84]`）生成 77×55 透明模板。
- 若是 `classic`（GUI 的 Classic 按钮或 CLI 的 `classic` 命令），技能配置默认全 0 表示禁用全部技能，需要在编队/`teamup` 里配置（每项第一个数字是「第几面/第几回合」条件，0 表示不施放）。
- 若不是 classic：请提供一份出现问题的 `fgoLog/Log_*.txt`，重点看 `Unrecognized servants`、`Skill x y Disabled/Cast Failed/Timeout`、`Wait for turn begin timeout` 这几类行；以及出现问题时游戏画面截图（GUI「检查截图」或 `Detect.cache.save()`，日志目录里 `fuse` 触发时也会保存）。
- `servantData` 技能语义是启发式的（例如「充能技能只在有人 NP<100 时放」），触发条件不满足时跳过是设计行为；如果某从者经常不放某个其实该放的技能，多半是 `fgoMetadata.py` 里该从者的技能类型/目标配置需要调整。

## 7. 测试

```
cd FGO-py
../.venv/bin/python -m unittest tests.test_adb_discovery -v
```

覆盖 lsof/netstat 输出解析、候选端点探测、`discoverMuMu` 缓存、`enumDevices` 合并与容错。设备相关流程（真实 adb 连接、技能点击）需要在真机/模拟器上验证。
