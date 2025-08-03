# AI 编程助手 (类似 Cursor)

这是一个基于 Web 的 AI 编程助手，模仿 Cursor 的产品形态，为用户提供智能编程支持。

## 主要功能

✨ **智能对话**: 用户输入编程需求，AI 助手提供完整的解决方案  
🧠 **流式思考**: 实时展示 AI 的思考过程，类似 DeepSeek 的思考链  
🔄 **流式输出**: 逐步显示 AI 分析、编码、审查的完整过程  
💬 **持续对话**: 支持多轮对话，可以基于之前的结果继续优化  
🎨 **现代 UI**: 类似 Cursor 的聊天界面设计  
📁 **文件管理**: 完整的文件系统，自动保存生成的代码和文档  
📝 **代码高亮**: 支持代码语法高亮和一键复制  
🔧 **完整工作流**: 任务分析 → 代码生成 → 代码审查 → 迭代优化 → 文件生成

## 技术栈

### 后端
- **Flask**: Web 服务器框架
- **LangGraph**: AI 工作流编排
- **Moonshot API**: 支持流式输出的大语言模型服务
- **SSE**: Server-Sent Events 实现实时流式思考输出
- **文件管理**: 会话级别的文件系统管理

### 前端
- **React**: 前端框架
- **React Markdown**: Markdown 渲染和代码高亮
- **现代 CSS**: 响应式设计，支持文件面板和聊天界面
- **实时 UI**: 流式思考显示和步骤状态管理

## 快速开始

### 方法一：使用启动脚本 (推荐)

**Windows (PowerShell):**
```powershell
.\start.ps1
```

**macOS/Linux:**
```bash
chmod +x start.sh
./start.sh
```

### 方法二：手动启动

1. **安装后端依赖**
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install flask flask-cors langgraph requests python-dotenv
```

2. **启动后端服务器**
```bash
cd backend/src
python server.py
```

3. **安装前端依赖并启动**
```bash
cd frontend
npm install
npm start
```

## 使用方法

1. 打开浏览器访问 `http://localhost:3000`
2. 在输入框中描述您的编程需求，例如：
   - "生成一个斐波那契数列函数"
   - "创建一个简单的 Web 服务器"
   - "实现快速排序算法"
3. **实时观看 AI 思考过程**：
   - 💭 看到 AI 的实时思考和分析过程
   - 📝 逐步显示任务分解和技术选择
   - 💻 观察代码的逐行生成过程
   - 🔍 查看代码审查和优化建议
4. **文件管理功能**：
   - 📁 点击"文件"按钮打开文件管理面板
   - 📄 自动保存生成的代码和文档
   - 👀 点击文件查看详细内容
   - 📋 一键复制文件内容
5. 继续对话进行代码微调和功能扩展

## 工作流程

```mermaid
graph TD
    A[用户输入需求] --> B[任务分析]
    B --> C[生成初始代码]
    C --> D[代码审查]
    D --> E{需要优化?}
    E -->|是| F[代码迭代]
    F --> D
    E -->|否| G[生成最终文档]
    G --> H[完成]
```

## API 接口

### 创建会话
```
POST /api/create_session
Response: {"session_id": "uuid"}
```

### 运行 AI 助手
```
POST /api/run_agent
Content-Type: text/event-stream
Body: {"task": "编程需求", "session_id": "uuid"}
```

## 流式消息类型

### 步骤控制消息
- `step_start`: 开始新的处理步骤
- `thinking_stream`: 实时思考内容流（类似 DeepSeek）
- `step_complete`: 步骤完成，包含最终结果

### 内容类型
- `analysis`: 任务分析结果
- `code`: 生成的代码
- `feedback`: 代码审查反馈
- `iteration`: 代码优化迭代
- `final`: 最终输出和文档

### 文件操作
- `file_created`: 文件创建通知
- `file_updated`: 文件更新通知
- `file_deleted`: 文件删除通知

### 系统消息
- `complete`: 任务完成
- `error`: 错误信息
- `heartbeat`: 连接保持

## 自定义配置

可以通过修改以下文件来自定义 AI 助手：

- `backend/src/server.py`: 后端服务器配置
- `backend/src/agent.py`: AI 工作流逻辑
- `frontend/src/App.js`: 前端界面逻辑
- `frontend/src/App.css`: 界面样式

## 注意事项

- 确保已安装 Python 3.8+ 和 Node.js 14+
- 需要有效的 Moonshot API 密钥 (已内置测试密钥)
- 建议在现代浏览器中使用以获得最佳体验

## 开发计划

### 已完成 ✅
- [x] 流式思考输出（类似 DeepSeek）
- [x] 文件管理系统
- [x] 实时 AI 工作流展示
- [x] 多轮对话支持
- [x] 响应式 UI 设计

### 进行中 🚧
- [ ] 代码执行和测试功能
- [ ] 支持更多编程语言（JavaScript、Java、Go）
- [ ] 文件编辑器集成

### 计划中 📋
- [ ] 项目模板和脚手架
- [ ] 代码版本控制（Git 集成）
- [ ] 多模型支持（OpenAI、Claude、本地模型）
- [ ] 插件系统
- [ ] 团队协作功能

## 贡献

欢迎提交 Issue 和 Pull Request 来改进这个项目！

## 许可证

MIT License