# PR: 功能按钮精简

## 一、标题
移除无用功能按钮：灵感风暴、章节梳理

---

## 二、功能描述

### 1. 删除无用按钮
- 删除"灵感风暴"按钮
- 删除"章节梳理"按钮

### 2. 保留核心功能
- 保留"转换剧本"按钮（主要功能）
- 保留"清空"按钮（辅助功能）

### 3. 界面简化
- 底部操作栏更简洁
- 减少视觉干扰，聚焦核心功能

---

## 三、实现思路

### 1. HTML结构简化
```html
<div class="action-bar">
  <div class="action-group">
    <button class="action-btn action-btn-primary" id="btnPasteConvert">
      <span>🎬</span> 转换剧本
    </button>
  </div>
  <div class="action-group">
    <button class="action-btn" id="btnClear">
      <span>🗑️</span> 清空
    </button>
  </div>
</div>
```

### 2. 移除相关JS逻辑
- 删除 inspireBtn 和 chapterBtn 的引用
- 简化 updateConvertButton 函数

---

## 四、测试方式

1. 访问首页，确认底部操作栏只有"转换剧本"和"清空"按钮
2. 点击"转换剧本"按钮，确认功能正常
3. 点击"清空"按钮，确认输入区域被清空

---

## 五、代码变更清单

| 文件 | 修改内容 |
|------|----------|
| `src/noveltoscript/web/templates/index.html` | 删除灵感风暴和章节梳理按钮及相关JS |

---

## 六、注意事项

如果后续需要实现灵感风暴和章节梳理功能，建议作为独立PR添加