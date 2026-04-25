# 输液泵给药记录交叉核验系统

将输液泵实际推注波形数据与HIS给药记录在时间轴上双向对齐，检测「泵有记录但HIS没记账」「HIS记账但泵无记录」「剂量/速率不一致」等异常节点，输出科室对账台账，LLM辅助生成差异说明文草稿（供护士长和医保办核查，不做定罪式叙事）。

## 核心功能

- **时间轴双向对齐**：按患者ID匹配输液泵事件与HIS记录，以给药时间为基准做时间窗对齐（默认容差15分钟可配置）
- **四类差异检测**：
  - A类：泵有记录但HIS无记账
  - B类：HIS记账但泵无记录
  - C类：剂量不一致（超过阈值）
  - D类：时间差超过阈值
- **差异说明文草稿**：调用本地LLM（如Ollama）生成差异说明文草稿，供人工核查修改
- **可视化报告**：支持HTML报告、甘特图时间线、CLI输出

## 技术栈

- **Python**：核心引擎（数据模型、时间对齐、差异检测、报告生成）
- **TypeScript/Node.js**：CLI命令行工具
- **HTML/JS/CSS**：可视化页面

## 技术架构

```
┌─────────────────────────────────────────────────────────────────────┐
│                     输液泵给药记录交叉核验系统                          │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌──────────────┐    ┌──────────────┐                              │
│  │  泵数据 JSON  │    │  HIS数据 JSON │                              │
│  │ (输液泵事件)   │    │  (给药记录)    │                              │
│  └──────┬───────┘    └──────┬───────┘                              │
│         │                   │                                       │
│         ▼                   ▼                                       │
│  ┌─────────────────────────────────────┐                            │
│  │         数据适配器层 (Data Adapters)    │                            │
│  │  ┌─────────────┐ ┌─────────────┐   │                            │
│  │  │ PumpAdapter  │ │ HisAdapter   │   │                            │
│  │  │ (泵数据加载)  │ │ (HIS加载)     │   │                            │
│  │  └─────────────┘ └─────────────┘   │                            │
│  └──────────────────┬──────────────────┘                            │
│                     │                                               │
│                     ▼                                               │
│  ┌─────────────────────────────────────┐                            │
│  │         核心引擎层 (Engines)             │                            │
│  │  ┌─────────────────┐ ┌────────────┐  │                            │
│  │  │ TimeAlignment   │ │ DiffDetection│ │                            │
│  │  │ Engine          │ │ Rules        │  │                            │
│  │  │ (时间轴对齐)     │ │ (差异检测)    │  │                            │
│  │  └─────────────────┘ └────────────┘  │                            │
│  └──────────────────┬──────────────────┘                            │
│                     │                                               │
│                     ▼                                               │
│  ┌─────────────────────────────────────┐                            │
│  │         输出层 (Output)                  │                            │
│  │  ┌─────────────┐ ┌─────────────┐   │                            │
│  │  │HtmlReportGen │ │LLMPhrase    │   │                            │
│  │  │(HTML报告)    │ │Generator    │   │                            │
│  │  │             │ │(LLM措辞)     │   │                            │
│  │  └─────────────┘ └─────────────┘   │                            │
│  └──────────────────┬──────────────────┘                            │
│                     │                                               │
├─────────────────────┼───────────────────────────────────────────────┤
│                     ▼                                               │
│  ┌─────────────────────────────────────┐                            │
│  │         接口层 (Interfaces)             │                            │
│  │  ┌─────────────┐ ┌─────────────┐   │                            │
│  │  │ Python CLI   │ │ TypeScript  │   │                            │
│  │  │ (src/cli.py) │ │ CLI (cli/)  │   │                            │
│  │  └─────────────┘ └─────────────┘   │                            │
│  │  ┌─────────────┐ ┌─────────────┐   │                            │
│  │  │  HTML可视化  │ │  甘特图时间线 │   │                            │
│  │  │ (web/)      │ │ (web/timeline)│  │                            │
│  │  └─────────────┘ └─────────────┘   │                            │
│  └─────────────────────────────────────┘                            │
└─────────────────────────────────────────────────────────────────────┘
```

## 核心模块

```
infusion-pump-verifier/
├── src/                          # Python 核心引擎
│   ├── data_adapters/            # 数据适配器层
│   │   ├── pump_adapter.py       #   输液泵数据加载
│   │   ├── pump_schema.py        #   输液泵数据模型
│   │   ├── his_adapter.py        #   HIS数据加载
│   │   └── his_schema.py         #   HIS数据模型
│   ├── engines/                  # 核心引擎层
│   │   ├── time_alignment_engine.py  # 时间轴对齐
│   │   └── diff_detection_rules.py   # 差异检测规则
│   ├── output/                   # 输出层
│   │   ├── report_generator.py   #   HTML报告生成
│   │   └── llm_phrase_module.py  #   LLM措辞生成
│   ├── cli.py                    # Python CLI入口
│   └── utils/                    # 工具函数
├── cli/                          # TypeScript CLI
│   ├── src/
│   │   └── index.ts              #   TypeScript主程序
│   ├── package.json
│   └── tsconfig.json
├── web/                          # HTML可视化
│   ├── index.html                #   主页面
│   ├── styles.css                #   样式
│   ├── app.js                    #   交互逻辑
│   └── timeline.js               #   甘特图时间线
├── data/samples/                 # 示例数据
│   ├── pump_events.json          #   输液泵事件样本
│   └── his_records.json          #   HIS给药记录样本
└── requirements.txt              # Python依赖
```

## 本地安装

### Python 环境

