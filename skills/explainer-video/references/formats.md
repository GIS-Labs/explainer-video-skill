# 品牌层和栏目模板（brands / formats）

账号按“栏目模板持续沉淀”的方式运营：每个新选题先看能不能套现有栏目，套不上就设计新版式；用户验收通过后沉淀成模板，复用时表现好的升为稳定版，表现差的下线。

在通用骨架（固定流程、设计规范、EVKit、风格包）上加两层：

| 层 | 目录 | 管什么 | 多久变一次 |
| --- | --- | --- | --- |
| 品牌层 | `brands/<账号>/` | 账号配色（风格包 + 颜色覆盖）、字体、背景装饰、封面版式、音色、片尾账号卡、文案语气 | 每期都不变 |
| 栏目层 | `formats/<栏目>/` | 适用选题、脚本结构（每场做什么）、场景数和时长、节奏、封面标题写法、平台文案写法、示例脚本 | 随栏目迭代升版本 |

两层都是可选的：`script.json` 不写 `brand` / `format` 时，流程、画面和自检和以前完全一样。

## 品牌层 `brands/<id>/`

| 文件 | 作用 |
| --- | --- |
| `brand.json` | `name`、`handle`、`positioning`；`style`（风格包名 + `accent` / `layout` 固定 + `theme` / `fonts` 覆盖，写法同 `script.json` 的对象形式 `style`）；`voice`；`music`（可选）；`outro`（片尾账号卡的文字） |
| `brand.css` | 可选，追加在风格包 CSS 后面（视频和封面都生效），格式同 `templates/styles/*.css`（`/* @section index|chrome|captions|cover */`）。只放装饰（背景、线条），不放文字，保持以 x = 540 对称或铺满 |
| `cover.html` | 可选，封面版式；`EV init --brand <id>` 用它代替默认模板建 `cover/index.html` |
| `brand.md` | 给人看的说明：配色含义、背景、封面版式、片头片尾、文案语气 |

合并规则（`scripts/formats.py`，`ev.py` 读 `script.json` 时自动做）：品牌的 `style` / `voice` / `music` 垫在底下，`script.json` 里自己写的值按键覆盖；`style.theme`、`style.fonts` 逐项合并；顶层 `theme` 仍然优先级最高。

现有品牌：

- `zhijing-xingzhe`「智境行者」：深蓝夜景科技风（`tech` + 电光蓝 / 光轨金 + 城市天际线背景），见 `brands/zhijing-xingzhe/brand.md`。

## 栏目 `formats/<id>/`

| 文件 | 作用 |
| --- | --- |
| `meta.json` | `label`（中文名）、`status`、`version`、`kind`、`fits`、`keywords`（匹配选题用）、`brand`（属于哪个账号）、`length`、`changelog`（每次改动一条：版本、日期、说明）、`videos`（用过这个栏目的视频：任务号、标题、日期、发布后数据） |
| `format.md` | 适用选题 / 不适用、脚本结构表（每场做什么、时长、推荐画面）、节奏、画面、封面标题写法、平台文案写法 |
| `example/script.json` | 一份示例脚本（带 `brand` / `format`） |
| 栏目专用组件 | 有需要时放 `formats/<id>/kit/`，场景里按需加载；没有就不建 |

`videos` 每条写法：`{ "issue": "GT-237", "title": "...", "date": "2027-01-05", "result": "accepted", "stats": { "views": 0, "likes": 0, "saves": 0 } }`，发布后的数据由用户提供时补上。

### 状态

| `status` | 含义 | 选题时 |
| --- | --- | --- |
| `draft` | 新设计的版式，还没验收 | 不参与自动匹配；任务里点名才用 |
| `candidate` | 用户验收通过过一次 | 参与匹配 |
| `stable` | 复用后数据不低于账号平均 | 参与匹配，优先 |
| `retired` | 复用后数据差，下线 | 不用；目录保留作记录 |

起号阶段栏目总数不超过 **5 个**（不含 retired）。`EV formats` 会打印在用数量，超过上限会标 ✗，这时先下线一个再建新的。

### 选栏目（脚本之前）

1. 任务里点名了栏目（`format: one-minute` 或“一分钟讲清”栏目）→ 直接用，不管状态。
2. 没点名 → `EV formats "<选题>"`：在 status 为 candidate / stable 的栏目里按 `keywords` 匹配，匹配到就按它的 `format.md` 写脚本、按它的封面和文案写法交付。
3. 匹配不到 → 设计新版式：建 `formats/<新名>/`（`meta.json` 的 status=draft、version 0.1.0，`format.md` 按上面结构写，这期脚本放进 `example/script.json`），出片时在交付评论里说明“新建栏目 `<新名>`（draft）”及它的结构。
4. 账号有品牌层就同时写 `"brand"`。建工程：`EV init <dir> --title "..." --brand <账号> --format <栏目>`。

### 升级和下线

每次状态变化都要：改 `meta.json`（status、version、changelog、videos）→ 升 skill 版本号（`.claude-plugin/plugin.json` 和 `marketplace.json`）→ 推到 main → 同步团队 skill。

| 时机 | 操作 | 栏目版本 |
| --- | --- | --- |
| 出片交付 | `videos` 加一条（result: delivered） | 结构有改动时升小版本 |
| 用户验收通过（draft） | status → candidate；把这期的结构、节奏、封面写法整理进 `format.md`，`example/script.json` 换成这期的最终版 | 升到 1.0.0 |
| candidate 再复用一次，数据不低于账号平均 | status → stable | 升小版本 |
| candidate 复用后数据低于账号平均 | status → retired，changelog 写原因 | 不变 |
| stable 连续两期数据低于平均 | 先在 `format.md` 调整、再观察一期；仍差就 retired | 升小版本 |

“账号平均”按用户给的数据算（同一平台、同期发布的作品平均播放 / 点赞 / 收藏），没有数据时不自动升降，交付评论里说明等数据。

## 和风格包的关系

- 风格包是“长相”（4 套通用），品牌层从中选一套并固定配色和版式，再叠一层账号自己的背景。
- 首帧即封面是品牌层通用规则，所有栏目都适用：开场场景第 0 帧 = 封面（标签 + 期数、大标题、完整主视觉，都在 y 240–1680），见 SKILL.md「首帧即封面」。栏目的「封面标题写法」写的就是这一帧。
- 栏目不改长相，只改内容结构；同一账号的不同栏目长相一样，靠封面章节标签（`「栏目名」· 第 N 期`）区分。
- 所有自检（居中 540 ± 12、字号 ≥ 28px、语速、突兀起音 / 收尾、音乐闪避、-14 LUFS、HyperFrames check、版面审核）和以前一样，品牌层和栏目都不放宽。
