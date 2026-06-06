# PR: 优化输出格式与内容生成配置

## 一、功能描述

本PR主要优化了 NovelToScript AI 的输出格式和内容生成配置，提升用户体验：

1. **隐藏角色映射信息** - 移除输出中类似"角色'苏珊'被映射为char_001"的技术细节信息
2. **隐藏不确定性标志** - 移除输出中类似"⚠️[low_confidence_attribution]"的审核标记
3. **增加内容生成长度** - 将 `max_tokens_per_request` 从 8192 提升到 32000，确保各章节内容生成更完整

## 二、实现思路

### 2.1 角色映射信息过滤
在 `stage_05_script.py` 中添加过滤逻辑，自动跳过包含以下关键词的 NOTE 元素：
- `被映射为`
- `is mapped to`
- `唯一的角色`
- `as the only character`
- `is introduced as char_`

### 2.2 不确定性标志移除
- 删除前端模板中预览和统计部分的不确定性标志展示
- 删除 YAML 输出和处理报告中的不确定性标志
- 删除 CLI 和 API 返回中的相关输出

### 2.3 内容长度配置优化
调整三个关键参数：
- `max_tokens_per_request`: 8192 → 32000
- `max_chapter_tokens`: 50000 → 100000
- `max_scene_tokens`: 20000 → 50000

## 三、修改文件清单

| 文件路径 | 修改内容 |
|---------|---------|
| `src/noveltoscript/pipeline/stage_05_script.py` | 添加角色映射信息过滤逻辑 |
| `src/noveltoscript/web/templates/index.html` | 移除不确定性标志展示 |
| `src/noveltoscript/output/yaml_writer.py` | 移除YAML和报告中的不确定性标志 |
| `src/noveltoscript/cli.py` | 移除CLI输出中的Review items统计 |
| `src/noveltoscript/web/server.py` | 移除API返回中的uncertainty_flags字段 |
| `src/noveltoscript/web/task_manager.py` | 移除pipeline_complete事件中的review_items |
| `src/noveltoscript/config/settings.py` | 增加内容生成长度限制配置 |

## 四、测试方式

### 4.1 前端测试
1. 启动服务：`python run_web.py`
2. 访问 `http://localhost:9018`
3. 上传小说文本进行转换
4. 验证：
   - 输出中不再显示角色映射信息
   - 输出中不再显示⚠️Items for Review
   - 各章节内容生成更完整

### 4.2 CLI测试
```bash
noveltoscript convert input.txt --output output.yaml
```
验证输出文件中无不确定性标志和角色映射信息

### 4.3 YAML输出测试
检查生成的YAML文件，确认：
- 无"Review items"注释
- 无不确定性标志块

## 五、预期效果

1. ✅ 输出更简洁，无技术细节干扰
2. ✅ 各章节内容生成更完整，避免第二章/第三章内容过短
3. ✅ 用户体验提升，专注于剧本内容本身