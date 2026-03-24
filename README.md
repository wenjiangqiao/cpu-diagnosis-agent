
## 📋 项目使用注意事项

基于你的使用经验，以下是确保项目正确运行的关键要点：

---

### 1️⃣ 操作系统要求

| 系统 | 支持情况 | 说明 |
|------|---------|------|
| **Linux 服务器** | ✅ 完全支持 | 项目原生支持的目标系统 |
| **WSL (Windows)** | ✅ 支持 | 推荐方案，在 WSL 中运行 |
| **Windows 本机** | ❌ 不支持 | 无法直接诊断本机（缺少 Linux 命令）|
| **Mac** | ⚠️ 需开 SSH | 需手动开启远程登录 |

> ⚠️ **重要**：这个工具通过 SSH 执行 `cat /proc/stat`、`ps aux`、`uptime` 等 **Linux 特有命令**，Windows 本机没有这些命令。

---

### 2️⃣ 环境准备 checklist

#### 2.1 安装依赖（必须在虚拟环境中）
```bash
# Windows PowerShell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# WSL / Linux
python3 -m venv venv
source venv/bin/activate
pip3 install -r requirements.txt
```

#### 2.2 WSL 用户特别注意
- 使用 `python3` 而不是 `python`
- 使用 `pip3` 而不是 `pip`

---

### 3️⃣ 目标服务器要求

**被诊断的服务器必须：**
- ✅ 是 Linux 系统（Ubuntu/CentOS/Debian 等）
- ✅ 已开启 SSH 服务（端口 22 默认可访问）
- ✅ 提供有效的登录凭据（密码或私钥）

**快速检查 SSH 是否可用：**
```bash
ssh 用户名@服务器IP
```

---

### 4️⃣ API 密钥配置（关键！）

**配置优先级（从高到低）：**
1. 硬编码 `DEFAULT_API_KEY`（推荐）
2. 配置文件 `config/config.yaml`
3. 环境变量 `AI_API_KEY`

**推荐做法** - 修改 `ai_diagnoser.py`：
```python
DEFAULT_API_KEY = "sk-your-actual-api-key-here"  # 填入真实密钥
DEFAULT_BASE_URL = "https://api.siliconflow.cn/v1"
DEFAULT_MODEL = "THUDM/GLM-4-9B-0414"
```

**验证是否生效：**
- 如果看到 **"模拟诊断报告"** → API 密钥未生效
- 如果看到 **"AI诊断报告"** + 详细分析 → 配置正确

---

### 5️⃣ 常用命令模板

#### 诊断本机 WSL
```bash
# 获取 WSL IP
hostname -I
# 输出：172.29.231.81

# 运行诊断
python3 main.py --host 172.29.231.81 --user $(whoami)
```

#### 诊断远程服务器
```bash
python3 main.py --host <服务器IP> --user root --password <密码>

# 或使用密钥
python3 main.py --host <服务器IP> --user root --key-file ~/.ssh/id_rsa
```

---

### 6️⃣ 常见问题速查

| 错误信息 | 原因 | 解决方案 |
|---------|------|---------|
| `ImportError: 使用SSHClient需要安装paramiko` | 依赖未安装 | 激活虚拟环境后 `pip install paramiko` |
| `Unable to connect to port 22` | SSH 服务未启动 | 在目标服务器安装并启动 SSH |
| `模拟诊断报告` | API 密钥未配置 | 检查 `ai_diagnoser.py` 中的 `DEFAULT_API_KEY` |
| `Command 'python' not found` | WSL 中无 python 链接 | 使用 `python3` 命令 |
| `Permission denied` | SSH 认证失败 | 检查用户名/密码/密钥是否正确 |

---

### 7️⃣ 安全提醒

⚠️ **不要将真实 API 密钥提交到 Git！**
- 修改 `.gitignore` 确保 `ai_diagnoser.py` 中的密钥不被提交
- 或在 `config/config.yaml` 中配置（已添加到 `.gitignore`）

⚠️ **SSH 密码输入**
- 密码不会显示在屏幕上（正常现象）
- 避免在命令行直接使用 `--password`（会被记录到历史）

---

### 8️⃣ 完整使用流程（参考）

