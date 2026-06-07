# PR: 侧边栏风格优化（DeepSeek风格）

## 一、标题
侧边栏改为DeepSeek风格：白色背景、置顶功能、新对话按钮优化

---

## 二、功能描述

### 1. 侧边栏外观优化
- 将深色侧边栏改为白色背景（#ffffff）
- 添加浅灰色边框和阴影效果
- 隐藏logo图标，保留标题名称"AI 小说转剧本工具"

### 2. 置顶功能
- 新增"置顶"区域
- 对话项悬停显示📌图标
- 点击可将对话移动到置顶区域
- 再次点击可取消置顶

### 3. 新建对话按钮优化
- 采用蓝色渐变背景（#60a5fa → #3b82f6）
- 大圆角设计（16px）
- 添加悬停阴影和上浮效果
- 按钮文字改为"开启新对话"

---

## 三、实现思路

### 1. CSS样式改造
```css
.sidebar {
  width: 280px;
  background: #ffffff;
  border-right: 1px solid #e5e7eb;
  box-shadow: 2px 0 8px rgba(0,0,0,0.04);
}

.sidebar-footer-btn {
  background: linear-gradient(135deg, #60a5fa 0%, #3b82f6 100%);
  border-radius: 16px;
  box-shadow: 0 2px 8px rgba(59, 130, 246, 0.3);
}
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

---

## 四、测试方式

1. 访问首页，确认侧边栏显示白色背景
2. 点击"开启新对话"按钮，确认新对话添加到"对话历史"区域
3. 悬停对话项，确认📌图标显示
4. 点击📌图标，确认对话移动到"置顶"区域
5. 再次点击📌图标，确认对话回到"对话历史"区域

---

## 五、代码变更清单

| 文件 | 修改内容 |
|------|----------|
| `src/noveltoscript/web/templates/index.html` | 侧边栏CSS样式、置顶功能JS逻辑 |

---

## 六、注意事项

对话历史数据目前仅保存在内存中，刷新页面后会丢失