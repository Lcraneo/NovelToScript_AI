# PR: 隐藏不确定性标志输出

## 一、功能描述

隐藏输出中类似"⚠️[low_confidence_attribution]"的审核标记，让剧本输出更干净，减少不必要的干扰信息。

## 二、实现思路

从多个输出渠道移除不确定性标志：
- 前端预览页面
- YAML 文件输出
- CLI 命令行输出
- API 返回结果

## 三、修改文件

| 文件路径 | 修改内容 |
|---------|---------|
| `src/noveltoscript/web/templates/index.html` | 移除预览和统计中的不确定性标志展示 |
| `src/noveltoscript/output/yaml_writer.py` | 移除YAML头部注释和处理报告中的不确定性标志 |
| `src/noveltoscript/cli.py` | 移除CLI输出中的Review items统计 |
| `src/noveltoscript/web/server.py` | 移除API返回中的uncertainty_flags字段 |
| `src/noveltoscript/web/task_manager.py` | 移除pipeline_complete事件中的review_items |

## 四、测试方式

1. **前端测试**：启动服务后上传小说文本转换，验证无"⚠️Items for Review"显示
2. **CLI测试**：运行 `noveltoscript convert input.txt`，验证无"Review items"统计
3. **YAML测试**：检查生成的YAML文件，确认无不确定性标志块

## 五、预期效果

✅ 输出更干净，无审核标记干扰
✅ 用户体验提升，专注于剧本内容本身