```bash
# 1. 进入项目目录
cd cpu诊断agent

# 2. 激活虚拟环境（Windows）
.\venv\Scripts\Activate.ps1

# 3. 确认依赖已安装
pip list | grep -E "paramiko|openai|pyyaml"

# 4. 检查 API 密钥是否配置
cat ai_diagnoser.py | grep "DEFAULT_API_KEY"

# 5. 运行诊断
python main.py --host <目标IP> --user <用户名>

# 6. 查看报告
cat reports/cpu_diagnosis_*.md
```

---

### 9️⃣ 输出文件位置

诊断报告默认保存在 `reports/` 目录：
- `cpu_diagnosis_<主机名>_<时间>.md` - Markdown 报告
- `cpu_diagnosis_<主机名>_<时间>.json` - JSON 数据

---

有任何问题按照这个 checklist 逐项排查，基本都能解决！🚀



# 🔧 智能服务器CPU诊断Agent

基于AI的远程服务器CPU自动诊断工具，采用"主程序+Skills"架构，通过调用本地Skills获取服务器实时数据，然后由AI进行根因分析并给出修复建议。

## ✨ 功能特性

- 🤖 **AI智能诊断**: 集成大语言模型，自动分析根因并给出修复建议
- 📊 **全面数据采集**: CPU使用率、负载、进程、线程、系统日志等
- 🔌 **Skills架构**: 模块化设计，易于扩展新的诊断能力
- 📄 **多格式报告**: 支持Markdown、JSON、HTML格式报告
- 🔐 **安全连接**: 支持密码和密钥认证
- ⚡ **快速诊断**: 快速模式和完整模式可选

## 📁 项目结构

```
cpu诊断agent/
├── config/
│   └── config.yaml          # 配置文件
├── skills/
│   ├── __init__.py
│   ├── base_skill.py        # Skill基类
│   ├── ssh_client.py        # SSH连接Skill
│   ├── cpu_collector.py     # CPU数据采集Skill
│   ├── process_analyzer.py  # 进程分析Skill
│   ├── log_analyzer.py      # 日志分析Skill
│   └── system_info.py       # 系统信息Skill
├── utils/
│   ├── __init__.py
│   ├── config_loader.py     # 配置加载器
│   ├── logger.py            # 日志工具
│   └── report_generator.py  # 报告生成器
├── ai_diagnoser.py          # AI诊断模块
├── main.py                  # 主程序入口
├── requirements.txt         # 依赖列表
└── README.md               # 项目说明
```

## 🚀 快速开始

### 1. 安装依赖

```bash
# 克隆项目后进入目录
cd cpu诊断agent

# 创建虚拟环境 (推荐)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置AI服务

编辑 `config/config.yaml` 或使用环境变量：

```bash
export AI_API_KEY="your_api_key_here"
```

支持的AI服务：
- **Kimi (推荐)**: `https://api.moonshot.cn/v1`
- **OpenAI**: `https://api.openai.com/v1`
- **Azure OpenAI**: Azure专用端点
- **Ollama**: 本地模型 `http://localhost:11434/v1`

### 3. 运行诊断

```bash
# 基本使用
python main.py --host 192.168.1.100 --user root

# 使用密码
python main.py --host server.example.com --user admin --password secret

# 使用SSH密钥
python main.py --host server.example.com --user ubuntu --key-file ~/.ssh/id_rsa

# 快速模式
python main.py --host 192.168.1.100 --user root --quick

# 自定义采样
python main.py --host 192.168.1.100 --user root --samples 20 --interval 1
```

## 📖 使用示例

### 示例1: 基础诊断

```bash
$ python main.py --host 192.168.1.100 --user root

输入 root@192.168.1.100 的密码: ********

================================================================================
                         AI诊断报告
================================================================================

主机: web-server-01
时间: 2026-03-24 10:30:45

--------------------------------------------------------------------------------
## 1. 问题总结
服务器CPU使用率持续在85%以上，负载平均值达到6.5，存在明显的性能问题...

## 2. 根因分析
1. **MySQL进程CPU占用过高** (概率: 高)
   - 进程PID: 1523, CPU: 65.2%
   - 判断依据: 数据库查询负载过高
   
2. **定时任务集中执行** (概率: 中)
   - 多个cron任务在整点触发
   - 判断依据: 日志中显示定时任务日志

## 3. 修复建议
- 立即缓解: 重启MySQL服务或优化慢查询
- 长期优化: 调整定时任务时间分布
...
--------------------------------------------------------------------------------

📄 报告已生成:
   - MARKDOWN: reports/cpu_diagnosis_web-server-01_20260324_103045.md
   - JSON: reports/cpu_diagnosis_web-server-01_20260324_103045.json
```

