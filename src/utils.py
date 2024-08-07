from typing import List, Union, Tuple
from PIL import Image
from omegaconf import OmegaConf

import os
import pathlib
import optuna
import numpy as np
import pandas as pd
import torchvision.transforms as transforms
import warnings

from tqdm.contrib.concurrent import process_map
from sklearn.preprocessing import (
    PowerTransformer,
    QuantileTransformer,
    StandardScaler,
    MinMaxScaler,
)


# miscellaneous util files
def logger(str_date_ymd: str, message: str) -> None:
    """현재 날짜에 맞는 파일이름의 파일이 없으면 새로 쓰기, 있으면 append"""

    log_path = str(pathlib.Path(os.path.abspath("."))) + "/save/log/"

    if os.path.isdir(log_path) == False:
        os.makedirs(log_path)

    open(f"{log_path}/{str_date_ymd}.txt", "a").write(f"{message}\n")


# def log(date: str, text: str) -> None:
#     log_path = str(pathlib.Path(os.path.abspath("."))) + "/save/log"  # deploy/log
#     # log_path = str(pathlib.Path(os.path.abspath(".")).parent) + "/save/log" # deploy/log

#     if os.path.isdir(log_path) == False:
#         os.mkdir(log_path)
#     open(f"{log_path}/r{date[2:]}.txt", "a").write(f"{text}\n")




def get_intersection_fill_nan(df: pd.DataFrame, toi: pd.DatetimeIndex) -> pd.DataFrame:
    """df에서 toi와 intersect하는 부분을 선택하고,
    나머지 부분은 nan으로 채워서 df와 동일한 크기의 df를 반환한다.
    """
    new_df = df.copy()
    new_df[:] = np.nan

    itsct = df.index.intersection(toi)
    new_df.loc[itsct] = df.loc[itsct]

    return new_df


def get_ordinary_time_indices(
    time_from: str, time_to: str, exclude_events: list
) -> pd.DatetimeIndex:
    ordinary = pd.date_range(time_from, time_to, freq="60T")

    for event in exclude_events:
        for i, (t1, t2) in enumerate(event):
            indices_to_remove = pd.date_range(t1, t2, freq="60T")
            ordinary = ordinary.difference(indices_to_remove)

    return ordinary


def convert_pred_hours(pred_hour_cfg: List[Union[str, int]]) -> Union[int, np.ndarray]:
    """range나 category로 여러 시간대 표기한 것 시간 정보 뽑아내기.
    그냥 숫자 표기했으면 그 숫자 반환

    test case 1
        pred_hour_cfg = ["category(1_2_4_8)", 1, 3, 6, "range(0_24_1)"]

    test case 2
        pred_hour_cfg = ["category(0_1_3_6)", "category(1_3_6)", 1, 3, 6, "range(1_24_1)"]
    """
    all_times = []
    for values in pred_hour_cfg:
        if isinstance(values, str):
            if "range" in values:
                values_edit = values[6:-1]
                from_ = int(values_edit.split("_")[0])
                to_ = int(values_edit.split("_")[1])
                interval_ = int(values_edit.split("_")[2])
                pred_hours = np.arange(from_, to_ + 1, interval_)

            elif "category" in values:
                values_edit = values[9:-1]
                splits = values_edit.split("_")
                items_ = [int(item) for item in splits]
                pred_hours = np.array(items_)
            else:
                raise ValueError
        else:
            pred_hours = values

        if isinstance(pred_hours, int):
            pred_hours = [pred_hours]

        if isinstance(pred_hours, np.ndarray):
            pred_hours = [int(item) for item in pred_hours]

        all_times.append(pred_hours)

    return all_times


class DotDict(dict):
    """dot.notation access to dictionary attributes
    it also work in nested dictionary"""

    def __getattr__(*args):
        val = dict.get(*args)
        return DotDict(val) if type(val) is dict else val

    __setattr__ = dict.__setitem__
    __delattr__ = dict.__delitem__


