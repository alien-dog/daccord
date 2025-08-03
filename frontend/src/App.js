import React, { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import './App.css';

function App() {
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [currentInput, setCurrentInput] = useState('');
  const [isRunning, setIsRunning] = useState(false);
  const [error, setError] = useState(null);
  const [currentResponse, setCurrentResponse] = useState([]);
  const [files, setFiles] = useState([]);
  const [selectedFile, setSelectedFile] = useState(null);
  const [showFilePanel, setShowFilePanel] = useState(false);
  const [currentThinking, setCurrentThinking] = useState({});
  const thinkingContentRef = useRef({});


  const messagesEndRef = useRef(null);

  // 创建会话
  useEffect(() => {
    const createSession = async () => {
      try {
        console.log('正在创建会话...');
        
        // 等待后端服务器启动
        let retries = 0;
        const maxRetries = 5;
        
        for (let attempt = 0; attempt < maxRetries; attempt++) {
          try {
            const response = await fetch('http://localhost:5001/api/create_session', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' }
            });
            
            if (response.ok) {
              const data = await response.json();
              console.log('会话创建成功:', data.session_id);
              setSessionId(data.session_id);
              setError(null);
              return;
            }
            
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
          } catch (err) {
            console.log(`尝试连接后端 (${attempt + 1}/${maxRetries})...`);
            await new Promise(resolve => setTimeout(resolve, 2000));
          }
        }
        
        throw new Error('无法连接到后端服务器，请确保服务器已启动');
      } catch (err) {
        console.error('创建会话失败:', err);
        setError(`连接错误: ${err.message}`);
      }
    };
    createSession();
  }, []);

  // 自动滚动到底部
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, currentResponse]);

  // Debug effect to track currentResponse changes
  useEffect(() => {
    console.log('🎯 currentResponse changed:', currentResponse);
    console.log('🎯 currentResponse items with thinking_content:');
    currentResponse.forEach((item, index) => {
      if (item.thinking_content) {
        console.log(`  [${index}] ${item.type} ${item.step_type}: ${item.thinking_content?.length} chars`);
      }
    });
  }, [currentResponse]);

  // Debug effect to track currentThinking changes  
  useEffect(() => {
    console.log('🧠 currentThinking changed:', currentThinking);
  }, [currentThinking]);

  // 加载文件列表
  const loadFiles = async () => {
    if (!sessionId) return;
    try {
      const response = await fetch(`/api/files/${sessionId}`);
      const data = await response.json();
      setFiles(data.files || []);
    } catch (err) {
      console.error('加载文件失败:', err);
    }
  };

  // 保存文件
  // const saveFile = async (filename, content) => {
  //   if (!sessionId) return;
  //   try {
  //     await fetch(`/api/files/${sessionId}/${filename}`, {
  //       method: 'POST',
  //       headers: { 'Content-Type': 'application/json' },
  //       body: JSON.stringify({ content })
  //     });
  //     loadFiles();
  //   } catch (err) {
  //     console.error('保存文件失败:', err);
  //   }
  // };

  // 删除文件
  const deleteFile = async (filename) => {
    if (!sessionId) return;
    try {
      await fetch(`/api/files/${sessionId}/${filename}`, {
        method: 'DELETE'
      });
      loadFiles();
      if (selectedFile?.name === filename) {
        setSelectedFile(null);
      }
    } catch (err) {
      console.error('删除文件失败:', err);
    }
  };

  const runAgent = async () => {
    if (!currentInput.trim()) {
      setError('请输入需求描述');
      return;
    }

    if (!sessionId) {
      setError('会话未创建');
      return;
    }

    // 添加用户消息到聊天历史
    const userMessage = {
      type: 'user',
      content: currentInput,
      timestamp: Date.now()
    };
    setMessages(prev => [...prev, userMessage]);
    setCurrentInput('');
    setIsRunning(true);
    setCurrentResponse([]);
    setError(null);
    
    console.log('开始发送请求到 AI 助手...');

    try {
      console.log('🔍 Making request to:', 'http://localhost:5001/api/run_agent');
      console.log('🔍 Request body:', { task: currentInput, session_id: sessionId });
      
      const response = await fetch('http://localhost:5001/api/run_agent', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ 
          task: currentInput, 
          session_id: sessionId 
        })
      });

      if (!response.ok) {
        console.error('请求失败，状态码:', response.status);
        console.error('🔍 Response headers:', response.headers);
        console.error('🔍 Response status text:', response.statusText);
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.error || response.statusText);
      }
      
      console.log('🔍 Response successful, headers:', response.headers);
      console.log('🔍 Response content-type:', response.headers.get('content-type'));
      console.log('开始接收流式响应...');

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        console.log('🔍 Stream read result:', { done, valueLength: value?.length });
        if (done) {
          console.log('🔍 Stream ended');
          break;
        }

        const chunk = decoder.decode(value, { stream: true });
        console.log('🔍 Raw chunk received:', chunk);
        buffer += chunk;
        
        // Split by double newlines to separate SSE messages
        const messages = buffer.split('\n\n');
        buffer = messages.pop(); // Keep the incomplete message
        
        console.log('🔍 Processing messages:', messages);

        for (const message of messages) {
          if (message.trim()) {
            console.log('🔍 Processing message:', message);
            const lines = message.split('\n');
            
            for (const line of lines) {
              console.log('🔍 Processing line:', line);
              if (line.startsWith('data: ')) {
                try {
                  const jsonData = line.slice(6);
                  console.log('🔍 JSON data to parse:', jsonData);
                  const data = JSON.parse(jsonData);
                  console.log('🔍 Parsed data:', data);
                  console.log('收到消息:', data.type, data.content?.substring(0, 50) + '...');
                  
                  if (data.type === 'complete') {
                    setIsRunning(false);
                    setCurrentThinking({});
                    // 将当前响应添加到消息历史
                    setCurrentResponse(prev => {
                      setMessages(msgs => [...msgs, {
                        type: 'assistant',
                        content: prev,
                        timestamp: Date.now()
                      }]);
                      return [];
                    });
                    // 加载更新的文件列表
                    loadFiles();
                  } else if (data.type === 'error') {
                    setError(data.content);
                    setIsRunning(false);
                    setCurrentThinking({});
                  } else if (data.type === 'step_start') {
                    // 开始新步骤
                    console.log(`🚀 开始新步骤 [${data.step_type}]`);
                    
                    // 重置该步骤的思考内容
                    thinkingContentRef.current[data.step_type] = '';
                    
                    setCurrentThinking(prev => ({
                      ...prev,
                      [data.step_type]: { content: '', status: 'thinking' }
                    }));
                    setCurrentResponse(prev => [...prev, data]);
                  } else if (data.type === 'thinking_stream') {
                    // 流式思考内容 - 强制立即更新
                    console.log(`🧠 收到思考流 [${data.step_type}]:`, `"${data.content}"`);
                    
                    const stepType = data.step_type;
                    
                    // 使用 ref 来累积内容，避免闭包问题
                    if (!thinkingContentRef.current[stepType]) {
                      thinkingContentRef.current[stepType] = '';
                    }
                    thinkingContentRef.current[stepType] += data.content;
                    const accumulatedContent = thinkingContentRef.current[stepType];
                    
                    console.log(`📝 累积内容 [${stepType}]:`, accumulatedContent.length, '字符');
                    console.log('📝 累积内容详情:', accumulatedContent);
                    
                    // 更新状态
                    setCurrentThinking(prev => ({
                      ...prev,
                      [stepType]: {
                        content: accumulatedContent,
                        status: 'thinking'
                      }
                    }));
                    
                    // 更新响应内容以包含思考流
                    setCurrentResponse(prev => {
                      console.log('🔄 Updating currentResponse, prev:', prev);
                      const updated = [...prev];
                      const stepIndex = updated.findIndex(item => 
                        item.type === 'step_start' && item.step_type === stepType
                      );
                      console.log(`Found step index for ${stepType}:`, stepIndex);
                      if (stepIndex !== -1) {
                        console.log('🔄 Before update, step:', updated[stepIndex]);
                        // 更新步骤的思考内容
                        updated[stepIndex] = {
                          ...updated[stepIndex],
                          thinking_content: accumulatedContent
                        };
                        console.log('🔄 After update, step:', updated[stepIndex]);
                        console.log('Updated step thinking_content length:', updated[stepIndex].thinking_content?.length);
                      } else {
                        console.log('❌ Could not find step_start item for stepType:', stepType);
                        console.log('❌ Available items:', prev.map(item => ({ type: item.type, step_type: item.step_type })));
                      }
                      console.log('🔄 Final updated array:', updated);
                      return updated;
                    });
                    
                    // 立即滚动
                    setTimeout(scrollToBottom, 0);
                  } else if (data.type === 'step_complete') {
                    // 步骤完成
                    const stepType = data.step_type;
                    const currentThinkingContent = currentThinking[stepType]?.content || '';
                    
                    setCurrentThinking(prev => ({
                      ...prev,
                      [stepType]: { content: currentThinkingContent, status: 'complete' }
                    }));
                    
                    // 更新响应内容，保留思考过程
                    setCurrentResponse(prev => {
                      const updated = [...prev];
                      const stepIndex = updated.findIndex(item => 
                        item.type === 'step_start' && item.step_type === stepType
                      );
                      if (stepIndex !== -1) {
                        // 创建完成的步骤，保留思考内容
                        updated[stepIndex] = { 
                          ...data, 
                          type: 'step_complete',
                          thinking_content: currentThinkingContent // 保存思考内容
                        };
                      }
                      return updated;
                    });
                  } else if (data.type === 'file_created') {
                    // 文件创建通知
                    loadFiles();
                    setCurrentResponse(prev => [...prev, data]);
                  } else if (data.type !== 'heartbeat') {
                    setCurrentResponse(prev => [...prev, data]);
                  }
                } catch (e) {
                  console.error('解析数据失败:', e, line);
                }
              }
            }
          }
        }
      }
    } catch (err) {
      console.error('请求失败:', err);
      setError(err.message || '请求处理失败');
      setIsRunning(false);
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey && !isRunning) {
      e.preventDefault();
      runAgent();
    }
  };

  const renderAgentStep = (item) => {
    console.log('🔍 renderAgentStep called with:', item);
    console.log('🔍 item.type:', item.type);
    console.log('🔍 item.step_type:', item.step_type);
    console.log('🔍 item.thinking_content:', item.thinking_content);
    console.log('🔍 currentThinking state:', currentThinking);
    
    const getStepIcon = (type, stepType) => {
      const typeMap = {
        'analysis': '📝',
        'code': '💻', 
        'feedback': '🔍',
        'iteration': '🔄',
        'final': '🏁',
        'file_created': '📄'
      };
      return typeMap[stepType || type] || '⚙️';
    };

    const getStepTitle = (item) => {
      if (item.type === 'step_start') {
        return item.content;
      }
      if (item.type === 'step_complete') {
        const titles = {
          'analysis': '任务分析完成',
          'code': '代码生成完成',
          'feedback': '代码审查完成',
          'iteration': '代码优化完成',
          'final': '最终输出完成'
        };
        return titles[item.step_type] || '步骤完成';
      }
      if (item.type === 'file_created') {
        return `文件创建: ${item.filename}`;
      }
      
      const defaultTitles = {
        'analysis': '任务分析',
        'code': '生成代码',
        'feedback': '代码审查',
        'iteration': `第 ${item.count || 1} 次迭代`,
        'final': '最终输出'
      };
      return defaultTitles[item.type] || '处理中';
    };

    // 处理流式思考显示
    if (item.type === 'step_start') {
      const stepType = item.step_type;
      const thinkingData = currentThinking[stepType];
      // 优先使用item中的thinking_content，否则使用currentThinking中的内容
      const stepContent = item.thinking_content || thinkingData?.content || '';
      
      console.log(`🎨 Rendering step_start for ${stepType}:`, {
        item,
        thinkingData,
        stepContent: stepContent.substring(0, 100) + '...',
        stepContentLength: stepContent.length
      });
      
      return (
        <div className={`agent-step ${stepType} thinking`}>
          <div className="step-header">
            <span className="step-icon">{getStepIcon(item.type, stepType)}</span>
            <span className="step-title">{getStepTitle(item)}</span>
            {(thinkingData?.status === 'thinking' || stepContent) && (
              <span className="thinking-indicator">
                <span className="thinking-text">
                  AI 思考中 ({stepContent.length} 字符)
                </span>
                {thinkingData?.status === 'thinking' && (
                  <span className="typing-dots">
                    <span></span>
                    <span></span>
                    <span></span>
                  </span>
                )}
              </span>
            )}
          </div>
          
          {stepContent && (
            <div className="step-content thinking-content">
              <div className="thinking-stream">
                <div className="streaming-text">
                  <span className="thinking-label">🧠 思考过程:</span>
                  <div className="thought-content">
                    <span className="thinking-text">
                      {stepContent}
                    </span>
                    {thinkingData?.status === 'thinking' && (
                      <span className="cursor-blink">▌</span>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}
          
          {!stepContent && thinkingData?.status === 'thinking' && (
            <div className="step-content thinking-content">
              <div className="thinking-stream">
                <div className="waiting-thought">
                  <span className="waiting-dots">
                    正在深度思考<span>.</span><span>.</span><span>.</span>
                  </span>
                </div>
              </div>
            </div>
          )}
        </div>
      );
    }

    return (
      <div className={`agent-step ${item.step_type || item.type}`}>
        <div className="step-header">
          <span className="step-icon">{getStepIcon(item.type, item.step_type)}</span>
          <span className="step-title">{getStepTitle(item)}</span>
          {item.type === 'step_complete' && <span className="step-status">✅</span>}
        </div>
        
        {/* 显示思考内容（如果有的话） */}
        {item.thinking_content && (
          <div className="step-content thinking-content completed-thinking">
            <div className="thinking-stream">
              <div className="streaming-text">
                <span className="thinking-label">🧠 思考过程:</span>
                <div className="thought-content">
                  <span className="thinking-text">
                    {item.thinking_content}
                  </span>
                </div>
              </div>
            </div>
          </div>
        )}
        
        <div className="step-content">
          {item.type === 'file_created' ? (
            <div className="file-created">
              <div className="file-info">
                <span className="file-icon">📄</span>
                <span className="filename">{item.filename}</span>
                <span className="file-status">已生成</span>
                <button 
                  className="view-file-button"
                  onClick={() => {
                    setShowFilePanel(true);
                    setTimeout(() => {
                      setSelectedFile({name: item.filename, content: item.file_content || item.content});
                    }, 100);
                  }}
                >
                  查看 📖
                </button>
              </div>
            </div>
          ) : (item.step_type === 'code' || item.type === 'iteration') && item.content ? (
            <div className="code-block">
              <pre><code>{item.content}</code></pre>
              <button 
                className="copy-button"
                onClick={() => navigator.clipboard.writeText(item.content)}
                title="复制代码"
              >
                📋
              </button>
            </div>
          ) : item.content ? (
            <ReactMarkdown 
              remarkPlugins={[remarkGfm]}
              components={{
                code({node, inline, className, children, ...props}) {
                  return inline ? (
                    <code className="inline-code" {...props}>
                      {children}
                    </code>
                  ) : (
                    <div className="code-block">
                      <pre>
                        <code className={className} {...props}>
                          {children}
                        </code>
                      </pre>
                      <button 
                        className="copy-button"
                        onClick={() => navigator.clipboard.writeText(String(children))}
                        title="复制代码"
                      >
                        📋
                      </button>
                    </div>
                  );
                }
              }}
            >
              {item.content}
            </ReactMarkdown>
          ) : null}
        </div>
      </div>
    );
  };

  const renderMessage = (message, index) => {
    if (message.type === 'user') {
      return (
        <div key={index} className="message user-message">
          <div className="message-content">
            <div className="message-text">{message.content}</div>
          </div>
          <div className="message-avatar">👤</div>
        </div>
      );
    } else if (message.type === 'assistant') {
      return (
        <div key={index} className="message assistant-message">
          <div className="message-avatar">🤖</div>
          <div className="message-content">
            {message.content.map((step, stepIndex) => (
              <div key={stepIndex}>
                {renderAgentStep(step)}
              </div>
            ))}
          </div>
        </div>
      );
    }
    return null;
  };

  return (
    <div className="App">
      <header className="header">
        <div className="header-content">
          <h1>🤖 AI 编程助手</h1>
          <p>类似 Cursor 的智能编程工具</p>
          <div className="header-controls">
            <button 
              className="file-toggle-button"
              onClick={() => setShowFilePanel(!showFilePanel)}
              title="文件管理"
            >
              📁 文件 {files.length > 0 && `(${files.length})`}
            </button>
            {sessionId && <span className="session-info">会话: {sessionId.slice(0, 8)}...</span>}
          </div>
        </div>
      </header>

      <div className="main-container">
        {showFilePanel && (
          <div className="file-panel">
            <div className="file-panel-header">
              <h3>📁 项目文件</h3>
              <button 
                className="close-panel-button"
                onClick={() => setShowFilePanel(false)}
              >
                ✕
              </button>
            </div>
            
            <div className="file-list">
              {files.length === 0 ? (
                <div className="no-files">
                  <p>暂无文件</p>
                  <p>🤖 AI 生成代码后会自动创建文件</p>
                </div>
              ) : (
                files.map((file, index) => (
                  <div 
                    key={index} 
                    className={`file-item ${selectedFile?.name === file.name ? 'selected' : ''}`}
                    onClick={() => setSelectedFile(file)}
                  >
                    <div className="file-icon">
                      {file.extension === 'py' ? '🐍' : 
                       file.extension === 'md' ? '📝' : 
                       file.extension === 'js' ? '📜' : '📄'}
                    </div>
                    <div className="file-info">
                      <div className="file-name">{file.name}</div>
                      <div className="file-size">{(file.size / 1024).toFixed(1)} KB</div>
                    </div>
                    <button 
                      className="delete-file-button"
                      onClick={(e) => {
                        e.stopPropagation();
                        deleteFile(file.name);
                      }}
                      title="删除文件"
                    >
                      🗑️
                    </button>
                  </div>
                ))
              )}
            </div>
            
            {selectedFile && (
              <div className="file-viewer">
                <div className="file-viewer-header">
                  <span className="file-viewer-title">📖 {selectedFile.name}</span>
                  <button 
                    className="copy-file-button"
                    onClick={() => navigator.clipboard.writeText(selectedFile.content)}
                    title="复制文件内容"
                  >
                    📋
                  </button>
                </div>
                <div className="file-content">
                  <pre><code>{selectedFile.content}</code></pre>
                </div>
              </div>
            )}
          </div>
        )}

        <div className="chat-container">
          <div className="messages-container">
            {error && (
              <div className="connection-error">
                <div className="error-icon">⚠️</div>
                <div className="error-content">
                  <h3>连接错误</h3>
                  <p>{error}</p>
                  <button 
                    onClick={() => window.location.reload()} 
                    className="retry-button"
                  >
                    重新加载页面
                  </button>
                </div>
              </div>
            )}
            
            {!sessionId && !error && (
              <div className="connecting-message">
                <div className="spinner">⏳</div>
                <p>正在连接到后端服务器...</p>
              </div>
            )}
            
            {sessionId && (
              <>
                {messages.length === 0 && currentResponse.length === 0 ? (
                  <div className="welcome-message">
                    <div className="welcome-icon">👋</div>
                    <h2>欢迎使用 AI 编程助手</h2>
                    <p>请描述您的编程需求，我会为您分析、编写并优化代码。</p>
                    <div className="connection-status">
                      ✅ 已连接到后端服务器 (会话: {sessionId.slice(0, 8)}...)
                    </div>
                    <div className="example-prompts">
                      <div className="example-prompt" onClick={() => setCurrentInput('生成一个斐波那契数列函数')}>
                        📊 生成斐波那契数列函数
                      </div>
                      <div className="example-prompt" onClick={() => setCurrentInput('创建一个简单的Web服务器')}>
                        🌐 创建一个简单的Web服务器
                      </div>
                      <div className="example-prompt" onClick={() => setCurrentInput('实现快速排序算法')}>
                        🔢 实现快速排序算法
                      </div>
                    </div>
                  </div>
                ) : (
                  <>
                    {messages.map((message, index) => renderMessage(message, index))}
                    
                    {/* 当前正在生成的响应 */}
                    {currentResponse.length > 0 && (
                      <div className="message assistant-message current-response">
                        <div className="message-avatar">🤖</div>
                        <div className="message-content">
                          {currentResponse.map((step, stepIndex) => (
                            <div key={stepIndex}>
                              {renderAgentStep(step)}
                            </div>
                          ))}
                          {isRunning && (
                            <div className="thinking-indicator">
                              <span className="typing-dots">
                                <span></span>
                                <span></span>
                                <span></span>
                              </span>
                            </div>
                          )}
                        </div>
                      </div>
                    )}
                  </>
                )}
              </>
            )}
          <div ref={messagesEndRef} />
        </div>

          <div className="input-area">
            {error && <div className="error-message">{error}</div>}
            <div className="input-container">
              <textarea
                value={currentInput}
                onChange={(e) => setCurrentInput(e.target.value)}
                onKeyPress={handleKeyPress}
                placeholder={
                  messages.length === 0 
                    ? "请描述您的编程需求..." 
                    : "继续对话或提出新需求..."
                }
                disabled={isRunning || !sessionId}
                rows={3}
              />
              <button
                onClick={runAgent}
                disabled={isRunning || !sessionId || !currentInput.trim()}
                className="send-button"
              >
                {isRunning ? (
                  <span className="spinner">⏳</span>
                ) : (
                  <span>发送 📤</span>
                )}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default App;