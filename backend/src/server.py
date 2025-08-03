import os
import json
import time
import threading
import queue
from flask import Flask, Response, request, jsonify
from flask_cors import CORS
from langgraph.graph import StateGraph
from typing import Dict, TypedDict, List
import requests
from dotenv import load_dotenv
from langgraph.graph import END
import uuid

load_dotenv()
app = Flask(__name__)
CORS(app)

# 全局会话管理
sessions = {}
message_queues = {}
# 文件管理
session_files = {}  # 格式: {session_id: {filename: content}}

class SessionData(TypedDict):
    """会话数据结构"""
    session_id: str
    task_history: List[str]
    agent_responses: List[Dict]
    created_at: float

class AgentState(TypedDict):
    """Agent 的状态数据结构"""
    session_id: str
    task: str
    analysis: str
    code: str
    feedback: str
    iterations: int
    final_output: str
    context: str  # 上下文信息，包含之前的对话历史


class MoonshotClient:
    """Moonshot API 客户端封装"""

    def __init__(self):
        self.api_key = "sk-l0iIU3bIaobPo6RBBWKdzLqfME2z2JYcbSHklzs5SC7EgXdi"
        self.base_url = "https://api.moonshot.cn/v1"

    def chat_complete_stream(self, prompt: str, session_id: str, step_type: str, temperature: float = 0.7):
        """流式调用 Moonshot API，实时发送思考过程，使用生成器确保流式输出"""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        data = {
            "model": "moonshot-v1-8k",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_tokens": 2000,
            "stream": True
        }

        max_retries = 3
        retry_delay = 2  # 初始延迟2秒
        
        for attempt in range(max_retries):
            try:
                response = requests.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=data,
                    stream=True
                )
                
                if response.status_code == 429:
                    # 处理速率限制
                    if attempt < max_retries - 1:
                        print(f"遇到速率限制，{retry_delay}秒后重试...")
                        time.sleep(retry_delay)
                        retry_delay *= 2  # 指数退避
                        continue
                    else:
                        send_message(session_id, "error", "API请求过于频繁，请稍后再试")
                        return "API Error: 请求过于频繁"
                
                response.raise_for_status()
                
                accumulated_content = ""
                for line in response.iter_lines():
                    if line:
                        line_str = line.decode('utf-8')
                        if line_str.startswith('data: '):
                            line_data = line_str[6:]
                            if line_data.strip() == '[DONE]':
                                break
                            try:
                                chunk = json.loads(line_data)
                                if 'choices' in chunk and len(chunk['choices']) > 0:
                                    delta = chunk['choices'][0].get('delta', {})
                                    if 'content' in delta:
                                        content = delta['content']
                                        accumulated_content += content
                                        # 发送流式思考内容
                                        send_message(session_id, "thinking_stream", content, step_type=step_type)
                                        # 确保消息被发送
                                        yield None
                            except json.JSONDecodeError:
                                continue
                
                return accumulated_content
                
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"API调用失败，{retry_delay}秒后重试: {e}")
                    time.sleep(retry_delay)
                    retry_delay *= 2
                    continue
                else:
                    print(f"Moonshot API 流式调用失败: {e}")
                    send_message(session_id, "error", f"API调用失败: {str(e)}")
                    return f"API Error: {str(e)}"

    def chat_complete(self, prompt: str, temperature: float = 0.7) -> str:
        """非流式调用 (兼容旧代码)"""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        data = {
            "model": "moonshot-v1-8k",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_tokens": 2000
        }

        try:
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=data
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
        except Exception as e:
            print(f"Moonshot API 调用失败: {e}")
            return f"API Error: {str(e)}"


def send_message(session_id: str, message_type: str, content: str, **kwargs):
    """发送消息到会话队列，并确保消息被立即处理"""
    if session_id in message_queues:
        message = {
            "type": message_type,
            "content": content,
            "timestamp": time.time(),
            **kwargs
        }
        message_queues[session_id].put(message)
        # 强制刷新输出缓冲区
        print(f"[{session_id}] 发送消息: {message_type}", flush=True)