# class dotdict(dict):
#     """dot.notation access to dictionary attributes
#     it do not work in nested dictionary """
#     __getattr__ = dict.get
#     __setattr__ = dict.__setitem__
#     __delattr__ = dict.__delitem__


def logging_callback(
    study: optuna.study.study.Study, frozen_trial: optuna.trial._trial.Trial
) -> None:
    previous_best_value = study.user_attrs.get("previous_best_value", None)
    if previous_best_value != study.best_value:
        study.set_user_attr("previous_best_value", study.best_value)
        print(
            "Trial {} finished with best value: {}. \n".format(
                frozen_trial.number,
                frozen_trial.value,
            )
        )


def get_mean_std(path):
    x = Image.open(path).convert("RGB")
    x = np.array(x)
    toTensor = transforms.ToTensor()  # 0 ~ 1 scale
    x2 = np.array(toTensor(x))  # revert to ndarray

    # dataset의 axis=1, 2에 대한 평균 산출
    # dataset의 axis=1, 2에 대한 평균 산출
    return np.mean(x2, axis=(1, 2)), np.std(x2, axis=(1, 2))


def calculate_img_dataset_mean_std(dataset: list) -> tuple:
    """모든 이미지 불러와서 mean, std 계산하고 평균치 반환"""

    means_stds = process_map(get_mean_std, dataset, max_workers=10, chunksize=1)

    mean_std = np.array(means_stds)
    # r, g, b 채널에 대한 각각의 평균 산출
    mean_r = mean_std[:, 0, 0].mean()
    mean_g = mean_std[:, 0, 1].mean()
    mean_b = mean_std[:, 0, 2].mean()

    # r, g, b 채널에 대한 각각의 표준편차 산출
    std_r = mean_std[:, 1, 0].mean()
    std_g = mean_std[:, 1, 1].mean()
    std_b = mean_std[:, 1, 2].mean()

    return (mean_r, mean_g, mean_b), (std_r, std_g, std_b)


def _get_fitted_transformer(data_train, fn_name: str) -> object:
    """With sklearn preprocessing, convert distribution
    using scaler or distribution transformer
    """

    # distribution converter
    if fn_name == "box-cox":
        transformer = PowerTransformer(method="box-cox")
    elif fn_name == "yeo-johnson":
        transformer = PowerTransformer(method="yeo-johnson")
    elif fn_name == "quantile":
        transformer = QuantileTransformer(
            n_quantiles=1000, output_distribution="normal"
        )
    # scaler
    elif fn_name == "standard":
        transformer = StandardScaler()
    elif fn_name == "minmax":
        transformer = MinMaxScaler()
    else:
        raise NameError

    return transformer.fit(data_train)


def apply_fn_each_feature_inverse(
    cfg: OmegaConf,
    transformers: dict,
    data: np.ndarray,
) -> tuple:
    """Apply inverse transform for each feature only for test y set
    # TODO: 세번째 인자로 들어가는 값이 참조형으로 들어가서 원본까지 변경된다
    """
    transformer_tmp = transformers[cfg.feat_name_with_site]

    if data.ndim == 1:
        data = transformer_tmp.inverse_transform(np.expand_dims(data, axis=1))
    else:
        # idxes_y = [i for i, item in enumerate(y_features_or_None) if feat_name in item]
        for tmp_idx in range(data.shape[1]):
            data[:, tmp_idx] = transformer_tmp.inverse_transform(
                np.expand_dims(data[:, tmp_idx], axis=1)
            ).squeeze()

    return data


