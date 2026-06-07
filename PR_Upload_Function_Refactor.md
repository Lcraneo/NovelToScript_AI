# PR: 上传功能重构

## 一、标题
上传功能重构：移除中间区域，优化右上角按钮

---

## 二、功能描述

### 1. 移除中间上传区域
- 删除拖拽上传区域（drop-zone）
- 删除文件选择后显示区域（file-selected）

### 2. 优化右上角上传按钮
- "上传文件"按钮改为可直接点击
- 点击弹出文件选择对话框
- 选择文件后按钮显示文件名
- 点击"清空"按钮恢复显示"上传文件"

### 3. 输入方式合并
- 同时支持粘贴文本和上传文件
- 转换按钮自动检测：有文件则使用文件内容，否则使用文本框内容

---

## 三、实现思路

### 1. HTML结构简化
```html
<div class="input-header-actions">
  <button class="header-btn active">📝 粘贴文本</button>
  <button class="header-btn" id="uploadBtn">📂 上传文件</button>
  <input type="file" id="fileInput" accept=".txt,.text,.md,.rst" style="display:none;">
</div>
```

### 2. 文件选择逻辑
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

### 3. 转换按钮逻辑优化
```javascript
function updateConvertButton() {
  const hasText = textInput.value.trim().length >= 500;
  const hasFile = STATE.file !== null;
  pasteBtn.disabled = !hasText && !hasFile;
}
```

---

## 四、测试方式

1. 点击右上角"上传文件"按钮，确认弹出文件选择对话框
2. 选择 .txt 或 .md 文件，确认按钮显示文件名
3. 点击"清空"按钮，确认文件名恢复为"上传文件"
4. 上传文件后点击"转换剧本"，确认使用文件内容转换
5. 不选择文件，粘贴文本后点击"转换剧本"，确认使用文本内容转换

---

## 五、代码变更清单

| 文件 | 修改内容 |
|------|----------|
| `src/noveltoscript/web/templates/index.html` | 删除上传区域、上传按钮逻辑、转换按钮逻辑 |

---

## 六、注意事项

支持的文件格式：.txt、.md、.text、.rst，最大10MB