def create_session() -> str:
    """创建新会话"""
    session_id = str(uuid.uuid4())
    sessions[session_id] = SessionData(
        session_id=session_id,
        task_history=[],
        agent_responses=[],
        created_at=time.time()
    )
    message_queues[session_id] = queue.Queue()
    session_files[session_id] = {}  # 初始化文件管理
    print(f"创建新会话: {session_id}")
    return session_id


def save_file(session_id: str, filename: str, content: str):
    """保存文件到会话"""
    if session_id not in session_files:
        session_files[session_id] = {}
    session_files[session_id][filename] = content
    print(f"[{session_id}] 保存文件: {filename}")


def get_files(session_id: str) -> Dict[str, str]:
    """获取会话中的所有文件"""
    return session_files.get(session_id, {})


def get_session_context(session_id: str) -> str:
    """获取会话上下文"""
    if session_id not in sessions:
        return ""
    
    session = sessions[session_id]
    context_parts = []
    
    # 添加历史任务和响应
    for i, (task, response) in enumerate(zip(session["task_history"], session["agent_responses"])):
        context_parts.append(f"\n--- 第 {i+1} 轮对话 ---")
        context_parts.append(f"用户需求: {task}")
        if response.get("final_output"):
            context_parts.append(f"之前的解决方案: {response['final_output'][:200]}...")
    
    return "\n".join(context_parts)


