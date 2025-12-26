import pandas as pd
import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
import matplotlib.pyplot as plt
import seaborn as sns
from yellowbrick.cluster import KElbowVisualizer

from shape.analysis import feature_engineering


# 雷达图可视化
def plot_radar_chart(cluster_id, ax, cluster_profile, cluster_features):
    angles = np.linspace(0, 2 * np.pi, len(cluster_features), endpoint=False)
    # angles = np.append(angles, angles[:1])  # 闭合图形
    stats = cluster_profile.loc[cluster_id].values.tolist()
    # stats += stats[:1]  # 闭合图形

    ax.fill(angles, stats, alpha=0.25)
    ax.set_xticks(angles)
    # radar_labels = cluster_features + [cluster_features[:1]]
    ax.set_xticklabels(cluster_features)
    ax.set_title(f'Cluster {cluster_id} Profile', size=14)


if __name__ == "__main__":
    # 数据准备
    df = pd.read_csv('profit_df.csv')
    # 找到 NA 值并打印
    print(df.isnull().sum())

    # 所有 NA 值填充 0
    df = df.fillna(0)

    df.dropna()

    # 数据预处理
    X = feature_engineering(df)
    # X 里所有 NA 值填充 0
    X = X.fillna(0)

    cluster_features = X.columns.tolist()

    # 将 boolean 类型转换为 int 类型
    df['broken_up'] = df['broken_up'].astype(int)
    df['broken_down'] = df['broken_down'].astype(int)

    # 标准化
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # 确定最优簇数
    plt.figure(figsize=(12, 5))
    visualizer = KElbowVisualizer(KMeans(random_state=42), k=(2, 10))
    visualizer.fit(X_scaled)
    visualizer.show()

    # 根据肘部法则选择k值
    # 获取最佳的 k 值
    best_k = visualizer.elbow_value_
    print(f"最佳的 k 值: {best_k}")

    kmeans = KMeans(n_clusters=best_k, random_state=42)
    clusters = kmeans.fit_predict(X_scaled)
    df['cluster'] = clusters

    # 可视化降维结果
    pca = PCA(n_components=2)
    X_pca = pca.fit_transform(X_scaled)

    plt.figure(figsize=(10, 6))
    sns.scatterplot(x=X_pca[:, 0], y=X_pca[:, 1], hue=clusters, palette='viridis',
                    style=clusters, s=100, edgecolor='w')
    plt.title('PCA Projection of Clusters')
    plt.xlabel('Principal Component 1')
    plt.ylabel('Principal Component 2')
    plt.show()

    # 聚类特征分析
    cluster_profile = df.groupby('cluster')[cluster_features].mean()
    cluster_profile_std = df.groupby('cluster')[cluster_features].std()

    fig, axes = plt.subplots(2, 2, figsize=(14, 10), subplot_kw=dict(polar=True))
    for i, ax in enumerate(axes.flatten()):
        plot_radar_chart(i, ax, cluster_profile, cluster_features)
    plt.tight_layout()
    plt.show()

    # 收益分类
    ap_columns = ['AP3', 'AP5', 'AP7']
    cluster_ap = df.groupby('cluster')[ap_columns].agg(['mean', 'median', 'std'])

    # 收益对比柱状图
    plt.figure(figsize=(12, 6))
    for i, col in enumerate(ap_columns, 1):
        plt.subplot(1, 3, i)
        sns.barplot(x='cluster', y=col, data=df, estimator=np.median)
        plt.title(f'{col} Median Return')
    plt.tight_layout()
    plt.show()

    # 关键特征分布分析（箱线图）
    plt.figure(figsize=(14, 8))
    for i, feat in enumerate(['vol_shrink_rate', 'eye_mansion', 'pullback_rate'], 1):
        plt.subplot(2, 2, i)
        sns.boxplot(x='cluster', y=feat, data=df)
        plt.title(f'{feat} Distribution')
    plt.tight_layout()
    plt.show()

    # 输出高收益簇特征阈值
    high_return_cluster = cluster_ap[('AP3', 'mean')].idxmax()
    print(f"\n高收益簇特征阈值 (Cluster {high_return_cluster}):")
    print(cluster_profile.loc[high_return_cluster].apply(
        lambda x: f"{x:.2f} ± {cluster_profile_std.loc[high_return_cluster, cluster_profile.columns[cluster_profile.loc[high_return_cluster] == x][0]]:.2f}"))

