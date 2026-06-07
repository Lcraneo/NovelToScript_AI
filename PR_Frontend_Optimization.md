# PR: 前端界面优化与功能完善

## 一、标题
前端界面深度优化：DeepSeek风格侧边栏、上传功能重构、布局调整

---

## 二、功能描述

### 1. 侧边栏风格优化（DeepSeek风格）
- 将深色侧边栏改为白色背景，更清爽简洁
- 隐藏logo图标，保留标题名称
- 新增置顶功能：支持对话置顶/取消置顶
- 新建对话按钮重新设计（蓝色渐变背景、大圆角）

### 2. 上传功能重构
- 删除中间拖拽上传区域
- 右上角"上传文件"按钮改为可直接点击
- 选择文件后按钮显示文件名
- 支持 .txt、.md 文件格式

### 3. 功能按钮精简
- 删除无用的"灵感风暴"和"章节梳理"按钮
- 保留核心的"转换剧本"和"清空"按钮

### 4. 主题切换功能修复
- 添加完整的深色主题CSS变量定义
- 支持明暗主题切换，状态持久化到本地存储

---

## 三、实现思路

### 1. 侧边栏改造
```html
<!-- 结构调整 -->
<div class="sidebar">
  <div class="sidebar-header">AI 小说转剧本工具</div>
  <div class="sidebar-menu">
    <div class="sidebar-section-title">置顶</div>
    <div id="pinned-conversations"></div>
    <div class="sidebar-section-title">对话历史</div>
    <div id="conversation-list"></div>
  </div>
  <div class="sidebar-footer">
    <button class="sidebar-footer-btn" id="newChatBtn">⊕ 开启新对话</button>
  </div>
</div>
```

### 2. 置顶功能实现
```javascript
function togglePin(item) {
  const isPinned = item.dataset.pinned === 'true';
  if (isPinned) {
    item.dataset.pinned = 'false';
    conversationList.insertBefore(item, conversationList.firstChild);
  } else {
    item.dataset.pinned = 'true';
    pinnedConversations.appendChild(item);
  }
}
```

### 3. 上传按钮改造
```javascript
uploadBtn.addEventListener('click', () => fileInput.click());

fileInput.addEventListener('change', () => {
  if (fileInput.files.length > 0) {
    const file = fileInput.files[0];
    if (file.name.toLowerCase().endsWith('.txt') || 
        file.name.toLowerCase().endsWith('.md')) {
      selectFile(file);
    } else {
      showError('请上传 .txt 或 .md 文件。');
    }
  }
});
```

### 4. 主题切换修复
```css
[data-theme="dark"] {
  --bg: #1a1a2e;
  --bg-card: #252540;
  --text: #e9ecef;
  /* ... 其他深色主题变量 */
}
```

---

## 四、测试方式

### 1. 侧边栏功能测试
- 访问首页，确认侧边栏显示白色背景和标题
- 点击"开启新对话"按钮，确认新对话添加到"对话历史"区域
- 悬停对话项，点击📌图标，确认对话移动到"置顶"区域
- 再次点击📌图标，确认对话回到"对话历史"区域

### 2. 上传功能测试
- 点击右上角"上传文件"按钮，确认弹出文件选择对话框
- 选择 .txt 或 .md 文件，确认按钮显示文件名
- 点击"清空"按钮，确认文件名恢复为"上传文件"

### 3. 主题切换测试
- 点击右上角🌙按钮，确认界面切换到深色主题
- 再次点击☀️按钮，确认界面切换回浅色主题
- 刷新页面，确认主题状态保持不变

### 4. 转换功能测试
- 粘贴至少500字符小说文本，点击"转换剧本"按钮
- 或上传小说文件，点击"转换剧本"按钮
- 确认转换流程正常执行，结果正确显示

---

## 五、代码变更清单

| 文件 | 修改内容 |
|------|----------|
| `src/noveltoscript/web/templates/index.html` | 侧边栏样式、置顶功能、上传功能、主题切换 |
| `run_web.py` | 端口配置（测试用） |

---

## 六、注意事项

1. 深色主题需要完善更多细节样式（如滚动条、输入框等）
2. 对话历史数据目前仅保存在内存中，刷新页面后会丢失
3. 建议后续版本添加对话持久化功能