def _transform_one_feature_each_timePoint(
    fn: object,
    d_tr_or_None: np.ndarray,
    d_val_or_None: np.ndarray,
    d_te_or_None: np.ndarray,
    indices: list,
) -> tuple:
    """Apply distribution transformer for each feature
    tr, val, te모두 같은 시간 길이를 갖는다는 가정이 들어감.
    길이가 다른 특수한 경우는 ... ?
    왜 design matrix 통째로 안하냐고?
        train transformer, test transformer 각각 만드는 non-sensical한 상황을 피하고,
        (왜냐면 학습 lagging시간, test gt시계열 길이가 달라서 ml같이 모든 시간이
        column에 우겨져 있는경우 column 갯수가 달라서 train transformer를 적용할 수
        없는 경우가 있음.)
        나중에 시계열3d자료나 여러 feature 동시에 사용할 때에도 쓸 수 있게
        확장 가능성 열어놓을려고.
    """
    if d_tr_or_None is not None:
        one_tp_tr = d_tr_or_None[:, indices]
        for i in range(
            one_tp_tr.shape[1]
        ):  # tr, val, te모두 같은 시간 길이를 갖는다는 가정
            one_tp_tr[:, i] = fn.transform(
                np.expand_dims(one_tp_tr[:, i], axis=1)
            ).squeeze()
        d_tr_or_None[:, indices] = one_tp_tr

    if d_val_or_None is not None:
        one_tp_val = d_val_or_None[:, indices]
        for i in range(
            one_tp_val.shape[1]
        ):  # tr, val, te모두 같은 시간 길이를 갖는다는 가정
            one_tp_val[:, i] = fn.transform(
                np.expand_dims(one_tp_val[:, i], axis=1)
            ).squeeze()
        d_val_or_None[:, indices] = one_tp_val

    if d_te_or_None is not None:
        one_tp_te = d_te_or_None[:, indices]
        for i in range(
            one_tp_te.shape[1]
        ):  # tr, val, te모두 같은 시간 길이를 갖는다는 가정
            one_tp_te[:, i] = fn.transform(
                np.expand_dims(one_tp_te[:, i], axis=1)
            ).squeeze()
        d_te_or_None[:, indices] = one_tp_te

    return d_tr_or_None, d_val_or_None, d_te_or_None


