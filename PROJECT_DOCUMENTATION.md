# NovelToScript AI - 项目完整讲解文档

---

## 目录

1. [项目概述](#1-项目概述)
2. [功能模块详解](#2-功能模块详解)
3. [技术架构](#3-技术架构)
4. [代码结构说明](#4-代码结构说明)
5. [核心代码解析](#5-核心代码解析)
6. [安装与部署指南](#6-安装与部署指南)
7. [使用说明](#7-使用说明)
8. [常见问题与解决方案](#8-常见问题与解决方案)
9. [最近更新](#9-最近更新)
10. [未来扩展方向](#10-未来扩展方向)

---

## 1. 项目概述

### 1.1 项目名称
**NovelToScript AI** - AI驱动的小说转剧本工具

### 1.2 开发背景
随着影视行业的快速发展，将文学作品改编为剧本的需求日益增长。传统的人工改编方式耗时费力，效率低下。本项目旨在利用人工智能技术，自动将小说文本转换为符合行业标准的剧本格式，大幅提高改编效率。

### 1.3 核心目标
- 将小说文本自动转换为结构化剧本
- 支持多种输入格式（TXT、MD等）
- 输出专业的YAML格式剧本文件
- 提供可视化Web界面，便于用户操作

### 1.4 应用场景
- **影视制作公司**：快速将小说IP改编为剧本初稿
- **编剧**：辅助创作，节省前期构思时间
- **文学爱好者**：将自己的作品转换为剧本格式
- **教育机构**：剧本创作教学辅助工具

---

## 2. 功能模块详解

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                    用户输入层                               │
│  ┌──────────────┐    ┌──────────────┐                      │
│  │  粘贴文本    │    │  上传文件    │                      │
│  └──────┬───────┘    └──────┬───────┘                      │
└─────────┼────────────────────┼─────────────────────────────┘
          ▼                    ▼
┌─────────────────────────────────────────────────────────────┐
│                    管道处理层                               │
│  ┌─────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐       │
│  │ Stage1  │→│ Stage2   │→│ Stage3   │→│ Stage4   │→ ...  │
│  │ 解析    │ │ 人物提取 │ │ 场景提取 │ │ 分镜生成 │       │
│  └─────────┘ └──────────┘ └──────────┘ └──────────┘       │
└─────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────┐
│                    输出层                                   │
│  ┌──────────────────┐    ┌──────────────────┐              │
│  │   YAML剧本文件   │    │   可视化预览     │              │
│  └──────────────────┘    └──────────────────┘              │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 核心功能模块

#### 2.2.1 文本解析模块 (Stage 1)
- **功能**：解析输入的小说文本，识别章节结构
- **设计理念**：通过正则匹配和规则引擎自动识别章节标题
- **实现逻辑**：
  - 使用 `chapter_splitter.py` 进行章节分割
  - 支持多种章节标题格式（第一章、第1章、Chapter 1等）
  - 统计文本长度和token数量

#### 2.2.2 人物提取模块 (Stage 2)
- **功能**：从小说中提取人物信息
- **设计理念**：利用LLM的命名实体识别能力提取人物
- **实现逻辑**：
  - 调用LLM分析每章文本
  - 提取人物姓名、别名、角色类型
  - 建立人物关系图谱

#### 2.2.3 场景提取模块 (Stage 3)
- **功能**：识别小说中的场景地点和时间设定
- **设计理念**：结合上下文分析，提取场景元素
- **实现逻辑**：
  - 分析每章中的地点描述
  - 识别时间线和环境设定
  - 建立场景数据库

#### 2.2.4 分镜生成模块 (Stage 4)
- **功能**：将小说段落转换为剧本场景
- **设计理念**：理解叙事节奏，合理划分场景
- **实现逻辑**：
  - 分析场景转换点
  - 确定镜头类型和视角
  - 生成场景描述

#### 2.2.5 剧本生成模块 (Stage 5)
- **功能**：生成完整的剧本内容
- **设计理念**：按照剧本格式规范生成对话和动作
- **实现逻辑**：
  - 将小说叙述转换为剧本格式
  - 生成对话、动作描述、场景标题
  - 添加必要的剧本元素

#### 2.2.6 组装验证模块 (Stage 6)
- **功能**：整合所有内容，生成最终剧本
- **设计理念**：确保剧本结构完整、格式正确
- **实现逻辑**：
  - 按幕、场组织剧本结构
  - 验证人物和场景一致性
  - 生成YAML格式输出

### 2.3 用户交互流程

```
用户访问 → 输入小说文本 → 点击转换 → 等待处理 → 查看结果 → 下载剧本
              ↓
        上传文件
              ↓
        (支持TXT/MD)
```

---

## 3. 技术架构

### 3.1 技术栈

| 层级 | 技术 | 版本 | 说明 |
|------|------|------|------|
| 前端 | HTML5/CSS3/JavaScript | - | 响应式Web界面 |
| 后端 | Python 3.10+ | 3.10 | 核心业务逻辑 |
| Web框架 | FastAPI | 0.100+ | 高性能API服务 |
| 模板引擎 | Jinja2 | 3.0+ | HTML模板渲染 |
| LLM客户端 | OpenAI/DeepSeek API | - | AI能力调用 |
| 数据格式 | YAML | - | 剧本结构化输出 |
| 异步支持 | asyncio | - | 并发处理 |

### 3.2 架构设计

**架构风格**: 分层架构 + 管道模式

```
┌─────────────────────────────────────────────────────────────┐
│  Presentation Layer (web/)                                  │
│  - server.py: FastAPI服务                                    │
│  - task_manager.py: 异步任务管理                              │
│  - templates/index.html: 前端界面                            │
├─────────────────────────────────────────────────────────────┤
│  Application Layer (pipeline/)                              │
│  - orchestrator.py: 管道编排器                               │
│  - stage_*.py: 各处理阶段                                    │
├─────────────────────────────────────────────────────────────┤
│  Domain Layer (llm/, parsing/, schema/)                     │
│  - llm/client.py: LLM客户端                                  │
│  - parsing/chapter_splitter.py: 章节解析                      │
│  - schema/models.py: 数据模型                                │
├─────────────────────────────────────────────────────────────┤
│  Infrastructure Layer (config/, utils/)                     │
│  - config/settings.py: 配置管理                              │
│  - utils/file_io.py: 文件操作                                │
└─────────────────────────────────────────────────────────────┘
```

### 3.3 关键技术选型理由

#### 3.3.1 FastAPI
- **选择理由**：高性能异步框架，支持Python 3.10+，自动生成API文档
- **优势**：快速开发、类型安全、自动文档

#### 3.3.2 DeepSeek API
- **选择理由**：国产大模型，响应速度快，中文理解能力强
- **优势**：适合处理中文小说文本，API调用成本低

#### 3.3.3 YAML输出格式
- **选择理由**：人类可读的结构化格式，便于后续编辑和版本控制
- **优势**：支持复杂嵌套结构，易于解析和扩展

---

## 4. 代码结构说明

### 4.1 项目目录结构

```
NovelToScript_AI/
├── src/
│   └── noveltoscript/
│       ├── config/           # 配置管理
│       │   ├── __init__.py
│       │   └── settings.py   # 全局设置
│       ├── llm/              # LLM相关模块
│       │   ├── __init__.py
│       │   ├── cache.py      # 缓存管理
│       │   ├── client.py     # LLM客户端
│       │   ├── prompts.py    # 提示词模板
│       │   └── retry.py      # 重试机制
│       ├── parsing/          # 文本解析模块
│       │   ├── __init__.py
│       │   ├── chapter_splitter.py  # 章节分割
│       │   ├── chunker.py    # 文本分块
│       │   └── text_cleaner.py      # 文本清洗
│       ├── pipeline/         # 管道处理模块
│       │   ├── __init__.py
│       │   ├── orchestrator.py      # 管道编排器
│       │   ├── stage_01_parse.py    # 解析阶段
│       │   ├── stage_02_characters.py    # 人物提取
│       │   ├── stage_03_settings.py      # 场景提取
│       │   ├── stage_04_scenes.py        # 分镜生成
│       │   ├── stage_05_script.py        # 剧本生成
│       │   └── stage_06_assemble.py      # 组装验证
│       ├── schema/           # 数据模型
│       │   ├── __init__.py
│       │   ├── models.py     # Pydantic模型
│       │   ├── templates.py  # 输出模板
│       │   └── validators.py # 数据验证
│       ├── utils/            # 工具函数
│       │   ├── __init__.py
│       │   ├── file_io.py    # 文件操作
│       │   ├── logging.py    # 日志管理
│       │   ├── progress.py   # 进度显示
│       │   └── token_counter.py         # Token统计
│       ├── web/              # Web服务
│       │   ├── __init__.py
│       │   ├── server.py     # FastAPI服务
│       │   ├── task_manager.py          # 任务管理
│       │   └── templates/
│       │       └── index.html           # 前端页面
│       ├── __init__.py
│       ├── cli.py            # 命令行接口
│       └── main.py           # 主入口
├── tests/                    # 测试目录
├── .env.example             # 环境变量示例
├── pyproject.toml           # 项目配置
├── README.md                # 项目说明
├── run_web.py               # Web服务启动脚本
└── run_web.bat              # Windows启动脚本
```

### 4.2 核心文件职责说明

| 文件 | 职责 | 说明 | 代码位置 |
|------|------|------|----------|
| `main.py` | 主入口 | 提供`run_conversion()`函数 | `src/noveltoscript/main.py` |
| `orchestrator.py` | 管道编排 | 协调6个处理阶段 | `src/noveltoscript/pipeline/orchestrator.py` |
| `llm/client.py` | LLM调用 | 封装API调用逻辑 | `src/noveltoscript/llm/client.py` |
| `schema/models.py` | 数据模型 | 定义剧本数据结构 | `src/noveltoscript/schema/models.py` |
| `parsing/chapter_splitter.py` | 章节分割 | 解析小说章节结构 | `src/noveltoscript/parsing/chapter_splitter.py` |
| `web/server.py` | Web服务 | FastAPI路由定义 | `src/noveltoscript/web/server.py` |
| `web/templates/index.html` | 前端界面 | 用户交互页面 | `src/noveltoscript/web/templates/index.html` |
| `web/task_manager.py` | 任务管理 | 异步任务处理 | `src/noveltoscript/web/task_manager.py` |

---

## 5. 核心代码解析

### 5.1 管道编排器 (orchestrator.py)

**核心功能**：协调6个处理阶段的顺序执行  
**代码位置**：`src/noveltoscript/pipeline/orchestrator.py:54-253`

```python
class PipelineOrchestrator:
    """编排完整的小说转剧本转换管道"""
    
    def __init__(self, settings: Settings | None = None):
        # 初始化设置、LLM客户端和进度管理器
        self.settings = settings or get_settings()
        self.llm_client = LLMClient(self.settings)
        self.progress = PipelineProgress(total_stages=6)
    
    async def run(self, input_path, title, author, source):
        """执行完整转换流程"""
        
        # Stage 1: 解析章节
        parse_result = await run_stage_parse(input_path, self.settings)
        
        # Stage 2: 提取人物
        char_result = await run_stage_characters(
            chapters=parse_result.chapters,
            llm_client=self.llm_client,
            concurrency=self.settings.concurrency
        )
        
        # Stage 3: 提取场景设置
        setting_result = await run_stage_settings(
            chapters=parse_result.chapters,
            characters=char_result.characters,
            llm_client=self.llm_client,
            concurrency=self.settings.concurrency
        )
        
        # Stage 4-6: 场景分析、剧本生成、组装验证
        # ... 后续阶段依次执行
        
        return PipelineResult(
            script=assembly_result.script,
            processing_time_seconds=elapsed,
            ...
        )
```

**关键点解析**：
- 使用`async/await`实现异步处理，提高并发效率
- `PipelineProgress`用于实时显示处理进度
- 各阶段通过`LLMClient`共享LLM连接，避免重复初始化
- 返回`PipelineResult`包含完整的剧本对象和统计信息

### 5.2 LLM客户端 (llm/client.py)

**核心功能**：封装LLM API调用，提供重试和缓存机制  
**代码位置**：`src/noveltoscript/llm/client.py`

```python
class LLMClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.cache = LRUCache(maxsize=100)  # 响应缓存
    
    async def generate(self, prompt: str, **kwargs) -> str:
        """调用LLM生成响应"""
        
        # 检查缓存
        cache_key = hashlib.md5(prompt.encode()).hexdigest()
        if cache_key in self.cache:
            return self.cache[cache_key]
        
        # 构建请求
        client = OpenAI(
            api_key=self.settings.llm.api_key,
            base_url=self.settings.llm.base_url
        )
        
        # 带重试的API调用
        for attempt in range(self.settings.llm.max_retries):
            try:
                response = await client.chat.completions.create(
                    model=self.settings.llm.model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=self.settings.llm.temperature
                )
                result = response.choices[0].message.content
                
                # 缓存结果
                self.cache[cache_key] = result
                return result
                
            except Exception as e:
                if attempt == self.settings.llm.max_retries - 1:
                    raise LLMError(f"LLM调用失败: {e}")
                await asyncio.sleep(2 ** attempt)  # 指数退避
```

**关键点解析**：
- 使用LRU缓存减少重复调用，降低成本
- 指数退避重试策略，应对API限流
- 统一的异常处理，提高系统稳定性

### 5.3 章节分割器 (parsing/chapter_splitter.py)

**核心功能**：识别小说中的章节结构  
**代码位置**：`src/noveltoscript/parsing/chapter_splitter.py:37-127`

```python
def split_chapters(text: str) -> list[Chapter]:
    """将小说文本分割为章节"""
    
    # 章节标题模式匹配
    chapter_patterns = [
        r'第[零一二三四五六七八九十百千]+章\s*[：:]\s*(.+)',  # 中文数字
        r'第\d+章\s*[：:]\s*(.+)',                           # 阿拉伯数字
        r'Chapter\s+\d+\s*[：:]\s*(.+)',                    # 英文格式
        r'^\s*([^\n]+章)\s*$'                               # 其他格式
    ]
    
    chapters = []
    current_chapter = None
    lines = text.split('\n')
    
    for line in lines:
        # 检查是否匹配章节标题
        matched = False
        for pattern in chapter_patterns:
            match = re.match(pattern, line.strip())
            if match:
                # 保存上一章
                if current_chapter:
                    chapters.append(current_chapter)
                
                # 创建新章节
                current_chapter = Chapter(
                    number=len(chapters) + 1,
                    title=match.group(1),
                    content=""
                )
                matched = True
                break
        
        # 如果不是章节标题且当前有章节，则添加内容
        if not matched and current_chapter:
            current_chapter.content += line + '\n'
    
    # 添加最后一章
    if current_chapter:
        chapters.append(current_chapter)
    
    return chapters
```

**关键点解析**：
- 支持多种章节标题格式（中文数字、阿拉伯数字、英文）
- 使用正则表达式进行模式匹配
- 按行遍历，逐行判断是否为章节标题
- 返回结构化的`Chapter`对象列表

---

## 6. 安装与部署指南

### 6.1 环境要求

- Python 3.10+
- pip 21.0+
- 操作系统：Windows/Linux/macOS

### 6.2 依赖安装

```bash
# 克隆项目
git clone https://gitee.com/how-yang/qiniu.git
cd NovelToScript_AI

# 安装依赖
pip install -e .

# 安装开发依赖（可选）
pip install -e ".[dev]"
```

### 6.3 配置环境变量

复制`.env.example`为`.env`并修改配置：

```bash
cp .env.example .env
```

编辑`.env`文件：

```env
# LLM配置
LLM_PROVIDER=deepseek
LLM_API_KEY=your-api-key-here
LLM_MODEL=deepseek-chat
LLM_BASE_URL=https://api.deepseek.com/v1

# 并发配置
CONCURRENCY=4

# 输出配置
OUTPUT_GENERATE_REPORT=true
```

### 6.4 启动服务

#### 方式一：开发模式

```bash
python run_web.py
```

#### 方式二：生产模式

```bash
uvicorn noveltoscript.web.server:app --host 0.0.0.0 --port 8000
```

#### 方式三：Windows批处理

```bash
run_web.bat
```

### 6.5 访问服务

启动后访问：`http://localhost:9018`（或配置的端口）

---

## 7. 使用说明

### 7.1 Web界面使用

#### 7.1.1 输入方式

**方式一：粘贴文本**
1. 在文本输入框中粘贴小说内容（不限章节数量）
2. 可选：填写剧本标题和原作者
3. 点击"转换剧本"按钮  
   **相关代码**：`src/noveltoscript/web/task_manager.py:171-179`  
   **前端界面**：`src/noveltoscript/web/templates/index.html`

**方式二：上传文件**
1. 点击右上角"上传文件"按钮
2. 选择TXT或MD格式的小说文件
3. 点击"转换剧本"按钮  
   **相关代码**：`src/noveltoscript/web/templates/index.html` - 上传按钮和文件输入
   **任务处理**：`src/noveltoscript/web/task_manager.py` - 文件处理逻辑

#### 7.1.2 处理阶段说明

每个处理阶段对应的代码文件：

| 阶段 | 功能 | 代码文件 |
|------|------|----------|
| Stage 1 | 解析与章节检测 | `src/noveltoscript/pipeline/stage_01_parse.py` |
| Stage 2 | 人物提取 | `src/noveltoscript/pipeline/stage_02_characters.py` |
| Stage 3 | 场景提取 | `src/noveltoscript/pipeline/stage_03_settings.py` |
| Stage 4 | 场景划分 | `src/noveltoscript/pipeline/stage_04_scenes.py` |
| Stage 5 | 剧本生成 | `src/noveltoscript/pipeline/stage_05_script.py` |
| Stage 6 | 组装验证 | `src/noveltoscript/pipeline/stage_06_assemble.py` |

#### 7.1.3 输出结果

转换完成后：
- 右侧显示生成的剧本内容
- 可点击下载按钮保存YAML格式剧本
- 可查看处理进度和统计信息

### 7.2 命令行使用

```bash
# 基本用法
noveltoscript convert \
  --input novel.txt \
  --output script.yaml \
  --title "My Screenplay" \
  --author "Author Name"

# 显示帮助
noveltoscript --help
```

### 7.3 Python API使用

```python
import asyncio
from pathlib import Path
from noveltoscript.main import run_conversion

# 执行转换
result = asyncio.run(run_conversion(
    input_path=Path("novel.txt"),
    output_path=Path("script.yaml"),
    title="My Adaptation",
    author="Original Author"
))

# 访问结果
print(f"生成了 {result.script.metadata.total_scenes} 个场景")
print(f"处理时间: {result.processing_time_minutes:.1f} 分钟")
```

---

## 8. 常见问题与解决方案

### 8.1 常见问题

#### Q1: LLM API调用失败

**现象**：转换过程中报错"LLM调用失败"

**原因**：
- API Key无效或过期
- 网络连接问题
- API限流

**解决方案**：
1. 检查`.env`文件中的API Key是否正确
2. 确保网络可以访问DeepSeek API
3. 等待一段时间后重试（API限流）

#### Q2: 章节分割不准确

**现象**：生成的剧本章节划分不正确

**原因**：
- 小说章节标题格式不规范
- 章节标题未使用标准格式

**解决方案**：
1. 确保章节标题使用标准格式（如"第一章：标题"）
2. 手动检查并调整章节标题格式

#### Q3: 转换时间过长

**现象**：转换进度长时间不动

**原因**：
- 输入文本过长
- LLM响应慢
- 并发数设置过低

**解决方案**：
1. 拆分长文本分批处理
2. 检查网络连接
3. 适当提高`CONCURRENCY`配置

#### Q4: 输出剧本格式异常

**现象**：生成的剧本格式不符合预期

**原因**：
- LLM响应格式解析失败
- 输入文本质量差

**解决方案**：
1. 检查输入文本格式
2. 重新执行转换

#### Q5: 内存占用过高

**现象**：处理大文件时内存不足

**原因**：
- 输入文件过大
- 缓存设置过大

**解决方案**：
1. 拆分大文件
2. 降低缓存大小

### 8.2 调试技巧

```bash
# 启用详细日志
export LOG_LEVEL=DEBUG
python run_web.py

# 查看处理进度
noveltoscript convert --input novel.txt --output script.yaml --verbose
```

---

## 9. 最近更新

### 9.1 取消章节数量限制

**修改内容**：取消了"至少需要3个章节"的强制限制，支持单章节和无章节的小说转换

**代码位置**：
- `src/noveltoscript/web/task_manager.py:171-179` - 章节数量检查逻辑
- `src/noveltoscript/pipeline/stage_01_parse.py:84-94` - 解析阶段的章节验证

**主要逻辑**：
```python
# 如果没有检测到章节，自动创建一个默认章节
if len(chapters) == 0:
    chapters = [ChapterBoundary(chapter_number=1, title="第一章", start_line=0)]
elif len(chapters) == 1:
    await self._emit(task, "warning", {
        "stage": 0,
        "message": f"Only 1 chapter detected. Proceeding with single chapter conversion.",
    })
```

---

## 10. 未来扩展方向

### 10.1 功能优化

1. **支持更多输入格式**
   - PDF文件解析
   - EPUB格式支持
   - 图片OCR识别

2. **智能分段优化**
   - 基于机器学习的章节分割
   - 自动识别场景转换

3. **剧本格式扩展**
   - 支持Final Draft格式
   - 支持Fountain格式
   - 支持自定义模板

### 10.2 性能优化

1. **分布式处理**
   - 多节点并行处理
   - 任务队列调度

2. **缓存策略优化**
   - Redis分布式缓存
   - 智能缓存过期策略

3. **模型优化**
   - 支持本地模型部署
   - 模型量化压缩

### 10.3 用户体验

1. **协作功能**
   - 多人协同编辑
   - 版本控制
   - 评论批注

2. **可视化工具**
   - 剧本结构可视化
   - 人物关系图谱
   - 场景地图

3. **移动端支持**
   - 响应式设计优化
   - 移动端App开发

### 10.4 扩展能力

1. **插件系统**
   - 自定义处理阶段
   - 第三方工具集成

2. **API开放**
   - RESTful API接口
   - Webhook支持

3. **多语言支持**
   - 英文小说转换
   - 其他语言支持

---

## 附录

### A. 输入格式要求

**推荐格式**：
```
第一章：新的开始

清晨的阳光透过窗帘洒进房间，李明缓缓睁开眼睛...

第二章：意外发现

走在熟悉的街道上，他突然发现了一个奇怪的身影...

第三章：真相大白

经过一番调查，事情的真相终于浮出水面...
```

### B. 输出YAML格式示例

```yaml
script:
  metadata:
    title: "My Screenplay"
    author: "Author Name"
    total_acts: 3
    total_scenes: 15
  acts:
    - act_number: 1
      title: "第一幕"
      scenes:
        - scene_number: 1
          title: "室内 - 李明家 - 清晨"
          content:
            - type: action
              text: "清晨的阳光透过窗帘洒进房间"
            - type: dialogue
              character: "李明"
              text: "又是新的一天..."
```

### C. 配置参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `LLM_PROVIDER` | LLM服务商 | deepseek |
| `LLM_API_KEY` | API密钥 | - |
| `LLM_MODEL` | 模型名称 | deepseek-chat |
| `LLM_TEMPERATURE` | 温度参数 | 0.7 |
| `CONCURRENCY` | 并发数 | 4 |
| `OUTPUT_GENERATE_REPORT` | 是否生成报告 | true |

---

**文档版本**：v1.0  
**最后更新**：2026年6月  
**作者**：NovelToScript AI Team