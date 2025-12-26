import numpy as np
import random

# 目标函数
def f(x):
    return x + 10 * np.sin(5 * x) + 7 * np.cos(4 * x)

# 评估函数
def evaluate(individual):
    return f(individual)

# 初始种群生成
def generate_initial_population(population_size, x_bounds):
    population = []
    for _ in range(population_size):
        individual = random.uniform(x_bounds[0], x_bounds[1])
        population.append(individual)
    return population

# 选择函数
def select(population, scores, num_parents):
    selected_indices = np.argsort(scores)[-num_parents:]
    return [population[i] for i in selected_indices]

# 交叉函数
def crossover(parent1, parent2, x_bounds):
    child = (parent1 + parent2) / 2  # 简单的算术平均交叉
    child = np.clip(child, x_bounds[0], x_bounds[1])  # 确保孩子在边界内
    return child

# 变异函数
def mutate(individual, x_bounds, mutation_rate, mutation):
    if random.random() < mutation_rate:
        individual += random.uniform(-mutation, mutation)
        individual = np.clip(individual, x_bounds[0], x_bounds[1])  # 确保变异后的个体在边界内
    return individual

# 遗传规划主循环
population_size = 100
generations = 50
x_bounds = [0, 9]
mutation_rate = 0.1
mutation = 0.5

population = generate_initial_population(population_size, x_bounds)

for generation in range(generations):
    scores = [evaluate(individual) for individual in population]
    parents = select(population, scores, population_size // 2)
    offspring = []
    for _ in range(population_size // 2):
        parent1, parent2 = random.sample(parents, 2)
        child = crossover(parent1, parent2, x_bounds)
        child = mutate(child, x_bounds, mutation_rate, mutation)
        offspring.append(child)
    population = parents + offspring

# 输出最终结果
best_individual = max(population, key=evaluate)
print("最佳 x 值：", best_individual)
print("最大值：", evaluate(best_individual))