```bash
# 克隆项目后，创建虚拟环境
cd infusion-pump-verifier
python -m venv .venv

# 激活虚拟环境
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

### Node.js 环境（CLI 工具）

```bash
cd infusion-pump-verifier/cli
npm install
```

## 快速开始

### 方式一：Python CLI（推荐）

```bash
# 进入项目目录
cd infusion-pump-verifier

# 创建虚拟环境（如尚未创建）
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 运行对账（文本输出）
python -m src.cli \
  --pump-data data/samples/pump_events.json \
  --his-data data/samples/his_records.json \
  --output-format text

# 运行对账（JSON输出）
python -m src.cli \
  --pump-data data/samples/pump_events.json \
  --his-data data/samples/his_records.json \
  --output-format json

# 生成HTML报告
python -m src.cli \
  --pump-data data/samples/pump_events.json \
  --his-data data/samples/his_records.json \
  --output-html output/report.html

# 自定义时间窗容差（分钟）
python -m src.cli \
  --pump-data data/samples/pump_events.json \
  --his-data data/samples/his_records.json \
  --time-window 30 \
  --output-format text
```

### 方式二：TypeScript CLI

```bash
cd infusion-pump-verifier/cli
npm install
npx ts-node src/index.ts \
  --pump-data ../data/samples/pump_events.json \
  --his-data ../data/samples/his_records.json \
  --format text
```

### CLI 输出示例

```
=== 输液泵给药记录交叉核验报告 ===
对账时间窗: 15分钟
总计: 泵记录 50 条, HIS记录 50 条

【差异汇总】
类型  | 数量
------|-----
A类   |   5    (泵有HIS无)
B类   |   4    (HIS有泵无)
C类   |   3    (剂量不一致)
D类   |   2    (时间差过大)

【严重级别分布】
critical | warning | info
---------|---------|------
    3    |    7    |   4

【差异详情】
--------------------------------------------------
[CRITICAL] A类 - 泵有记录但HIS无记账
患者: 张三 | 床号: ICU-03 | 泵ID: PUMP-001
药品: 盐酸多巴胺注射液 | 剂量: 50mg
泵开始时间: 2024-03-15 08:30:00 | 结束时间: 2024-03-15 14:30:00
说明: 输液泵有完整推注记录，对应时间段内HIS系统无给药记账

[WARNING] B类 - HIS记账但泵无记录
患者: 李四 | 床号: ICU-07 | 医嘱ID: ORD-20240315042
药品: 硫酸沙丁胺醇注射液 | 剂量: 5mg
HIS记账时间: 2024-03-15 10:00:00
说明: HIS系统已记账，但输液泵无对应推注记录

[INFO] C类 - 剂量不一致
患者: 王五 | 床号: ICU-05 | 泵ID: PUMP-003
泵记录剂量: 100ml | HIS记录剂量: 95ml | 差异: 5ml
说明: 输液泵实际输注量与HIS记账量存在差异

--------------------------------------------------
```

### HTML可视化

1. 直接在浏览器中打开 `web/index.html`
2. 点击「加载数据」按钮
3. 选择 `data/samples/pump_events.json` 和 `data/samples/his_records.json`
4. 查看差异台账表格（支持按类型、患者、床号筛选）
5. 切换到「甘特图」标签查看时间线可视化
6. 可导出CSV/JSON格式的筛选结果

**甘特图说明**：
- 蓝色条形：输液泵进行中的记录
- 橙色条形：输液泵暂停中的记录
- 绿色条形：HIS执行中的记录
- 红色竖线：差异检测点
- 悬停显示详细信息，点击跳转到对应记录

### LLM集成（可选）

LLM模块用于生成差异说明文草稿，供护士长和医保办人工核查参考。

**配置步骤**：

1. 安装 Ollama
   ```bash
   # macOS/Linux
   brew install ollama

   # Windows: 从 https://ollama.ai 下载

   # 拉取轻量模型（推荐）
   ollama pull llama3.2
   # 或使用中文模型
   ollama pull qwen2.5
   ```

2. 启动 Ollama 服务
   ```bash
   ollama serve
   ```

3. 运行带LLM说明文的对账
   ```bash
   python -m src.cli \
     --pump-data data/samples/pump_events.json \
     --his-data data/samples/his_records.json \
     --include-llm-descriptions \
     --output-html output/report_with_llm.html
   ```

4. 查看HTML报告中的「LLM说明文草稿」区块

**说明**：
- 当 Ollama 服务不可用时，系统自动回退到预设模板措辞
- LLM说明文仅供参考，需人工核实修改，不作为最终判定依据

## 差异类型说明

| 类型 | 说明 | 严重级别 |
|------|------|----------|
| A | 泵有记录但HIS无记账 | warning/critical |
| B | HIS记账但泵无记录 | warning/critical |
| C | 剂量不一致（超过阈值） | info/warning |
| D | 时间差超过阈值 | info/warning |

## CLI 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--pump-data` | 输液泵数据文件路径（JSON） | 必填 |
| `--his-data` | HIS给药记录文件路径（JSON） | 必填 |
| `--time-window` | 时间窗容差（分钟） | 15 |
| `--output-format` | 输出格式：`text`/`json` | text |
| `--output-html` | HTML报告输出路径 | - |
| `--include-llm-descriptions` | 生成LLM说明文草稿 | false |
| `--verbose` | 显示详细日志 | false |
| `--dose-threshold` | 剂量差异阈值（ml） | 10 |
| `--pump-id` | 仅分析指定泵ID | - |
| `--patient-id` | 仅分析指定患者ID | - |

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