def apply_dataTransformer(
    cfg: OmegaConf,
    mode: str,
    X_obs: pd.DataFrame,
    y_obs_or_None: pd.DataFrame,
    X_tr: np.ndarray = None,
    X_val: np.ndarray = None,
    X_te: np.ndarray = None,
    y_tr: np.ndarray = None,
    y_val: np.ndarray = None,
    y_te: np.ndarray = None,
    given_transformers: dict = None,
) -> tuple:
    """Apply scaler or distribution-transformer
    # Caution: argument로 들어온 값의 원본을 바꿈. 복사본을 넣어야 원본 안바뀜.
    TODO: dl에서 3차원 시계열 자료 transformer 적용
    # 가장 과거의 특징(lag6)으로 현재, 미래를 스케일링 함.

        scaler, dist-transformer 둘 다 transformer 또는 fn로 지칭함.
    Case:
        classifier : X 만 변형, y는 라벨이니까 안건드림
        regressor : X, y 둘 다 바꾸는데, y를 X의 transformer로 바꿈.
            time lagging이 있다면, lag가장 과거자료로 모든 lag time point를 변형함.
            # 가장 과거의 특징(lag6)으로 현재, 미래를 스케일링 함.
            # 현재 시간 (lag0)을 기준으로 해도 되지만,
            # 이 hty과제의 reproduce의 residual입력은 lag00를 안쓰므로 ..
            만약 X에 없는 y에만 있는 특징이 있다면,
            그 자료의 가장 과거 자료로 전체 시간대 스케일링
    """
    # unique feature of y
    assert (
        "reproduce" in cfg.exp_name or "predict" in cfg.exp_name
    ), "Invalid experiment name!"
    filter_x = "01" if "reproduce" in cfg.exp_name else "00"
    filter_y = "00" if "reproduce" in cfg.exp_name else "01"

    # unique feature of x
    # reproduce : 각 특징별 lag00로 scaling, residual은 lag01로 scaling
    X_features_unique = set(
        [item.split("_")[0] for item in X_obs.filter(like=filter_x).columns]
    )

    # unique feature of y
    if y_obs_or_None is not None:
        y_features_unique = set(
            [item.split("_")[0] for item in y_obs_or_None.filter(like=filter_y).columns]
        )

    if mode == "distribution_convert":
        transformer_name = cfg.dist_transform_fn
    elif mode == "scaling":
        transformer_name = cfg.scaler
    else:
        raise ValueError("Unknown distribution transforming option!")

    """ 
    X의 하나의 feature에 대해, 처음 시간을 기준 분포로 잡음.
    이 기준 분포를 모든 시간대, 같은 특징의 y에 대해 일괄적용함 
    * y 특징이 X에 없는 특수한 경우라면 y 학습자료로 자체 scaling
    """

    # 특징별로 따로 떼서 적용함.
    all_transformers = {}
    processed_y_feat_names = []
    for idx, feat_x in enumerate(list(X_features_unique)):
        # cfg.pred_features로 하면 안됨. 실제 X 안에 있는 특징값으로 해야함.
        # 모든 lagging 다 가져와서 같이 처리
        idxes_x = [i for i, item in enumerate(X_obs.columns) if feat_x in item]

        if given_transformers is not None and feat_x in given_transformers.keys():
            transformer_tmp = given_transformers[feat_x]
        else:
            # 가장 과거의 특징(lag6)으로 현재, 미래를 스케일링 함.
            # 현재 시간 (lag0)을 기준으로 해도 되지만,
            # 이 hty과제의 reproduce의 residual입력은 lag00를 안쓰므로 ..
            transformer_tmp = _get_fitted_transformer(
                np.expand_dims(X_tr[:, idxes_x[0]], axis=1), transformer_name
            )

        all_transformers.update({feat_x: transformer_tmp})

        X_tr, X_val, X_te = _transform_one_feature_each_timePoint(
            transformer_tmp, X_tr, X_val, X_te, idxes_x
        )

        # regressor면 y에도 scaler 적용!
        # multi-output y 면 각각의 output 종류별로 각각의 시간에 transform 적용
        if cfg.is_regressor and y_obs_or_None is not None:
            # 모든 lagging 다 가져와서 같이 처리
            idxes_y = [
                i for i, item in enumerate(y_obs_or_None.columns) if feat_x in item
            ]
            if len(idxes_y) > 0:
                y_tr, y_val, y_te = _transform_one_feature_each_timePoint(
                    transformer_tmp, y_tr, y_val, y_te, idxes_y
                )
                processed_y_feat_names.append(feat_x)

    # transform 안된 y feature들 나중에 모아서 처리.
    if cfg.is_regressor and y_obs_or_None is not None:
        unprocessed_y_feat_names = y_features_unique - set(processed_y_feat_names)

        for idx, feat_y in enumerate(list(unprocessed_y_feat_names)):
            idxes_y = [
                i for i, item in enumerate(y_obs_or_None.columns) if feat_y in item
            ]

            if given_transformers is not None and feat_y in given_transformers.keys():
                transformer_tmp_y = given_transformers[feat_y]
            else:
                transformer_tmp_y = _get_fitted_transformer(
                    np.expand_dims(y_tr[:, idxes_y[0]], axis=1),
                    transformer_name,
                )

            all_transformers.update({feat_y: transformer_tmp_y})

            y_tr, y_val, y_te = _transform_one_feature_each_timePoint(
                transformer_tmp_y, y_tr, y_val, y_te, idxes_y
            )

    # classifier면 y는 변형 안되고 그대로 반환.
    return all_transformers, X_tr, X_val, X_te, y_tr, y_val, y_te


