import networkx as nx
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from matplotlib.patches import Circle, Arrow


class AnimatedFlowchart:
    def __init__(self):
        self.fig, self.ax = plt.subplots(figsize=(10, 6))
        self.G = nx.DiGraph()
        self.setup_graph()
        self.data = None
        self.current_node = None
        self.animation = None

    def setup_graph(self):
        # 添加节点和边
        self.G.add_node('input', pos=(0.1, 0.5), rule=None,
                        label="输入数据\n{}")
        self.G.add_node('process', pos=(0.4, 0.5),
                        rule=lambda x: x * 2,
                        label="处理节点\n{}")
        self.G.add_node('decision', pos=(0.7, 0.5),
                        rule=lambda x: x + 10,
                        label="判断\n{}")
        self.G.add_node('output1', pos=(0.9, 0.7),
                        condition=lambda x: x > 20,
                        label="输出1\n{}")
        self.G.add_node('output2', pos=(0.9, 0.3),
                        condition=lambda x: x <= 20,
                        label="输出2\n{}")

        self.G.add_edge('input', 'process')
        self.G.add_edge('process', 'decision')
        self.G.add_edge('decision', 'output1', condition=True)
        self.G.add_edge('decision', 'output2', condition=False)

        # 绘制静态图
        pos = nx.get_node_attributes(self.G, 'pos')
        nx.draw_networkx_nodes(self.G, pos, node_size=3000,
                               node_color='white', edgecolors='gray')
        nx.draw_networkx_edges(self.G, pos, arrowstyle='->')
        nx.draw_networkx_labels(self.G, pos,
                                labels={n: self.G.nodes[n]['label'].format('')
                                        for n in self.G.nodes()})

        self.ax.set_xlim(0, 1)
        self.ax.set_ylim(0, 1)
        self.ax.axis('off')

        # 初始化动画元素
        self.data_text = self.ax.text(0.02, 0.02, '', fontsize=12)
        self.highlight = Circle((0, 0), 0.05, color='gold', alpha=0)
        self.ax.add_patch(self.highlight)
        self.flow_arrow = Arrow(0, 0, 0, 0, width=0.01, color='blue', alpha=0)
        self.ax.add_patch(self.flow_arrow)

    def run_flow(self, input_data):
        self.data = input_data
        self.current_node = 'input'
        self.update_node('input', self.data)

        # 创建动画
        frames = self.generate_frames()
        self.animation = animation.FuncAnimation(
            self.fig, self.animate, frames=frames,
            interval=1000, repeat=False)

        plt.show()

    def generate_frames(self):
        path = []
        current = 'input'
        data = self.data

        while True:
            path.append((current, data))
            neighbors = list(self.G.successors(current))
            if not neighbors:
                break

            next_node = neighbors[0]

            # 应用转换规则
            if 'rule' in self.G.nodes[next_node]:
                data = self.G.nodes[next_node]['rule'](data)

            # 处理条件分支
            if 'condition' in self.G.nodes[next_node]:
                condition = self.G.nodes[next_node]['condition'](data)
                for u, v, d in self.G.edges(data=True):
                    if u == current and 'condition' in d:
                        if d['condition'] == condition:
                            next_node = v
                            break

            current = next_node

        return path

    def animate(self, frame):
        node, data = frame
        self.update_node(node, data)

        # 高亮当前节点
        pos = self.G.nodes[node]['pos']
        self.highlight.center = pos
        self.highlight.set_alpha(0.7)

        # 显示数据流动
        if self.current_node and self.current_node != node:
            from_pos = self.G.nodes[self.current_node]['pos']
            to_pos = pos
            self.flow_arrow.set_data(
                x=from_pos[0], y=from_pos[1],
                dx=to_pos[0] - from_pos[0], dy=to_pos[1] - from_pos[1])
            self.flow_arrow.set_alpha(1)
        else:
            self.flow_arrow.set_alpha(0)

        self.current_node = node
        self.data_text.set_text(f'当前数据: {data}')

        return self.highlight, self.flow_arrow, self.data_text

    def update_node(self, node, data):
        self.G.nodes[node]['label'] = self.G.nodes[node]['label'].split('\n')[0] + f'\n{data}'
        pos = nx.get_node_attributes(self.G, 'pos')
        labels = {n: self.G.nodes[n]['label'] for n in self.G.nodes()}

        # 清除旧标签
        for text in self.ax.texts:
            if text.get_position() in pos.values():
                text.remove()

        # 绘制新标签
        nx.draw_networkx_labels(self.G, pos, labels=labels, ax=self.ax)


# 使用示例
flowchart = AnimatedFlowchart()
flowchart.run_flow(5)  # 输入初始数据