### 示例2: 特定问题诊断

```bash
python main.py --host 192.168.1.100 --user root \
    --question "为什么CPU突然飙升到100%？"
```

### 示例3: 仅控制台输出

```bash
python main.py --host 192.168.1.100 --user root \
    --format console --no-report
```

## ⚙️ 配置说明

### 配置文件 (config/config.yaml)

```yaml
# AI配置
ai:
  provider: kimi                    # AI服务提供商
  api_key: ${AI_API_KEY}            # API密钥 (从环境变量读取)
  base_url: https://api.moonshot.cn/v1
  model: moonshot-v1-8k
  temperature: 0.3                  # 创造性程度 (0-2)
  max_tokens: 4096                  # 最大输出长度

# 诊断配置
diagnosis:
  cpu_threshold: 80                 # CPU告警阈值(%)
  history_data_points: 10           # 采样次数
  sample_interval: 2                # 采样间隔(秒)

# 报告配置
report:
  output_dir: reports
  formats:
    - markdown
    - json
```

## 🔧 Skills 架构

每个Skill是一个独立的诊断能力模块：

| Skill | 功能 | 主要命令 |
|-------|------|---------|
| `SSHClient` | SSH连接管理 | `connect`, `execute_command` |
| `CPUCollector` | CPU数据采集 | `collect_once`, `collect_history` |
| `ProcessAnalyzer` | 进程分析 | `get_high_cpu_processes`, `check_zombie_processes` |
| `LogAnalyzer` | 日志分析 | `analyze_dmesg`, `analyze_syslog` |
| `SystemInfo` | 系统信息 | `get_basic_info`, `get_hardware_info` |

### 扩展新Skill

```python
from skills.base_skill import BaseSkill, SkillResult, SkillStatus

class MyCustomSkill(BaseSkill):
    def __init__(self):
        super().__init__(name="MyCustomSkill", description="我的自定义诊断")
    
    def execute(self, **kwargs) -> SkillResult:
        # 实现诊断逻辑
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.SUCCESS,
            data={"key": "value"},
            message="执行成功"
        )
```

## 📝 报告输出

### Markdown 报告
包含完整的诊断数据、AI分析和格式化输出，适合人工阅读。

### JSON 报告
结构化数据，适合集成到其他系统或自动化流程。

### HTML 报告
美观的网页格式，包含样式和交互元素。

## 🔍 诊断流程

```
┌─────────────┐
│   用户输入   │
└──────┬──────┘
       ▼
┌─────────────┐
│  建立SSH连接 │
└──────┬──────┘
       ▼
┌─────────────────────────────────────┐
│           Skills 数据采集            │
│  ┌─────────┐ ┌─────────┐ ┌────────┐ │
│  │ CPU数据 │ │ 进程分析 │ │ 日志分析 │ │
│  └─────────┘ └─────────┘ └────────┘ │
└────────────────┬────────────────────┘
                 ▼
┌─────────────────────────────────────┐
│           AI 智能分析                │
│   - 根因识别                         │
│   - 影响评估                         │
│   - 修复建议                         │
└────────────────┬────────────────────┘
                 ▼
┌─────────────────────────────────────┐
│           生成诊断报告               │
└─────────────────────────────────────┘
```

## 🛠️ 开发计划

- [x] 基础Skills实现
- [x] AI诊断集成
- [x] 报告生成
- [ ] Web界面
- [ ] 历史数据对比
- [ ] 告警通知集成
- [ ] 更多诊断Skills

## 📄 许可证

MIT License

## 🤝 贡献

欢迎提交Issue和PR！

## 🙏 致谢

- [Paramiko](https://www.paramiko.org/) - Python SSH库
- [OpenAI](https://openai.com/) - AI服务
- [Kimi](https://www.moonshot.cn/) - 国产大模型
