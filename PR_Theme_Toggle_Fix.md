# PR: 主题切换功能修复

## 一、标题
修复主题切换功能：添加完整深色主题支持

---

## 二、功能描述

### 1. 添加深色主题CSS变量
- 定义完整的深色主题颜色变量
- 包括背景、文字、边框、按钮等所有元素

### 2. 主题切换功能修复
- 点击右上角🌙/☀️按钮切换主题
- 主题状态持久化到localStorage
- 页面刷新后保持用户选择的主题

---

## 三、实现思路

### 1. 深色主题CSS变量定义
```css
[data-theme="dark"] {
  --bg: #1a1a2e;
  --bg-card: #252540;
  --bg-input: #1e1e35;
  --border: #3d3d5c;
  --text: #e9ecef;
  --text-secondary: #adb5bd;
  --primary: #a29bfe;
  --primary-light: #2d2d4a;
  --shadow: 0 1px 3px rgba(0,0,0,0.3);
}
```

### 2. 主题切换逻辑
```javascript
themeToggle.addEventListener('click', () => {
  const current = html.getAttribute('data-theme');
  const next = current === 'dark' ? 'light' : 'dark';
  html.setAttribute('data-theme', next);
  themeToggle.textContent = next === 'dark' ? '☀️' : '🌙';
  localStorage.setItem('noveltoscript-theme', next);
});
```

### 3. 主题状态恢复
```javascript
const savedTheme = localStorage.getItem('noveltoscript-theme');
if (savedTheme) {
  html.setAttribute('data-theme', savedTheme);
  themeToggle.textContent = savedTheme === 'dark' ? '☀️' : '🌙';
}
```

---

## 四、测试方式

1. 访问首页，点击右上角🌙按钮，确认界面切换到深色主题
2. 再次点击☀️按钮，确认界面切换回浅色主题
3. 刷新页面，确认主题状态保持不变

---

## 五、代码变更清单

| 文件 | 修改内容 |
|------|----------|
| `src/noveltoscript/web/templates/index.html` | 添加深色主题CSS变量、修复主题切换JS逻辑 |

---

## 六、注意事项

深色主题需要完善更多细节样式（如滚动条、输入框等），建议后续版本优化