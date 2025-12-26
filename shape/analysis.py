import pandas as pd
import numpy as np
import lightgbm as lgb
import shap
from sklearn.metrics import classification_report, f1_score, roc_auc_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.preprocessing import StandardScaler
import matplotlib.pyplot as plt


# 数据加载与预处理
def load_data(filepath):
    df = pd.read_csv(filepath)

    # 过滤异常样本
    df = df[(df['pullback_rate'] <= 15) &
            (df['duration'] <= 20) &
            (df['max_drawback'] <= 30)]

    # 处理缺失值
    df['golden_rate'].fillna(0, inplace=True)
    df['vol_shrink_rate'].fillna(df['vol_shrink_rate'].median(), inplace=True)

    return df


# 特征工程
def feature_engineering(df):
    # 核心特征
    base_features = [
        'vol_shrink_rate', 'pullback_rate', 'eye_mansion', 'broken_down',
        'broken_up', 'golden_rate', 'max_drawback', 'duration'
    ]

    # 衍生特征
    df['volume_pullback_ratio'] = df['vol_shrink_rate'] / (df['pullback_rate'] + 1e-5)
    df['strength_score'] = df['eye_mansion'] * (1 - df['vol_shrink_rate'])
    df['trend_confirmation'] = df['golden_rate'] * (df['pullback_rate'] < 10).astype(int)

    # 趋势特征
    df['ma5_ma20_ratio'] = df['close'].rolling(5).mean() / df['close'].rolling(20).mean()

    # 选择最终特征
    selected_features = base_features + [
        'volume_pullback_ratio', 'strength_score',
        'trend_confirmation', 'ma5_ma20_ratio'
    ]

    return df[selected_features]


# 目标变量构建
def create_target(df, horizon='AP3', quantile=0.8):
    threshold = df[horizon].quantile(quantile)
    df['target'] = (df[horizon] > threshold).astype(int)
    return df


# 主流程
if __name__ == "__main__":
    # 数据准备
    df = load_data('profit_df.csv')
    df = df.sort_values('start_date')  # 按时间排序

    # 特征构建
    X = feature_engineering(df)
    y = create_target(df, horizon='AP3', quantile=0.8)['target']

    # 时间序列分割
    tscv = TimeSeriesSplit(n_splits=5)

    # 模型参数
    params = {
        'objective': 'binary',
        'metric': 'auc',
        'learning_rate': 0.05,
        'num_leaves': 31,
        'feature_fraction': 0.8,
        'bagging_fraction': 0.8,
        'verbosity': -1,
        'class_weight': 'balanced'
    }

    # 存储结果
    oof_preds = np.zeros(len(df))
    feature_importance = pd.DataFrame()

    # 时间序列交叉验证
    for fold, (train_idx, val_idx) in enumerate(tscv.split(X)):
        X_train, X_val = X.iloc[train_idx], X.iloc[val_idx]
        y_train, y_val = y.iloc[train_idx], y.iloc[val_idx]

        # 标准化处理
        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train)
        X_val_scaled = scaler.transform(X_val)

        # 数据集构建
        train_data = lgb.Dataset(X_train_scaled, label=y_train)
        val_data = lgb.Dataset(X_val_scaled, label=y_val, reference=train_data)

        # 使用 lgb.cv 进行交叉验证
        cv_results = lgb.cv(
            params,
            train_data,
            num_boost_round=1000,
            nfold=5,
            metrics='auc',
            seed=42
        )

        # 获取最佳迭代次数
        best_num_boost_round = len(cv_results['valid auc-mean'])

        # 模型训练
        model = lgb.train(
            params,
            train_data,
            num_boost_round=best_num_boost_round,
            valid_sets=[val_data]
        )

        # 存储预测
        oof_preds[val_idx] = model.predict(X_val_scaled)

        # 特征重要性
        fold_importance = pd.DataFrame({
            'feature': X.columns,
            'importance': model.feature_importance(),
            'fold': fold
        })
        feature_importance = pd.concat([feature_importance, fold_importance], axis=0)

    # 评估指标
    print("\nOverall Metrics:")
    print(classification_report(y, (oof_preds > 0.5).astype(int)))
    print(f"ROC AUC: {roc_auc_score(y, oof_preds):.4f}")
    print(f"F1 Score: {f1_score(y, (oof_preds > 0.5).astype(int)):.4f}")

    # 特征重要性分析
    mean_importance = feature_importance.groupby('feature')['importance'].mean().sort_values(ascending=False)
    print("\nFeature Importance:")
    print(mean_importance)

    # SHAP解释
    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X_val_scaled)

    plt.figure(figsize=(10, 6))
    shap.summary_plot(shap_values, X_val, feature_names=X.columns, plot_type="bar")
    plt.title("SHAP Feature Importance")
    plt.show()

    # 保存模型
    model.save_model('lgbm_model.txt')