def is_df_column_sorted_in_timeOrder(
    cfg: OmegaConf,
    data: Union[pd.DataFrame, pd.Series],
    is_future: bool = False,
) -> bool:
    """given pd.DataFrame data (column has lagging informations),
    if the given data column is ordered from past to present,
    return True. Else: return False, sorted strangely: raise ValueError

    {obsOrPred}_{lagNumber}_{featureName} 이 문법
    또는 {feature}_lag{lagNumber}로 작성함
    """

    if isinstance(data, pd.DataFrame):
        target = data.columns
    elif isinstance(data, pd.Series):
        target = data.index
    else:
        raise ValueError("data should be pd.DataFrame or pd.Series !")

    # drop lagging-unrelated informations
    # FIXME hardcodiing !!
    warnings.simplefilter(action="ignore", category=pd.errors.PerformanceWarning)

    # warning에 맞춰서 sorting하는 순간, 시간순서가 의미없이 바뀔 수 있음
    # 시간순서 관계없는 meta 제거
    for item in cfg.meta_types:
        if item in target:
            target = target.drop(item)

    # column format 처리
    if isinstance(target[0], tuple):
        # 이중 칼럼
        time_info = [int(item[-1][-2:]) for item in target]
    elif len(target[0].split("_")) == 2:
        time_info = [int(item[-2:]) for item in target]
    elif len(target[0].split("_")) == 3:
        time_info = [int(item.split("_")[1]) for item in target]
    else:
        raise ValueError("Unknown lagging marking format !")

    # row-wise or column-wise에 따라 다름
    # if cfg.merging_each_site_fashion == "column":
    #     print("select each site by ")

    time_info_ascend = sorted(time_info, reverse=False)
    time_info_descend = sorted(time_info, reverse=True)

    # check ascending order
    if is_future:
        # 미래자료는 index가 클수록 더 먼 미래자료임
        # : 오름차순이 시간순서

        if time_info == time_info_ascend:
            # 작수 -> 큰수 : 현재 -> 미래
            return True

        elif time_info == time_info_descend:
            # 큰수 -> 작은수 : 미래 -> 과거
            return False

        else:
            raise ValueError("The column of given DataFrame is irregularly sorted!")
    else:
        # 과거자료는 index가 클수록 더 과거 미래자료임
        # : 내림차순이 시간순서

        if time_info == time_info_ascend:
            # 작수 -> 큰수 : 현재 -> 과거
            return False

        elif time_info == time_info_descend:
            # 큰수 -> 작은수 : 과거 -> 현재
            return True

        else:
            raise ValueError("The column of given DataFrame is irregularly sorted!")


def _get_timeIndexSiteBoundary(
    indicies: pd.core.indexes.datetimes.DatetimeIndex,
):
    """다른 site가 되는 지점을 반환. 같은  지점의 끝이 아니라, 다른 지점이 시작되는 위치!"""
    assert len(indicies) > 0, "given indices has no index"

    site_time_boundary = [
        i + 1
        for i in range(len(indicies[:-1]))
        if indicies[i] > indicies[i + 1]
        # 시간 역순이 되는 순간도 있지만, 불연속적으로 증가하는 구간도 기준이 될 수 있음.
    ]

    return site_time_boundary


def slice_index_into_timeIndexSiteBoundary(
    item: pd.core.indexes.datetimes.DatetimeIndex,
):
    """slice dataframe into each site (시간 분절 기준)"""

    indices_each_site = []

    boundaries = _get_timeIndexSiteBoundary(item)

    idx_before = 0
    for idx_boundary in boundaries:
        indices_each_site.append(item[idx_before:idx_boundary])
        idx_before = idx_boundary

    indices_each_site.append(item[idx_boundary:])

    return indices_each_site, boundaries