def build_coder_agent():
    """构建并返回配置好的 Coder Agent 工作流"""
    workflow = StateGraph(AgentState)
    moonshot = MoonshotClient()

    def analyze_task(state: AgentState) -> Dict:
        session_id = state['session_id']
        send_message(session_id, "step_start", "开始分析任务需求", step_type="analysis")
        
        # 构建包含上下文的 prompt
        context = state.get('context', '')
        prompt = f"""
        {context}
        
        当前新任务: {state['task']}
        
        请作为资深技术架构师分析这个编程任务，请详细思考并说明：
        1. 详细的任务分解步骤
        2. 推荐的技术栈和工具
        3. 潜在的技术挑战
        4. 评估任务复杂度（1-5级）
        
        如果这是基于之前对话的修改需求，请明确指出要修改的部分。
        
        请边思考边输出，详细说明你的分析过程。
        """
        
        # 流式生成分析结果
        analysis = ""
        for chunk in moonshot.chat_complete_stream(prompt, session_id, "analysis", 0.3):
            if chunk:
                analysis += chunk
        send_message(session_id, "step_complete", analysis, step_type="analysis")
        return {"analysis": analysis}

    workflow.add_node("analyze_task", analyze_task)

    def generate_initial_code(state: AgentState) -> Dict:
        session_id = state['session_id']
        send_message(session_id, "step_start", "开始生成代码", step_type="code")
        
        context = state.get('context', '')
        prompt = f"""
        {context}
        
        基于以下任务分析：
        {state['analysis']}
        
        原始任务描述:
        {state['task']}
        
        请边思考边生成完整的代码实现，详细说明你的编程思路，要求：
        1. 使用Python 3.10+语法
        2. 包含详细的注释
        3. 遵循PEP 8风格指南
        4. 处理所有边界情况
        5. 包含类型注解
        
        请先解释你的设计思路，然后逐步实现代码。
        如果这是对之前代码的修改，请说明修改的理由和方法。
        """
        
        # 流式生成代码
        code = ""
        for chunk in moonshot.chat_complete_stream(prompt, session_id, "code", 0.5):
            if chunk:
                code += chunk
        send_message(session_id, "step_complete", code, step_type="code")
        return {"code": code}

    workflow.add_node("generate_initial_code", generate_initial_code)

    def review_code(state: AgentState) -> Dict:
        session_id = state['session_id']
        send_message(session_id, "step_start", "开始审查代码质量", step_type="feedback")
        
        prompt = f"""
        请详细审查以下代码，边思考边分析：
        {state['code']}
        
        原始任务：
        {state['task']}
        
        请逐项分析并提供反馈：
        1. 代码质量问题列表（按严重程度排序）
        2. 性能优化建议
        3. 潜在的安全漏洞
        4. 可读性改进建议
        5. 整体评分（1-10分）
        
        请详细说明每个问题的原因和改进方法。
        """
        
        # 流式生成代码审查
        feedback = ""
        for chunk in moonshot.chat_complete_stream(prompt, session_id, "feedback", 0.2):
            if chunk:
                feedback += chunk
        send_message(session_id, "step_complete", feedback, step_type="feedback")
        return {"feedback": feedback}

    workflow.add_node("review_code", review_code)

    def iterate_code(state: AgentState) -> Dict:
        session_id = state['session_id']
        iteration_count = state.get("iterations", 0) + 1
        send_message(session_id, "step_start", f"开始第 {iteration_count} 次代码优化", step_type="iteration")
        
        prompt = f"""
        原始任务：
        {state['task']}
        
        当前代码版本：
        {state['code']}
        
        审查反馈：
        {state['feedback']}
        
        请边思考边改进代码，详细说明优化过程：
        1. 分析需要解决的具体问题
        2. 说明优化策略和方法
        3. 逐步实现改进后的代码
        4. 解释每个修改的原因
        
        要求：
        - 解决所有反馈中提到的问题
        - 保留原有功能的完整性
        - 改进后的变更用注释标注
        - 如果某些建议不适用，说明原因
        """
        
        new_code = ""
        for chunk in moonshot.chat_complete_stream(prompt, session_id, "iteration", 0.4):
            if chunk:
                new_code += chunk
        send_message(session_id, "step_complete", new_code, step_type="iteration", count=iteration_count)
        return {"code": new_code, "iterations": iteration_count}

    workflow.add_node("iterate_code", iterate_code)

    def finalize_output(state: AgentState) -> Dict:
        session_id = state['session_id']
        send_message(session_id, "step_start", "生成最终输出和文档", step_type="final")
        
        prompt = f"""
        请整合所有内容并生成最终交付物，边思考边输出：
        
        任务描述:
        {state['task']}
        
        最终代码:
        {state['code']}
        
        审查历史:
        {state['feedback']}
        
        请详细生成:
        1. 项目总结和主要功能
        2. 完整的使用文档
        3. 代码安装和运行说明
        4. 示例代码和用法
        5. 可能的扩展和改进建议
        
        请按照专业的软件交付标准来组织内容。
        """
        
        final_output = ""
        for chunk in moonshot.chat_complete_stream(prompt, session_id, "final", 0.3):
            if chunk:
                final_output += chunk
        send_message(session_id, "step_complete", final_output, step_type="final")
        
        # 生成并保存文件
        save_file(session_id, "main.py", state['code'])
        save_file(session_id, "README.md", final_output)
        send_message(session_id, "file_created", "代码文件已生成", filename="main.py", file_content=state['code'])
        send_message(session_id, "file_created", "文档已生成", filename="README.md", file_content=final_output)
        
        return {"final_output": final_output}

    workflow.add_node("finalize_output", finalize_output)

    # 设置工作流连接
    workflow.add_edge("analyze_task", "generate_initial_code")
    workflow.add_edge("generate_initial_code", "review_code")

    def should_continue(state: AgentState) -> str:
        if state.get("iterations", 0) >= 2:
            return "finalize_output"
        feedback = state.get("feedback", "").lower()
        if "严重问题" in feedback or "重大缺陷" in feedback:
            return "iterate_code"
        return "finalize_output"

    workflow.add_conditional_edges(
        "review_code",
        should_continue,
        {"iterate_code": "iterate_code", "finalize_output": "finalize_output"}
    )

    workflow.add_edge("iterate_code", "review_code")
    workflow.add_edge("finalize_output", END)  # 这里使用导入的 END 常量
    workflow.set_entry_point("analyze_task")

    return workflow.compile()


@app.route('/api/create_session', methods=['POST'])
def create_session_endpoint():
    """创建新的对话会话"""
    session_id = create_session()
    return jsonify({"session_id": session_id})


