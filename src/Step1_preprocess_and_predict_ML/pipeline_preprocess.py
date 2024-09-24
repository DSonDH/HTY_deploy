import pandas as pd

from typing import Tuple
from omegaconf import OmegaConf
from utils import logger


def replace_kma_outlier_ML(X: pd.DataFrame, feature: str) -> pd.DataFrame:
    """replace value from the previous value if the value is outlier"""

    feat_site1 = X.filter(like=f"{feature}-buoyKMA1")
    feat_site2 = X.filter(like=f"{feature}-buoyKMA2")

    if feature == "ap":
        feat_mask_site1 = feat_site1.diff(axis=1) >= 20
        feat_mask_site2 = feat_site2.diff(axis=1) >= 20
    elif feature == "ws":
        feat_mask_site1 = feat_site1 == 0
        feat_mask_site2 = feat_site2 == 0
    elif feature == "wh":
        feat_mask_site1 = feat_site1 == 0
        feat_mask_site2 = feat_site2 == 0

    for i, bool in enumerate(feat_mask_site1.values[0]):
        if bool and i > 0:
            feat_site1.iloc[0, i] = feat_site1.iloc[0, i - 1]

    for i, bool in enumerate(feat_mask_site2.values[0]):
        if bool and i > 0:
            feat_site2.iloc[0, i] = feat_site2.iloc[0, i - 1]

    X[feat_site1.columns] = feat_site1
    X[feat_site2.columns] = feat_site2

    return X


def pipeline_preprocess_ML(
    cfg: OmegaConf, X: pd.DataFrame
) -> Tuple[pd.DataFrame, dict]:
    """
    X에서 특징 하나하나 빼내서 전처리 하기
    X에서 메타 빼내기
    """
    meta = {}  # accessory informations for miscellaneous processing.

    # datetime, is_typhoon
    for item in cfg.meta_types:
        # if not "reproduce" in cfg.exp_name:
        #     meta[item] = X_tmp[item]
        # else:
        if "typhoon" in item:
            for item_tmp in X.filter(like=item).columns:
                meta[item_tmp] = X[item_tmp]
        elif not cfg.is_step4:
            meta[item] = X[item]

    X = X.drop(columns=list(meta.keys()))

    if X is not None and X.dtypes.value_counts().size <= 0:
        logger(
            cfg,
            "utils_deploy.py->pipeline_process_deploy: No features are remained!\n",
        )

    # filter X_obs
    column_select = []
    for col in X.columns:
        for item in cfg.input_features:
            if item in col:
                column_select.append(col)
                break
    X = X[column_select]

    # 연구에 사용한 전처리 방법들 적용할거 적용

    # 기압 튀는거 제거할순 없고 (현업화니까) 이전 값으로 덮어쓰기
    X = replace_kma_outlier_ML(X, "ap")
    X = replace_kma_outlier_ML(X, "ws")
    X = replace_kma_outlier_ML(X, "wh")

    # replace residual if residual diff > 1
    feat_res = X.filter(like=f"residual")
    feat_mask_res = abs(feat_res.diff(axis=1)) > 1
    for i, bool in enumerate(feat_mask_res.values[0]):
        if bool and i > 0:
            feat_res.iloc[0, i] = feat_res.iloc[0, i - 1]
    X[feat_res.columns] = feat_res

    # ws 6시간 평균처리: 현업화에서는 이미 처리된걸 받기로 약속했으니 여기서 할거 없음

    return X, meta