def get_intersect_df_of_timeIndexSiteBoundary(df1: pd.DataFrame, df2: pd.DataFrame):
    """site 구분하면서 feature 합치는 함수
    df1, df2가 모두 같은 site갯수를 가진다 가정.
    1. 각 site별로 df1, df2 나눈다
    2. 각 site번호 별로 중복 time-index에 대해서만 feature 합친다 (column-wise)
    3. 합쳐진 각 site정보를 합친다 (row-wise)
    """
    # 지점별 날짜 index, scaler index 얻음
    indices_eachSite, boundaries1 = slice_index_into_timeIndexSiteBoundary(df1.index)
    indices_eachSite2, boundaries2 = slice_index_into_timeIndexSiteBoundary(df2.index)

    assert len(indices_eachSite) == len(indices_eachSite2), "feature별 site수가 다름!"

    # 지점별로 중복 날짜 추출해서 특징 합치기
    boundaries1.append(len(df1))
    boundaries2.append(len(df2))
    boundary_before1 = 0
    boundary_before2 = 0
    merged_two_feat_allSite = []
    for i, (idx1, idx2) in enumerate(zip(indices_eachSite, indices_eachSite2)):
        site_df1 = df1.iloc[boundary_before1 : boundaries1[i]]
        site_df2 = df2.iloc[boundary_before2 : boundaries2[i]]

        intersect = idx1.intersection(idx2)
        commonIdx_feat1 = site_df1.loc[intersect]
        commonIdx_feat2 = site_df2.loc[intersect]

        merged_two_feat_allSite.append(
            pd.concat([commonIdx_feat1, commonIdx_feat2], axis=1)
        )

        # 다음 loop에 쓸 boundary index 초기화
        boundary_before1 = boundaries1[i]
        boundary_before2 = boundaries2[i]

    allSite_allFeature_merged = pd.concat(merged_two_feat_allSite, axis=0)

    return allSite_allFeature_merged


def get_column_siteBoundary(
    cfg: OmegaConf, columns: pd.core.indexes.multi.MultiIndex
) -> list:
    """다른 site가 되는 지점을 반환. 같은  지점의 끝이 아니라, 다른 지점이 시작되는 위치!"""
    assert len(columns) > 0, "given indices has no index"

    # warnings.simplefilter(action="ignore", category=pd.errors.PerformanceWarning)
    # 시간순서 관계없는 meta 제거
    columns_edit = columns.copy()

    for item in cfg.meta_types:
        if item in columns:
            columns_edit = columns_edit.drop(item)

    # column이 어떤 타입인지에 따라 가공
    if isinstance(columns_edit[0], tuple):
        values = [int(item[1][-2:]) for item in columns_edit]
    elif isinstance(columns_edit[0], str):
        values = [int(item[-2:]) for item in columns_edit]
    else:
        raise ValueError("Unknown column value type!")

    site_time_boundary = [0]
    site_time_boundary.extend(
        [
            i + 1 + len(cfg.meta_types)
            for i in range(len(values[:-1]))
            if values[i] < values[i + 1]
        ]
    )
    site_time_boundary.append(len(columns))

    return site_time_boundary


def is_equivalent_time_interval(
    interval: pd.core.indexes.datetimes.DatetimeIndex,
    timeInterval: pd._libs.tslibs.timedeltas.Timedelta,
) -> bool:
    assert isinstance(
        interval, pd.core.indexes.datetimes.DatetimeIndex
    ), "only pd.core.indexes.datetimes.DatetimeIndex is allowed!"

    analysis = interval.to_series().diff().unique()

    if len(analysis) == 2 and analysis[1] == timeInterval:
        return True
    return False


def get_singleColName_from_multiCol(
    columns: pd.core.indexes.base.Index, sep: str = "_"
) -> list:
    names = []
    for c1, c2 in columns:
        if c2 == "":
            names.append(f"{c1}")
        else:
            names.append(f"{c1}{sep}{c2}")
    return names


def get_multiColName_from_sinlgeCol(
    columns: Union[pd.core.indexes.base.Index, str], sep: str = "_"
) -> list:
    if isinstance(columns[0], str):
        col1 = [col.split(sep)[0] for col in columns]
        col2 = [col.split(sep)[1] for col in columns]
    else:
        col1 = [col[0] for col in columns]
        col2 = [col[1] for col in columns]
    return [col1, col2]