@app.route('/api/run_agent', methods=['POST'])
def run_agent():
    """运行 Coder Agent 并返回流式响应"""
    data = request.json
    task = data.get('task', '')
    session_id = data.get('session_id', '')
    
    if not task:
        return jsonify({"error": "任务内容不能为空"}), 400
    
    if not session_id or session_id not in sessions:
        return jsonify({"error": "无效的会话ID"}), 400

    def generate():
        try:
            # 在后台线程中运行 agent
            def run_agent_thread():
                try:
                    agent = build_coder_agent()
                    context = get_session_context(session_id)
                    
                    initial_state = AgentState(
                        session_id=session_id,
                        task=task,
                        analysis="",
                        code="",
                        feedback="",
                        iterations=0,
                        final_output="",
                        context=context
                    )

                    # 运行工作流
                    result = agent.invoke(initial_state)
                    
                    # 保存会话历史
                    sessions[session_id]["task_history"].append(task)
                    sessions[session_id]["agent_responses"].append(result)
                    
                    # 发送完成消息
                    send_message(session_id, "complete", "任务处理完成")
                    
                except Exception as e:
                    print(f"工作流执行错误: {e}")
                    send_message(session_id, "error", f"处理错误: {str(e)}")

            # 启动后台线程
            thread = threading.Thread(target=run_agent_thread)
            thread.daemon = True
            thread.start()
            
            # 从队列中读取消息并流式发送
            while True:
                try:
                    # 等待消息，超时时间 0.1 秒
                    message = message_queues[session_id].get(timeout=0.1)
                    data = f"data: {json.dumps(message, ensure_ascii=False)}\n\n"
                    print(f"发送数据: {data.strip()}", flush=True)
                    yield data
                    
                    # 如果是完成或错误消息，结束流
                    if message.get("type") in ["complete", "error"]:
                        break
                        
                except queue.Empty:
                    # 检查线程是否还在运行
                    if not thread.is_alive():
                        break
                    # 发送心跳
                    yield f"data: {json.dumps({'type': 'heartbeat'}, ensure_ascii=False)}\n\n"
                except Exception as e:
                    print(f"队列读取错误: {e}", flush=True)
                    break
                    
        except Exception as e:
            print(f"生成器错误: {e}")
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)}, ensure_ascii=False)}\n\n"

    return Response(generate(), mimetype='text/event-stream',
                   headers={'Cache-Control': 'no-cache',
                           'Connection': 'keep-alive',
                           'Access-Control-Allow-Origin': '*',
                           'Access-Control-Allow-Headers': 'Content-Type'})


@app.route('/api/files/<session_id>', methods=['GET'])
def get_session_files(session_id):
    """获取会话中的所有文件"""
    if session_id not in sessions:
        return jsonify({"error": "无效的会话ID"}), 400
    
    files = get_files(session_id)
    file_list = []
    for filename, content in files.items():
        file_list.append({
            "name": filename,
            "content": content,
            "size": len(content),
            "extension": filename.split('.')[-1] if '.' in filename else '',
            "modified": time.time()
        })
    
    return jsonify({"files": file_list})


@app.route('/api/files/<session_id>/<filename>', methods=['GET'])
def get_file_content(session_id, filename):
    """获取特定文件内容"""
    if session_id not in sessions:
        return jsonify({"error": "无效的会话ID"}), 400
    
    files = get_files(session_id)
    if filename not in files:
        return jsonify({"error": "文件不存在"}), 404
    
    return jsonify({
        "filename": filename,
        "content": files[filename],
        "size": len(files[filename])
    })


@app.route('/api/files/<session_id>/<filename>', methods=['POST'])
def save_session_file(session_id, filename):
    """保存文件"""
    if session_id not in sessions:
        return jsonify({"error": "无效的会话ID"}), 400
    
    data = request.json
    content = data.get('content', '')
    
    save_file(session_id, filename, content)
    send_message(session_id, "file_updated", f"文件 {filename} 已更新", filename=filename)
    
    return jsonify({"message": "文件保存成功", "filename": filename})


@app.route('/api/files/<session_id>/<filename>', methods=['DELETE'])
def delete_session_file(session_id, filename):
    """删除文件"""
    if session_id not in sessions:
        return jsonify({"error": "无效的会话ID"}), 400
    
    if session_id not in session_files or filename not in session_files[session_id]:
        return jsonify({"error": "文件不存在"}), 404
    
    del session_files[session_id][filename]
    send_message(session_id, "file_deleted", f"文件 {filename} 已删除", filename=filename)
    
    return jsonify({"message": "文件删除成功", "filename": filename})


if __name__ == '__main__':
    app.run(port=5001, debug=True)