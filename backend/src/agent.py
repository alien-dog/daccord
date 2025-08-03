import os
import time
from typing import Dict, TypedDict
from langgraph.graph import StateGraph, END
import requests
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()


class AgentState(TypedDict):
    """Agent 的状态数据结构"""
    task: str
    analysis: str
    code: str
    feedback: str
    iterations: int
    final_output: str


class MoonshotClient:
    """Moonshot API 客户端封装"""

    def __init__(self):
        self.api_key = "sk-l0iIU3bIaobPo6RBBWKdzLqfME2z2JYcbSHklzs5SC7EgXdi"
        self.base_url = "https://api.moonshot.cn/v1"

    def chat_complete(self, prompt: str, temperature: float = 0.7) -> str:
        """调用 Moonshot 的聊天补全API"""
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
            print(f"\n❌ Moonshot API 调用失败: {e}")
            return ""


def print_step(title: str, content: str, delay: float = 0.05):
    """打印步骤信息，带有动画效果"""
    print(f"\n{'=' * 30}")
    print(f"🔄 {title}")
    print("=" * 30)
    # 模拟打字机效果
    for line in content.split('\n'):
        print(line)
        time.sleep(delay)
    print("\n" + "-" * 50)


def build_coder_agent():
    """构建并返回配置好的 Coder Agent 工作流"""
    workflow = StateGraph(AgentState)
    moonshot = MoonshotClient()

    # 1. 任务分析节点
    def analyze_task(state: AgentState) -> Dict:
        print_step("开始任务分析", f"分析任务: {state['task'][:50]}...")
        prompt = f"""
        作为资深技术架构师，请分析以下编码任务：
        {state['task']}

        请提供：
        1. 详细的任务分解步骤
        2. 推荐的技术栈和工具
        3. 潜在的技术挑战
        4. 评估任务复杂度（1-5级）
        """
        analysis = moonshot.chat_complete(prompt, temperature=0.3)
        print_step("任务分析完成", analysis)
        return {"analysis": analysis}

    workflow.add_node("analyze_task", analyze_task)

    # 2. 初始代码生成节点
    def generate_initial_code(state: AgentState) -> Dict:
        print_step("开始生成初始代码", "基于分析结果生成代码...")
        prompt = f"""
        基于以下任务分析：
        {state['analysis']}

        原始任务描述:
        {state['task']}

        请生成完整的代码实现，要求：
        1. 使用Python 3.10+语法
        2. 包含详细的注释
        3. 遵循PEP 8风格指南
        4. 处理所有边界情况
        5. 包含类型注解
        """
        code = moonshot.chat_complete(prompt, temperature=0.5)
        print_step("初始代码生成完成", code)
        return {"code": code}

    workflow.add_node("generate_initial_code", generate_initial_code)

    # 3. 代码审查节点
    def review_code(state: AgentState) -> Dict:
        print_step("开始代码审查", "分析代码质量...")
        prompt = f"""
        请严格审查以下代码：
        {state['code']}

        原始任务：
        {state['task']}

        请提供结构化反馈：
        1. 代码质量问题列表（按严重程度排序）
        2. 性能优化建议
        3. 潜在的安全漏洞
        4. 可读性改进建议
        5. 整体评分（1-10分）
        """
        feedback = moonshot.chat_complete(prompt, temperature=0.2)
        print_step("代码审查完成", feedback)
        return {"feedback": feedback}

    workflow.add_node("review_code", review_code)

    # 4. 代码迭代节点
    def iterate_code(state: AgentState) -> Dict:
        print_step(f"开始第 {state.get('iterations', 0) + 1} 次代码迭代", "根据反馈改进代码...")
        prompt = f"""
        原始任务：
        {state['task']}

        当前代码版本：
        {state['code']}

        审查反馈：
        {state['feedback']}

        请生成改进后的代码，要求：
        1. 解决所有反馈中提到的问题
        2. 保留原有功能的完整性
        3. 改进后的变更用注释标注
        4. 如果某些建议不适用，说明原因
        """
        new_code = moonshot.chat_complete(prompt, temperature=0.4)
        print_step(f"第 {state.get('iterations', 0) + 1} 次迭代完成", new_code)
        return {
            "code": new_code,
            "iterations": state.get("iterations", 0) + 1
        }

    workflow.add_node("iterate_code", iterate_code)

    # 5. 最终输出节点
    def finalize_output(state: AgentState) -> Dict:
        print_step("生成最终输出", "整合所有结果...")
        prompt = f"""
        整合以下内容生成最终输出：

        任务描述:
        {state['task']}

        最终代码:
        {state['code']}

        审查历史:
        {state['feedback']}

        请生成:
        1. 简洁的README文档
        2. 使用示例
        3. 部署说明（如适用）
        4. 后续改进建议
        """
        final_output = moonshot.chat_complete(prompt, temperature=0.3)
        print_step("最终输出完成", final_output)
        return {"final_output": final_output}

    workflow.add_node("finalize_output", finalize_output)

    # 定义工作流连接
    workflow.add_edge("analyze_task", "generate_initial_code")
    workflow.add_edge("generate_initial_code", "review_code")

    # 条件分支：是否继续迭代
    def should_continue(state: AgentState) -> str:
        if state.get("iterations", 0) >= 2:
            print("✅ 达到最大迭代次数，结束迭代")
            return "finalize_output"

        feedback = state.get("feedback", "").lower()
        if "严重问题" in feedback or "重大缺陷" in feedback:
            print("🔄 发现严重问题，继续迭代...")
            return "iterate_code"
        print("✅ 没有发现严重问题，结束迭代")
        return "finalize_output"

    workflow.add_conditional_edges(
        "review_code",
        should_continue,
        {
            "iterate_code": "iterate_code",
            "finalize_output": "finalize_output"
        }
    )

    workflow.add_edge("iterate_code", "review_code")
    workflow.add_edge("finalize_output", END)

    # 设置入口点
    workflow.set_entry_point("analyze_task")

    return workflow.compile()


def run_coder_agent(task_description: str):
    """运行Coder Agent处理编码任务"""
    print("\n" + "🌟" * 40)
    print("🚀 启动 Coder Agent - 开始处理任务")
    print("🌟" * 40 + "\n")

    agent = build_coder_agent()

    initial_state = AgentState(
        task=task_description,
        analysis="",
        code="",
        feedback="",
        iterations=0,
        final_output=""
    )

    # 执行工作流
    start_time = time.time()
    result = agent.invoke(initial_state)
    end_time = time.time()

    # 打印最终结果摘要
    print("\n" + "✅" * 40)
    print("🏁 任务处理完成!")
    print(f"⏱️ 总耗时: {end_time - start_time:.2f}秒")
    print(f"🔄 迭代次数: {result['iterations']}")
    print("✅" * 40 + "\n")

    # 保存结果到文件
    with open("coder_agent_result.txt", "w", encoding="utf-8") as f:
        f.write("=== 最终代码 ===\n")
        f.write(result["code"] + "\n\n")
        f.write("=== 使用说明 ===\n")
        f.write(result["final_output"])

    print("📄 结果已保存到 coder_agent_result.txt")


if __name__ == "__main__":
    # 示例任务
    sample_task = """
    斐波那契数列 python语言，可以根据输入 生成对应的序列
    """

    run_coder_agent(sample_task)